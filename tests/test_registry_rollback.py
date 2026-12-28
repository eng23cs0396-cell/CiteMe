"""Tests for Agent Registry discovery, version pinning, rollback, and real ADK/A2A v1.0 server."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from config.settings import PROJECT_ROOT
from registry.client import AgentRegistryClient
from registry.gcp_sync import validate_cards
from shared.a2a_utils import build_a2a_app, call_a2a_task, fetch_agent_card


def test_all_five_agent_cards_valid() -> None:
    cards = validate_cards()
    names = {c["name"] for _, c in cards}
    assert names == {"geo_monitor", "auditor", "writer", "guard", "judge"}
    for _, card in cards:
        assert card["supportedInterfaces"][0]["protocolBinding"] == "JSONRPC"
        assert card["supportedInterfaces"][0]["protocolVersion"] == "1.0"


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


def test_real_adk_to_a2a_v1_server_and_jsonrpc_client() -> None:
    card_path = PROJECT_ROOT / "registry/cards/auditor.card.json"
    app = build_a2a_app(
        host="127.0.0.1",
        port=18102,
        card_path=card_path,
        task_fn=lambda req: {"echo": req["msg"]},
    )
    config = uvicorn.Config(app, host="127.0.0.1", port=18102, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        base = "http://127.0.0.1:18102"
        for _ in range(50):
            try:
                if httpx.get(f"{base}/health", timeout=1.0).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        assert httpx.get(f"{base}/health", timeout=5.0).status_code == 200
        card = fetch_agent_card(base)
        assert card["name"] == "auditor"
        assert card["supportedInterfaces"][0]["protocolVersion"] == "1.0"
        res = call_a2a_task(base, {"msg": "hello_a2a_v1"})
        assert res == {"echo": "hello_a2a_v1"}
    finally:
        server.should_exit = True
        thread.join(timeout=5)
