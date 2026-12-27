"""Launch all 5 local A2A agent servers and verify health endpoints."""

from __future__ import annotations

import subprocess
import sys
import time

import httpx

SERVICES = [
    ("geo_monitor", "agents.geo_monitor.server", 8101),
    ("auditor", "agents.auditor.server", 8102),
    ("writer", "agents.writer.server", 8103),
    ("guard", "agents.guard.server", 8104),
    ("judge", "agents.judge.server", 8105),
]


def main() -> None:
    procs: list[subprocess.Popen] = []
    try:
        for name, module, port in SERVICES:
            proc = subprocess.Popen([sys.executable, "-m", module])
            procs.append(proc)
            print(f"Started {name} ({module}) on port {port} [pid={proc.pid}]")

        time.sleep(1.5)
        with httpx.Client(timeout=5.0) as client:
            for name, _, port in SERVICES:
                resp = client.get(f"http://127.0.0.1:{port}/health")
                print(f"Health {name}: {resp.status_code} {resp.json()}")

        print("\nAll 5 local A2A agents running. Press Ctrl+C to stop.")
        for proc in procs:
            proc.wait()
    except KeyboardInterrupt:
        print("\nStopping all local A2A services...")
        for proc in procs:
            proc.terminate()


if __name__ == "__main__":
    main()
