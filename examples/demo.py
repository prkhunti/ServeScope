"""Exercise the installed CLI against a temporary loopback chat endpoint."""

from __future__ import annotations

import subprocess
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from mock_endpoint import _Handler


def _run(folder: str, *args: str, expected: int = 0) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "servescope", *args], cwd=folder, timeout=45
    )
    if result.returncode != expected:
        raise SystemExit(f"Expected exit {expected} from {args[0]}, got {result.returncode}")


def main() -> None:
    """Show a passing control and a deliberately slower candidate without a model."""
    with TemporaryDirectory() as folder, ThreadingHTTPServer(("127.0.0.1", 0), _Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/v1"
            args = ("bench", "--base-url", url, "--model", "synthetic", "--concurrency", "1,2")
            for report, delay in [("baseline.json", 0.01), ("candidate.json", 0.25)]:
                _Handler.delay = delay
                print(f"Measuring {report} with {delay * 1000:.0f} ms synthetic delay", flush=True)
                _run(folder, *args, "--requests", "6", "--output", report)
                if not (Path(folder) / report).is_file():
                    raise SystemExit(f"Missing report {report}")
            print("Control comparison (expected PASS)", flush=True)
            _run(folder, "compare", "baseline.json", "baseline.json")
            print("Delayed candidate (expected BLOCKED)", flush=True)
            _run(folder, "compare", "baseline.json", "candidate.json", expected=1)
            print("Demo passed. Both decisions matched expectations.")
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
