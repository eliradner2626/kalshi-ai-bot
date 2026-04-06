"""Logging helpers."""

from __future__ import annotations

import logging


def configure_logging(level: str) -> None:
    """Configure basic structured-ish logging."""

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
