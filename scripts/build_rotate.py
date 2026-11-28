"""Runner for the build rotation. Calls one service at a time; moves on only on a quota failure."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_rotation as br  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def _first_line(output: str) -> str:
    lines = (output or "").strip().splitlines()
    return (lines[0] if lines else "")[:200]


def run_service(service: str, platform: str) -> tuple[int, str]:
    """Start one build on one service and return (exit code, combined output)."""
    if service == "expo-eas":
        cmd = ["eas", "build", "-p", platform, "--non-interactive"]
    elif service in ("github-macos", "github-linux"):
        raise RuntimeError(f"{service}: no GitHub workflow file in this repo yet (.github/workflows is missing)")
    elif service == "codemagic":
        raise RuntimeError("codemagic: CLI command not verified (see the Task 1 findings)")
    else:
        raise ValueError(f"unknown service: {service}")
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(platform: str, runner, log_path, patterns=None) -> int:
    """Return 0 on success, 1 on a non-quota failure, 2 when every service for the platform is exhausted."""
    exhausted: set[str] = set()
    while True:
        service = br.next_service(platform, exhausted)
        if service is None:
            br.record_event(log_path, platform, "-", "stop", "all services exhausted: " + ",".join(sorted(exhausted)))
            return 2
        br.record_event(log_path, platform, service, "start", "")
        code, output = runner(service, platform)
        if code == 0:
            br.record_event(log_path, platform, service, "done", "")
            return 0
        if br.classify_failure(output, code, patterns) == "quota":
            exhausted.add(service)
            br.record_event(log_path, platform, service, "quota", _first_line(output))
            continue
        br.record_event(log_path, platform, service, "stop", _first_line(output) or f"exit {code}")
        return 1
