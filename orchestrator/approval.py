"""Human-in-the-loop review queue storing JSON packets in `approvals/`."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from config.settings import PROJECT_ROOT
from shared.schemas import RunState

APPROVALS_DIR = PROJECT_ROOT / "approvals"


def _bucket(name: str) -> Path:
    path = APPROVALS_DIR / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def enqueue_for_review(state: RunState, *, reviewer_note: str = "") -> Path:
    """Persist an awaiting-human or escalated RunState in `approvals/pending/`."""
    payload = {
        "queued_at": datetime.now(UTC).isoformat(),
        "reviewer_note": reviewer_note,
        "state": state.model_dump(),
    }
    target = _bucket("pending") / f"{state.run_id}.json"
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def list_pending() -> list[Path]:
    return sorted(p for p in _bucket("pending").glob("*.json"))


def load_packet(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def record_decision(run_id: str, *, approve: bool, reviewer_note: str = "") -> Path:
    """Move a pending packet to `approvals/approved/` or `approvals/rejected/`."""
    src = _bucket("pending") / f"{run_id}.json"
    if not src.exists():
        raise FileNotFoundError(f"No pending approval packet for run_id={run_id}")
    packet = load_packet(src)
    state = RunState.model_validate(packet["state"])
    state.status = "approved" if approve else "rejected"
    packet["state"] = state.model_dump()
    packet["decision"] = "approved" if approve else "rejected"
    packet["decided_at"] = datetime.now(UTC).isoformat()
    packet["reviewer_note"] = reviewer_note

    dest_bucket = "approved" if approve else "rejected"
    dest = _bucket(dest_bucket) / src.name
    dest.write_text(json.dumps(packet, indent=2), encoding="utf-8")
    src.unlink()
    return dest
