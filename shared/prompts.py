"""Prompt loader: Langfuse-first with local `prompts/*.md` fallback."""

from __future__ import annotations

import logging
from pathlib import Path

from config.settings import PROJECT_ROOT, get_settings

logger = logging.getLogger(__name__)


def load_prompt(prompt_name: str, *, label: str = "production") -> tuple[str, str]:
    """Return `(prompt_text, prompt_version)` from Langfuse or local `prompts/{name}.md`."""
    settings = get_settings()
    if settings.langfuse_configured:
        try:
            from langfuse import Langfuse

            client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )
            prompt = client.get_prompt(prompt_name, label=label)
            version = f"{prompt_name}@v{getattr(prompt, 'version', label)}"
            return str(prompt.prompt), version
        except Exception as exc:  # noqa: BLE001 - fall back to local mirror offline
            logger.debug("Falling back to local prompt for %s: %s", prompt_name, exc)

    local_path: Path = PROJECT_ROOT / "prompts" / f"{prompt_name}.md"
    if not local_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {local_path}")
    return local_path.read_text(encoding="utf-8"), prompt_name
