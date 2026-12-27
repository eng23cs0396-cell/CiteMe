"""Primary CLI for inspecting pending drafts, Guard flags, Judge scores, and approving/rejecting."""

from __future__ import annotations

import argparse

from orchestrator.approval import list_pending, load_packet, record_decision


def main() -> None:
    parser = argparse.ArgumentParser(description="Review pending CiteMe drafts.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List pending approval packets")

    show_p = sub.add_parser("show", help="Show details of one pending packet")
    show_p.add_argument("run_id")

    app_p = sub.add_parser("approve", help="Approve a pending packet")
    app_p.add_argument("run_id")
    app_p.add_argument("--note", default="Approved via CLI")

    rej_p = sub.add_parser("reject", help="Reject a pending packet")
    rej_p.add_argument("run_id")
    rej_p.add_argument("--note", default="Rejected via CLI")

    args = parser.parse_args()

    if args.cmd == "list":
        items = list_pending()
        if not items:
            print("No pending approval packets.")
            return
        for path in items:
            pkt = load_packet(path)
            st = pkt["state"]
            print(
                f"- {st['run_id']} | page={st['page']} | status={st['status']} "
                f"| retries={st['retry_count']}/{st['max_retries']}"
            )
    elif args.cmd == "show":
        match = [p for p in list_pending() if p.stem == args.run_id]
        if not match:
            raise SystemExit(f"Pending run_id not found: {args.run_id}")
        pkt = load_packet(match[0])
        st = pkt["state"]
        print(f"Run: {st['run_id']} ({st['status']}) — page: {st['page']}")
        print(f"Retries used: {st['retry_count']}/{st['max_retries']} | trace_id: {st.get('trace_id')}")
        if st.get("output_guard"):
            og = st["output_guard"]
            print(f"Output Guard: allowed={og['allowed']} flags={og['flags']} warnings={og['warnings']}")
        if st.get("judge"):
            j = st["judge"]
            print(
                f"Judge: passed={j['passed']} acc={j['accuracy']} dir={j['directness']} "
                f"comp={j['completeness']} tone={j['brand_tone']} read={j['readability']}"
            )
            if j["feedback"]:
                print(f"Judge feedback: {j['feedback']}")
        if st.get("draft"):
            print(f"Change summary: {st['draft']['change_summary']}")
            print(f"Supporting facts: {st['draft']['supporting_fact_ids']}")
    elif args.cmd == "approve":
        dest = record_decision(args.run_id, approve=True, reviewer_note=args.note)
        print(f"Approved -> {dest}")
    elif args.cmd == "reject":
        dest = record_decision(args.run_id, approve=False, reviewer_note=args.note)
        print(f"Rejected -> {dest}")


if __name__ == "__main__":
    main()
