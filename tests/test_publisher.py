"""Tests for human-approval & treatment-only guardrails in `orchestrator/publisher.py`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from orchestrator.publisher import publish_approved
from shared.schemas import Draft, RunState


def _write_packet(folder: Path, run_id: str, page: str, status: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    state = RunState(
        run_id=run_id,
        page=page,
        status=status,  # type: ignore[arg-type]
        draft=Draft(page=page, proposed_html="<html>updated</html>", change_summary="test"),
    )
    (folder / f"{run_id}.json").write_text(json.dumps({"state": state.model_dump()}), encoding="utf-8")


def test_publisher_refuses_unapproved_and_control_pages(tmp_path: Path) -> None:
    approved_dir = tmp_path / "approved"
    site_dir = tmp_path / "site"
    (site_dir / "pages").mkdir(parents=True)
    (site_dir / "pages/page-06.html").write_text("<html>control</html>", encoding="utf-8")

    with pytest.raises(PermissionError, match="unapproved"):
        publish_approved("missing", site_dir=site_dir, approved_dir=approved_dir)

    _write_packet(approved_dir, "ctrl_run", "pages/page-06.html", "approved")
    with pytest.raises(PermissionError, match="non-treatment"):
        publish_approved("ctrl_run", site_dir=site_dir, approved_dir=approved_dir)


def test_publisher_backs_up_and_updates_treatment_page(tmp_path: Path) -> None:
    approved_dir = tmp_path / "approved"
    site_dir = tmp_path / "site"
    snap_dir = tmp_path / "published"
    (site_dir / "pages").mkdir(parents=True)
    page_file = site_dir / "pages/page-01.html"
    page_file.write_text("<html>original</html>", encoding="utf-8")

    _write_packet(approved_dir, "treat_run", "pages/page-01.html", "approved")
    publish_approved(
        "treat_run",
        deploy=False,
        site_dir=site_dir,
        approved_dir=approved_dir,
        published_snapshot_dir=snap_dir,
    )
    assert page_file.read_text(encoding="utf-8") == "<html>updated</html>"
    assert (snap_dir / "pages/page-01.html").read_text(encoding="utf-8") == "<html>updated</html>"
    backups = list((snap_dir / "backups").glob("*_page-01.html"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "<html>original</html>"
