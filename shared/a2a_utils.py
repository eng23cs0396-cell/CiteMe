"""Real A2A Protocol v1.0 server/client built on Google ADK `to_a2a()` + `a2a-sdk` + `uvicorn`."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types
from pydantic import ConfigDict
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

A2A_VERSION_HEADER = {"A2A-Version": "1.0"}


class _TaskAdkAgent(BaseAgent):
    """Wraps a CiteMe agent callable as a genuine ADK `BaseAgent` for `to_a2a()`."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    task_fn: Callable[[dict[str, Any]], dict[str, Any]]

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        raw_text = ""
        if ctx.user_content and ctx.user_content.parts:
            raw_text = ctx.user_content.parts[0].text or ""
        payload = json.loads(raw_text) if raw_text.strip().startswith("{") else {"raw": raw_text}
        result = self.task_fn(payload)
        yield Event(
            author=self.name,
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=json.dumps(result))],
            ),
            actions=EventActions(escalate=True),
        )


def build_a2a_app(
    *,
    host: str = "127.0.0.1",
    port: int,
    card_path: Path,
    task_fn: Callable[[dict[str, Any]], dict[str, Any]],
) -> Starlette:
    """Create a real ADK `to_a2a()` Starlette app serving A2A Protocol v1.0 JSON-RPC."""
    card = json.loads(card_path.read_text(encoding="utf-8"))
    adk_agent = _TaskAdkAgent(
        name=str(card["name"]),
        description=str(card.get("description", "")),
        task_fn=task_fn,
    )
    app = to_a2a(adk_agent, host=host, port=port, protocol="http")

    async def _health(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "agent": card["name"], "version": card["version"]})

    app.routes.append(Route("/health", _health, methods=["GET"]))
    return app


def serve_a2a(
    *,
    host: str = "127.0.0.1",
    port: int,
    card_path: Path,
    task_fn: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    app = build_a2a_app(host=host, port=port, card_path=card_path, task_fn=task_fn)
    print(f"Serving official A2A v1.0 agent ({card_path.name}) at http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="warning")


def fetch_agent_card(base_url: str, *, timeout: float = 10.0) -> dict[str, Any]:
    """Fetch the official A2A v1.0 Agent Card at `/.well-known/agent-card.json`."""
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(f"{base_url.rstrip('/')}/.well-known/agent-card.json")
        resp.raise_for_status()
        return dict(resp.json())


def call_a2a_task(base_url: str, payload: dict[str, Any], *, timeout: float = 30.0) -> dict[str, Any]:
    """Invoke an A2A v1.0 JSON-RPC `SendMessage` task and parse its JSON artifact payload."""
    rpc = {
        "jsonrpc": "2.0",
        "id": uuid.uuid4().hex[:8],
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": uuid.uuid4().hex,
                "role": "ROLE_USER",
                "parts": [{"text": json.dumps(payload)}],
            }
        },
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(
            f"{base_url.rstrip('/')}/",
            json=rpc,
            headers=A2A_VERSION_HEADER,
        )
        resp.raise_for_status()
        data = resp.json()

    if "error" in data:
        raise RuntimeError(f"A2A JSON-RPC error: {data['error']}")
    task = data.get("result", {}).get("task", {})
    artifacts = task.get("artifacts", [])
    if not artifacts:
        raise RuntimeError(f"A2A task returned no artifacts: {data}")
    parts = artifacts[0].get("parts", [])
    text = parts[0].get("text", "") if parts else ""
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise TypeError(f"Expected JSON object in A2A artifact, got {type(parsed).__name__}")
    return parsed
