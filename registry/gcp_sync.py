"""Agent Card validator & optional Google Cloud Agent Registry notes."""

from __future__ import annotations

import argparse
import json

from config.settings import PROJECT_ROOT, get_settings

CARDS_DIR = PROJECT_ROOT / "registry" / "cards"


def validate_cards() -> list[tuple[str, dict]]:
    cards: list[tuple[str, dict]] = []
    for path in sorted(CARDS_DIR.glob("*.card.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in (
            "name",
            "description",
            "version",
            "supportedInterfaces",
            "capabilities",
            "defaultInputModes",
            "defaultOutputModes",
            "skills",
        ):
            if key not in data:
                raise ValueError(f"Card {path.name} missing required A2A v1.0 field {key!r}")
        cards.append((path.name, data))
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate local A2A v1.0 Agent Cards.")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()

    cards = validate_cards()
    print(f"Validated {len(cards)} A2A v1.0 Agent Card(s):")
    for fname, card in cards:
        url = card["supportedInterfaces"][0]["url"]
        print(f"  - {fname}: name={card['name']} version={card['version']} url={url}")

    if args.validate_only:
        return

    settings = get_settings()
    if args.smoke_test or not settings.gcp_project_id:
        print(
            "\nNote: Google Cloud Agent Registry required a ₹1,000 Cloud Billing prepayment in India. "
            "CiteMe uses AWS Agent Registry (registry/aws_sync.py) with local fallback instead."
        )


if __name__ == "__main__":
    main()
