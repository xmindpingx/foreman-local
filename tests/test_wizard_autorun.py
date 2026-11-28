import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import serve_web  # noqa: E402


class AutoRunTest(unittest.TestCase):
    def test_refuses_names_run_sh_cannot_take(self):
        with mock.patch.object(serve_web.subprocess, "Popen") as popen:
            result = serve_web.start_run("bad name; rm -rf")
        self.assertFalse(result["started"])
        popen.assert_not_called()

    def test_does_not_start_while_a_run_is_active(self):
        with mock.patch.object(serve_web, "run_active", return_value=True), \
             mock.patch.object(serve_web.subprocess, "Popen") as popen:
            result = serve_web.start_run("daddy-do")
        self.assertFalse(result["started"])
        self.assertIn("already active", result["reason"])
        popen.assert_not_called()

    def test_starts_run_sh_with_the_task_name_when_idle(self):
        with mock.patch.object(serve_web, "run_active", return_value=False), \
             mock.patch.object(serve_web.subprocess, "Popen") as popen:
            popen.return_value.pid = 4242
            result = serve_web.start_run("daddy-do")
        self.assertTrue(result["started"])
        argv = popen.call_args[0][0]
        self.assertEqual(argv[-2:], ["--auto", "daddy-do"])
        self.assertIn("run.sh", argv[1])

    def test_waits_for_the_feature_plan_before_starting(self):
        plan = mock.Mock()
        with mock.patch.object(serve_web, "start_run") as start:
            serve_web.start_run_after(plan, "daddy-do")
        plan.wait.assert_called_once()
        start.assert_called_once_with("daddy-do")


if __name__ == "__main__":
    unittest.main()
