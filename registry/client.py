"""Unified Agent Registry client supporting AWS Agent Registry (`aws`) and local `registry.json`."""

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
    """Discovers active agent endpoints/versions from AWS Agent Registry or local `registry.json`."""

    def __init__(
        self,
        *,
        backend: str | None = None,
        registry_path: Path | None = None,
    ) -> None:
        settings = get_settings()
        self._backend = (backend or settings.registry_backend).strip().lower()
        self._registry_path = registry_path or DEFAULT_REGISTRY_PATH

    @property
    def backend(self) -> str:
        return self._backend

    def _load_local(self) -> dict[str, Any]:
        return json.loads(self._registry_path.read_text(encoding="utf-8"))

    def _save_local(self, data: dict[str, Any]) -> None:
        self._registry_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def _record_to_agent(self, rec: dict[str, Any]) -> RegisteredAgent:
        name = str(rec["name"])
        desc = rec.get("descriptors", {}) or {}
        raw_card = (desc.get("a2aAgentCard") or {}).get("data", "{}")
        card = json.loads(raw_card) if isinstance(raw_card, str) else dict(raw_card)
        interfaces = card.get("supportedInterfaces") or []
        url = str(interfaces[0]["url"]) if interfaces else str(card.get("url", ""))
        skills = [str(s.get("id", "")) for s in card.get("skills", []) if s.get("id")]
        return RegisteredAgent(
            name=name,
            version=str(rec.get("recordVersion") or card.get("version", "1.0.0")),
            url=url,
            card_path=f"registry/cards/{name}.card.json",
            status=str(rec.get("status", "APPROVED")),
            capabilities=skills,
        )

    def _list_aws(self) -> list[RegisteredAgent]:
        import boto3
        from dotenv import load_dotenv

        load_dotenv(PROJECT_ROOT / ".env")
        settings = get_settings()
        if not settings.aws_registry_id:
            raise ValueError("AWS_REGISTRY_ID is required when REGISTRY_BACKEND=aws.")
        dp = boto3.client("agent-registry", region_name=settings.aws_region)
        listing = list(
            dp.list_discoverable_registry_records(registryId=settings.aws_registry_id).get(
                "registryRecords", []
            )
        )
        if not listing:
            return []
        rec_ids = [str(r["recordId"]) for r in listing if r.get("recordId")]
        full_resp = dp.batch_get_discoverable_registry_record(
            entries=[{"registryId": settings.aws_registry_id, "recordIds": rec_ids}]
        )
        records = list(full_resp.get("registryRecords", []))
        agents = [self._record_to_agent(r) for r in records]
        return sorted(agents, key=lambda a: a.name)

    def get_agent(self, name: str, *, expected_version: str | None = None) -> RegisteredAgent:
        if self._backend == "aws":
            matches = [a for a in self._list_aws() if a.name == name]
            if not matches:
                raise KeyError(f"Agent {name!r} not found in AWS Agent Registry.")
            agent = matches[0]
        elif self._backend == "gcp":
            raise NotImplementedError(
                "Google Cloud Agent Registry is not enabled (required ₹1,000 Cloud Billing "
                "prepayment in India). Use REGISTRY_BACKEND=aws or local."
            )
        else:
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
        if self._backend == "aws":
            return self._list_aws()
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
