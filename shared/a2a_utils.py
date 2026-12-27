"""Lightweight local A2A HTTP/JSON helpers (stdlib server + httpx client)."""

from __future__ import annotations

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import httpx


def make_a2a_handler(
    *,
    card_path: Path,
    task_fn: Callable[[dict[str, Any]], dict[str, Any]],
) -> type[BaseHTTPRequestHandler]:
    """Build an HTTP handler exposing `/.well-known/agent.json`, `/health`, and `/a2a/task`."""
    card_bytes = card_path.read_bytes()

    class _Handler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: bytes | dict[str, Any]) -> None:
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/health":
                self._send_json(200, {"status": "ok"})
            elif self.path in {"/.well-known/agent.json", "/.well-known/agent-card.json"}:
                self._send_json(200, card_bytes)
            else:
                self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/a2a/task":
                self._send_json(404, {"error": "not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req = json.loads(raw.decode("utf-8"))
                result = task_fn(req)
                self._send_json(200, {"status": "completed", "result": result})
            except Exception as exc:  # noqa: BLE001 - return structured A2A error payload
                self._send_json(500, {"status": "failed", "error": f"{type(exc).__name__}: {exc}"})

        def log_message(self, format: str, *args: Any) -> None:
            return

    return _Handler


def serve_a2a(
    *,
    host: str = "127.0.0.1",
    port: int,
    card_path: Path,
    task_fn: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    server = HTTPServer((host, port), make_a2a_handler(card_path=card_path, task_fn=task_fn))
    print(f"Serving A2A agent from {card_path.name} at http://{host}:{port}")
    server.serve_forever()


def call_a2a_task(base_url: str, payload: dict[str, Any], *, timeout: float = 30.0) -> dict[str, Any]:
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(f"{base_url.rstrip('/')}/a2a/task", json=payload)
        resp.raise_for_status()
        data = resp.json()
    if data.get("status") != "completed":
        raise RuntimeError(f"A2A call failed: {data}")
    return dict(data["result"])
