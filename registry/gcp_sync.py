"""Helper for the pre-Week-6 Google Cloud Agent Registry smoke test & card validation."""

from __future__ import annotations

import argparse
import json

from config.settings import PROJECT_ROOT, get_settings

CARDS_DIR = PROJECT_ROOT / "registry" / "cards"


def validate_cards() -> list[tuple[str, dict]]:
    cards: list[tuple[str, dict]] = []
    for path in sorted(CARDS_DIR.glob("*.card.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in ("name", "description", "version", "protocolVersion", "url", "skills"):
            if key not in data:
                raise ValueError(f"Card {path.name} missing required field {key!r}")
        cards.append((path.name, data))
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate & sync Agent Cards to Google Cloud Agent Registry.")
    parser.add_argument("--validate-only", action="store_true", help="Validate local Agent Card JSON files")
    parser.add_argument("--smoke-test", action="store_true", help="Print instructions for the dummy GCP registration test")
    args = parser.parse_args()

    cards = validate_cards()
    print(f"Validated {len(cards)} Agent Card(s):")
    for fname, card in cards:
        print(f"  - {fname}: name={card['name']} version={card['version']} url={card['url']}")

    if args.validate_only:
        return

    settings = get_settings()
    if args.smoke_test or not settings.gcp_project_id:
        print(
            "\nPre-Week-6 GCP Agent Registry Smoke Test:\n"
            "  1. Confirm whether Google Cloud Agent Registry allows creating an entry WITHOUT\n"
            "     the ₹2,500 Cloud Billing prepayment.\n"
            "  2. Register one dummy Agent Card with url='http://127.0.0.1:8102' to confirm\n"
            "     whether plain http/localhost is accepted.\n"
            "  3. If either check is blocked, keep REGISTRY_BACKEND=local and document it openly.\n"
            "     If both succeed, set GCP_PROJECT_ID and REGISTRY_BACKEND=gcp in .env."
        )


if __name__ == "__main__":
    main()
