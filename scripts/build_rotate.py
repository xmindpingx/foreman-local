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


def cli(argv=None, log_path=None, out=None) -> int:
    """Command line: --platform {ios,android} [--dry-run]. Dry run prints the order and builds nothing."""
    import argparse
    import sys as _sys

    parser = argparse.ArgumentParser(description="Build service rotation (ordered fallback)")
    parser.add_argument("--platform", required=True, choices=["ios", "android"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--run", action="store_true", help="start real builds; without it nothing is built")
    args = parser.parse_args(argv)
    out = out or _sys.stdout
    log = Path(log_path) if log_path else REPO / "runs" / "build-rotation.jsonl"
    order = br.ORDER[args.platform]
    if args.dry_run:
        print(" -> ".join(order), file=out)
        br.record_event(log, args.platform, "-", "stop", "dry run: nothing built")
        return 0
    if not args.run:
        print("refusing to build: pass --run to start real builds, or --dry-run to preview", file=out)
        return 3
    return main(args.platform, run_service, log)


if __name__ == "__main__":
    sys.exit(cli())
