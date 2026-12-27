"""Sync versioned local prompts in `prompts/*.md` to Langfuse."""

from __future__ import annotations

import argparse
import sys

from config.settings import PROJECT_ROOT, get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Push prompts/*.md to Langfuse.")
    parser.add_argument("--label", default="production", help="Langfuse prompt label to apply")
    parser.add_argument("--dry-run", action="store_true", help="List prompts without uploading")
    args = parser.parse_args()

    prompts_dir = PROJECT_ROOT / "prompts"
    files = sorted(prompts_dir.glob("*.md"))
    if not files:
        print("No prompt files found in prompts/.", file=sys.stderr)
        sys.exit(1)

    settings = get_settings()
    if args.dry_run or not settings.langfuse_configured:
        reason = "dry-run requested" if args.dry_run else "LANGFUSE keys not set in .env"
        print(f"Skipping remote upload ({reason}). Local prompts ready:")
        for path in files:
            print(f"  - {path.stem} ({len(path.read_text(encoding='utf-8'))} chars)")
        return

    from langfuse import Langfuse

    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    for path in files:
        name = path.stem
        content = path.read_text(encoding="utf-8")
        client.create_prompt(name=name, prompt=content, type="text", labels=[args.label])
        print(f"Synced prompt: {name} [label={args.label}]")
    client.flush()


if __name__ == "__main__":
    main()
