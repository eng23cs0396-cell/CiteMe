"""Safe publisher enforcing human approval + treatment-only guardrails + optional live deploy."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

import yaml

from config.settings import PROJECT_ROOT, get_settings
from orchestrator.approval import APPROVALS_DIR, load_packet
from scripts.deploy_site import git_push_site
from shared.schemas import RunState


def _treatment_pages() -> set[str]:
    cfg = yaml.safe_load(get_settings().experiment_config_path.read_text(encoding="utf-8"))
    return {str(p).replace("\\", "/") for p in cfg["groups"]["treatment"]}


def publish_approved(
    run_id: str,
    *,
    deploy: bool = False,
    site_dir: Path | None = None,
    approved_dir: Path | None = None,
    published_snapshot_dir: Path | None = None,
) -> Path:
    """Apply an approved draft ONLY to a treatment page, back up prior version, and optionally deploy."""
    appr_path = (approved_dir or (APPROVALS_DIR / "approved")) / f"{run_id}.json"
    if not appr_path.exists():
        raise PermissionError(
            f"Refusing to publish unapproved run_id={run_id}. Move packet to approvals/approved/ first."
        )

    packet = load_packet(appr_path)
    state = RunState.model_validate(packet["state"])
    if state.status != "approved":
        raise PermissionError(f"Refusing to publish run_id={run_id}: status is {state.status!r}, not 'approved'.")
    if state.draft is None:
        raise ValueError(f"Approved run_id={run_id} has no draft HTML.")

    rel_page = state.page.replace("\\", "/")
    if rel_page not in _treatment_pages():
        raise PermissionError(
            f"Refusing to modify non-treatment page '{rel_page}'. Control pages must stay untouched."
        )

    root_site = site_dir or (PROJECT_ROOT / "site")
    target = root_site / rel_page
    if not target.exists():
        raise FileNotFoundError(f"Target page does not exist: {target}")

    # Backup before overwriting
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    snap_root = published_snapshot_dir or (root_site / "snapshots" / "published")
    backup_path = snap_root / "backups" / f"{stamp}_{target.name}"
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, backup_path)

    target.write_text(state.draft.proposed_html, encoding="utf-8")

    # Save published copy
    pub_copy = snap_root / rel_page
    pub_copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, pub_copy)

    if deploy:
        git_push_site(f"chore(site): publish approved draft {run_id} ({rel_page})")

    return target
