"""Sync and approve all 5 official A2A v1.0 Agent Cards in AWS Agent Registry."""

from __future__ import annotations

import argparse
import json
import time
from typing import Any

import boto3
from dotenv import load_dotenv

from config.settings import PROJECT_ROOT, get_settings

load_dotenv(PROJECT_ROOT / ".env")

CARDS_DIR = PROJECT_ROOT / "registry" / "cards"

DISPLAY_NAMES = {
    "geo_monitor": "CiteMe GEO Monitor Agent",
    "auditor": "CiteMe Auditor Agent",
    "writer": "CiteMe Writer Agent",
    "guard": "CiteMe Guard Agent",
    "judge": "CiteMe Judge Agent",
}


def _find_existing_records(ctrl: Any, registry_id: str) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    token: str | None = None
    while True:
        kwargs: dict[str, Any] = {"registryId": registry_id}
        if token:
            kwargs["nextToken"] = token
        resp = ctrl.list_registry_records(**kwargs)
        for rec in resp.get("registryRecords", []):
            records[str(rec["name"])] = rec
        token = resp.get("nextToken")
        if not token:
            break
    return records


def _wait_and_approve(ctrl: Any, registry_id: str, record_id: str, name: str) -> str:
    for _ in range(15):
        rec = ctrl.get_registry_record(registryId=registry_id, recordId=record_id)
        status = str(rec.get("status", ""))
        if status == "APPROVED":
            return status
        if status == "DRAFT":
            ctrl.submit_registry_record_for_approval(registryId=registry_id, recordId=record_id)
            continue
        if status in {"PENDING_APPROVAL", "REJECTED"}:
            upd = ctrl.update_registry_record_status(
                registryId=registry_id,
                recordId=record_id,
                status="APPROVED",
                statusReason="Approved for CiteMe A2A v1.0 multi-agent catalog",
            )
            return str(upd.get("status", "APPROVED"))
        if status in {"CREATING", "UPDATING"}:
            time.sleep(2.0)
            continue
        return status
    print(f"  [WARN] {name} stayed in transitional state")
    return "UNKNOWN"


def sync_all_cards(*, dry_run: bool = False) -> dict[str, Any]:
    settings = get_settings()
    region = settings.aws_region
    registry_id = settings.aws_registry_id
    if not registry_id:
        raise ValueError("AWS_REGISTRY_ID is missing in .env")

    cards = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(CARDS_DIR.glob("*.card.json"))
    ]
    if dry_run:
        return {"dry_run": True, "cards": [c["name"] for c in cards], "region": region}

    ctrl = boto3.client("agent-registry-control", region_name=region)
    reg_info = ctrl.get_registry(registryId=registry_id)
    existing = _find_existing_records(ctrl, registry_id)

    synced: list[dict[str, Any]] = []
    for card in cards:
        name = str(card["name"])
        desc_payload = {
            "a2aAgentCard": {
                "data": json.dumps(card),
                "dataSchemaVersion": "1.0",
            }
        }
        if name in existing:
            rec_id = str(existing[name]["recordId"])
            ctrl.update_registry_record(
                registryId=registry_id,
                recordId=rec_id,
                name=name,
                displayName={"optionalValue": DISPLAY_NAMES.get(name, name)},
                description={"optionalValue": str(card["description"])},
                recordType="AGENT",
                recordVersion=str(card["version"]),
                descriptors={
                    "optionalValue": {
                        "a2aAgentCard": {
                            "optionalValue": {
                                "data": {"optionalValue": json.dumps(card)},
                                "dataSchemaVersion": {"optionalValue": "1.0"},
                            }
                        }
                    }
                },
            )
            action = "updated"
        else:
            resp = ctrl.create_registry_record(
                registryId=registry_id,
                name=name,
                displayName=DISPLAY_NAMES.get(name, name),
                description=str(card["description"]),
                recordType="AGENT",
                recordVersion=str(card["version"]),
                descriptors=desc_payload,
            )
            rec_id = str(resp.get("recordId") or "")
            if not rec_id:
                refreshed = _find_existing_records(ctrl, registry_id)
                rec_id = str(refreshed[name]["recordId"])
            action = "created"

        final_status = _wait_and_approve(ctrl, registry_id, rec_id, name)
        entry = {
            "name": name,
            "recordId": rec_id,
            "version": card["version"],
            "url": card["supportedInterfaces"][0]["url"],
            "action": action,
            "status": final_status,
        }
        synced.append(entry)
        print(f"  [{action.upper():7s}] {name:12s} v{card['version']} id={rec_id} status={final_status}")

    # Verify data-plane discovery via `agent-registry`
    dp = boto3.client("agent-registry", region_name=region)
    discovered = dp.list_discoverable_registry_records(registryId=registry_id)
    disc_names = sorted(str(r.get("name")) for r in discovered.get("registryRecords", []))

    summary = {
        "registry_name": reg_info.get("name"),
        "registry_id": registry_id,
        "registry_arn": reg_info.get("registryArn"),
        "region": region,
        "execution_note": "Cataloged & discovered in AWS Agent Registry (A2A v1.0 schema); executed locally on 127.0.0.1:8101-8105 for the demo.",
        "records": synced,
        "discovered_count": len(disc_names),
        "discovered_names": disc_names,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync A2A v1.0 Agent Cards to AWS Agent Registry.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--write-report", action="store_true")
    args = parser.parse_args()

    summary = sync_all_cards(dry_run=args.dry_run)
    if args.write_report and not args.dry_run:
        out = PROJECT_ROOT / "evals/reports/aws_registry_verification.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nSaved verification report -> {out}")
    print(f"Discoverable in AWS Agent Registry: {summary.get('discovered_names')}")


if __name__ == "__main__":
    main()
