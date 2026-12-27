"""Tests for Agent Registry discovery, version pinning, rollback, and local A2A handler."""

from __future__ import annotations

import json
import threading
from http.server import HTTPServer
from pathlib import Path

import httpx
import pytest

from config.settings import PROJECT_ROOT
from registry.client import AgentRegistryClient
from registry.gcp_sync import validate_cards
from shared.a2a_utils import call_a2a_task, make_a2a_handler


def test_all_five_agent_cards_valid() -> None:
    cards = validate_cards()
    names = {c["name"] for _, c in cards}
    assert names == {"geo_monitor", "auditor", "writer", "guard", "judge"}


def test_registry_discovery_pinning_and_rollback(tmp_path: Path) -> None:
    src = json.loads((PROJECT_ROOT / "registry/registry.json").read_text(encoding="utf-8"))
    reg_file = tmp_path / "registry.json"
    reg_file.write_text(json.dumps(src), encoding="utf-8")

    client = AgentRegistryClient(backend="local", registry_path=reg_file)
    w = client.get_agent("writer", expected_version="1.0.0")
    assert w.url == "http://127.0.0.1:8103"

    with pytest.raises(ValueError, match="Version mismatch"):
        client.get_agent("writer", expected_version="9.9.9")

    promoted = client.set_version("writer", "1.1.0", reason="passed upgrade gate")
    assert promoted.version == "1.1.0"

    rolled_back = client.set_version("writer", "1.0.0", reason="manual rollback")
    assert rolled_back.version == "1.0.0"


def test_local_a2a_server_health_card_and_task() -> None:
    card_path = PROJECT_ROOT / "registry/cards/auditor.card.json"
    handler = make_a2a_handler(
        card_path=card_path,
        task_fn=lambda req: {"echo": req["msg"]},
    )
    server = HTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        assert httpx.get(f"{base}/health", timeout=5.0).status_code == 200
        card = httpx.get(f"{base}/.well-known/agent.json", timeout=5.0).json()
        assert card["name"] == "auditor"
        res = call_a2a_task(base, {"msg": "hello"})
        assert res == {"echo": "hello"}
    finally:
        server.shutdown()
        server.server_close()
