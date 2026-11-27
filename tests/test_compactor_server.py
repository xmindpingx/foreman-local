import http.client
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from compactor import config, server

CFG = config.load("compaction")
NO_POOL = {"models": []}
CLOUD_POOL = {"models": [{"id": "c", "enabled": True, "base_url": "", "model": "m",
                          "key_name": "K", "daily_requests": 10, "daily_tokens": 100000,
                          "cooldown_minutes": 15}]}
MSGS = [{"role": "user", "content": "edit src/app/main.py and decided to keep retries"},
        {"role": "tool", "content": "HUGE_TOOL_OUTPUT"},
        {"role": "assistant", "content": "done"}]
MSGS = MSGS + [{"role": "user", "content": f"recent {i}"} for i in range(6)]


class Fake:
    ps = {"models": []}
    chat_fail = False
    requests = []


class FakeHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/ps":
            self._reply(Fake.ps)
        else:
            self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
        Fake.requests.append((self.path, body))
        if self.path == "/api/chat":
            if Fake.chat_fail:
                return self.send_error(500)
            return self._reply({"message": {"content": "SUMMARY"}})
        if self.path == "/v1/chat/completions":
            return self._reply({"choices": [{"message": {"content": "CLOUD"}}],
                                "usage": {"total_tokens": 42}})
        self.send_error(404)


class CompactTests(unittest.TestCase):
    def setUp(self):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.tmp = tempfile.TemporaryDirectory()
        Fake.ps, Fake.chat_fail, Fake.requests = {"models": []}, False, []

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def run_compact(self, payload, pool_cfg=NO_POOL, env=None):
        return server.compact(payload, ollama=self.base, compact_url=self.base, cfg=CFG, pool_cfg=pool_cfg,
                              env=env or {}, data_dir=self.tmp.name, now=1_800_000_000.0)

    def test_resident_when_loaded(self):
        Fake.ps = {"models": [{"name": "FM_compact:latest"}]}
        out = self.run_compact({"messages": MSGS, "task_state": "ok"})
        self.assertEqual(out["tier"], "resident")
        self.assertEqual(out["summary"], "SUMMARY")
        body = Fake.requests[-1][1]
        self.assertEqual(body["keep_alive"], -1)
        self.assertEqual(body["options"]["num_gpu"], 0)

    def test_loaded_fm_when_gpu_free(self):
        Fake.ps = {"models": [{"name": "FM_coder:latest"}]}
        out = self.run_compact({"messages": MSGS, "task_state": "ok", "gpu_busy_pct": 10})
        self.assertEqual(out["tier"], "loaded_fm")
        self.assertEqual(Fake.requests[-1][1]["model"], "FM_coder:latest")

    def test_nothing_loaded_local_only_prunes(self):
        out = self.run_compact({"messages": MSGS, "task_state": "ok"})
        self.assertEqual(out["tier"], "prune")
        self.assertIn("src/app/main.py", out["summary"])
        self.assertNotIn("HUGE_TOOL_OUTPUT", out["summary"])

    def test_cloud_blocked_by_default_local_only(self):
        out = self.run_compact({"messages": MSGS, "task_state": "ok"}, pool_cfg=CLOUD_POOL, env={"K": "x"})
        self.assertEqual(out["tier"], "prune")
        self.assertFalse(any(p.startswith("/v1") for p, _ in Fake.requests))

    def test_cloud_used_when_allowed_and_logged(self):
        pool_cfg = json.loads(json.dumps(CLOUD_POOL))
        pool_cfg["models"][0]["base_url"] = self.base + "/v1"
        out = self.run_compact({"messages": MSGS, "task_state": "ok", "local_only": False},
                               pool_cfg=pool_cfg, env={"K": "x"})
        self.assertEqual(out["tier"], "cloud")
        self.assertEqual(out["summary"], "CLOUD")
        rows = (Path(self.tmp.name) / "cloud_usage.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(rows[-1])["tokens"], 42)

    def test_secrets_block_cloud(self):
        pool_cfg = json.loads(json.dumps(CLOUD_POOL))
        pool_cfg["models"][0]["base_url"] = self.base + "/v1"
        msgs = MSGS + [{"role": "user", "content": "password: hunter22xx"}]
        out = self.run_compact({"messages": msgs, "task_state": "ok", "local_only": False},
                               pool_cfg=pool_cfg, env={"K": "x"})
        self.assertEqual(out["tier"], "prune")
        self.assertFalse(any(p.startswith("/v1") for p, _ in Fake.requests))

    def test_chat_error_falls_to_prune(self):
        Fake.ps = {"models": [{"name": "FM_coder:latest"}]}
        Fake.chat_fail = True
        out = self.run_compact({"messages": MSGS, "task_state": "ok", "gpu_busy_pct": 10})
        self.assertEqual(out["tier"], "prune")
        self.assertTrue(out["reason"].startswith("error_loaded_fm"))

    def test_missing_task_state_never_uses_model_or_cloud(self):
        Fake.ps = {"models": [{"name": "FM_compact:latest"}]}
        out = self.run_compact({"messages": MSGS, "task_state": "missing"})
        self.assertEqual(out["tier"], "prune")
        self.assertEqual(out["reason"], "task_state_missing")
        self.assertEqual(Fake.requests, [])

    def test_bad_payloads_rejected(self):
        for bad in ({"messages": []}, {"messages": ["x"]}, []):
            with self.assertRaises(ValueError):
                self.run_compact(bad)

    def test_http_endpoint(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        import os
        old = dict(os.environ)
        os.environ["FM_OLLAMA_URL"] = self.base
        os.environ["FM_COMPACT_URL"] = self.base
        os.environ["FM_DATA_DIR"] = self.tmp.name
        try:
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            conn.request("POST", "/v1/compact", json.dumps({"messages": MSGS, "task_state": "ok"}),
                         {"Content-Type": "application/json"})
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            self.assertEqual(json.loads(resp.read())["tier"], "prune")
            conn.request("POST", "/v1/compact", "{bad", {"Content-Type": "application/json"})
            self.assertEqual(conn.getresponse().status, 400)
            conn.request("GET", "/nope")
            self.assertEqual(conn.getresponse().status, 404)
        finally:
            os.environ.clear()
            os.environ.update(old)
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
