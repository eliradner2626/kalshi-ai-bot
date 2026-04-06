"""ID helpers."""

from __future__ import annotations

from uuid import uuid4


def new_id(prefix: str) -> str:
    """Generate a simple prefixed identifier."""

    return f"{prefix}_{uuid4().hex[:16]}"
