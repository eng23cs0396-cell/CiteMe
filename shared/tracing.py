"""Langfuse v5 tracing wrapper with safe offline no-op fallback."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from config.settings import get_settings

logger = logging.getLogger(__name__)


class TraceHandle:
    """Thin wrapper around a Langfuse v5 root observation (span) or no-op placeholder."""

    def __init__(self, client: Any | None = None, root_span: Any | None = None) -> None:
        self._client = client
        self._root = root_span

    @property
    def id(self) -> str | None:
        if self._root is None:
            return None
        tid = getattr(self._root, "trace_id", None)
        if tid:
            return str(tid)
        if self._client is not None:
            try:
                cur = self._client.get_current_trace_id()
                return str(cur) if cur else None
            except Exception as exc:  # noqa: BLE001  # pragma: no cover
                logger.debug("Langfuse trace_id lookup failed: %s", exc)
        return None

    def span(self, name: str, metadata: dict[str, Any] | None = None) -> None:
        if self._client is None or self._root is None:
            return
        try:
            obs = self._client.start_observation(
                name=name,
                as_type="span",
                metadata=metadata or {},
            )
            obs.end()
        except Exception as exc:  # noqa: BLE001  # pragma: no cover - observability must not break runs
            logger.debug("Langfuse span failed: %s", exc)

    def update(self, output: Any = None, metadata: dict[str, Any] | None = None) -> None:
        if self._root is None:
            return
        try:
            self._root.update(output=output, metadata=metadata or {})
        except Exception as exc:  # noqa: BLE001  # pragma: no cover
            logger.debug("Langfuse update failed: %s", exc)


class TracingClient:
    """Initializes Langfuse only when credentials exist and package is installed."""

    def __init__(self) -> None:
        settings = get_settings()
        self._client: Any | None = None
        if settings.langfuse_configured:
            try:
                from langfuse import Langfuse

                self._client = Langfuse(
                    public_key=settings.langfuse_public_key,
                    secret_key=settings.langfuse_secret_key,
                    host=settings.langfuse_host,
                )
            except Exception as exc:  # noqa: BLE001  # pragma: no cover
                logger.warning("Langfuse unavailable, using no-op tracer: %s", exc)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    @contextmanager
    def start_trace(
        self,
        name: str,
        input_data: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Iterator[TraceHandle]:
        if self._client is None:
            yield TraceHandle(None, None)
            return

        with self._client.start_as_current_observation(
            name=name,
            as_type="span",
            input=input_data or {},
            metadata=metadata or {},
        ) as root_span:
            handle = TraceHandle(self._client, root_span)
            try:
                yield handle
            finally:
                try:
                    self._client.flush()
                except Exception as exc:  # noqa: BLE001  # pragma: no cover
                    logger.debug("Langfuse flush failed: %s", exc)
