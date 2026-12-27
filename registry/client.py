"""Unified Agent Registry client supporting local `registry.json` and Google Cloud Agent Registry."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from config.settings import PROJECT_ROOT, get_settings

DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "registry" / "registry.json"


@dataclass(frozen=True)
class RegisteredAgent:
    name: str
    version: str
    url: str
    card_path: str
    status: str
    capabilities: list[str]


class AgentRegistryClient:
    """Discovers active agent endpoints/versions and supports safe version pinning & rollback."""

    def __init__(
        self,
        *,
        backend: str | None = None,
        registry_path: Path | None = None,
    ) -> None:
        settings = get_settings()
        self._backend = backend or settings.registry_backend
        self._registry_path = registry_path or DEFAULT_REGISTRY_PATH

    @property
    def backend(self) -> str:
        return self._backend

    def _load_local(self) -> dict[str, Any]:
        return json.loads(self._registry_path.read_text(encoding="utf-8"))

    def _save_local(self, data: dict[str, Any]) -> None:
        self._registry_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def get_agent(self, name: str, *, expected_version: str | None = None) -> RegisteredAgent:
        if self._backend == "gcp":
            # GCP lookup is wired after verifying billing/localhost rules in pre-Week-6 smoke test.
            raise NotImplementedError(
                "Run `python -m registry.gcp_sync --smoke-test` first to verify Google Cloud "
                "Agent Registry access without Cloud Billing prepayment, or set REGISTRY_BACKEND=local."
            )
        data = self._load_local()
        entry = data.get("agents", {}).get(name)
        if not entry:
            raise KeyError(f"Agent {name!r} not found in registry.")
        agent = RegisteredAgent(
            name=name,
            version=str(entry["version"]),
            url=str(entry["url"]),
            card_path=str(entry.get("card_path", "")),
            status=str(entry.get("status", "active")),
            capabilities=list(entry.get("capabilities", [])),
        )
        if expected_version and agent.version != expected_version:
            raise ValueError(
                f"Version mismatch for {name!r}: expected {expected_version}, got {agent.version}"
            )
        return agent

    def list_agents(self) -> list[RegisteredAgent]:
        data = self._load_local()
        return [self.get_agent(name) for name in sorted(data.get("agents", {}))]

    def set_version(self, name: str, new_version: str, *, reason: str = "") -> RegisteredAgent:
        """Promote or roll back an agent's active version pointer in local registry.json."""
        data = self._load_local()
        agents = data.setdefault("agents", {})
        if name not in agents:
            raise KeyError(f"Agent {name!r} not found in registry.")
        prev = agents[name]["version"]
        agents[name]["previous_version"] = prev
        agents[name]["version"] = new_version
        if reason:
            agents[name]["last_change_reason"] = reason
        self._save_local(data)
        return self.get_agent(name)
