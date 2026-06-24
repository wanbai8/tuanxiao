from __future__ import annotations

from datetime import date
from uuid import UUID


def parse_uuid_list(raw: str | None) -> list[UUID]:
    if not raw or not raw.strip():
        return []
    out: list[UUID] = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            out.append(UUID(part))
    return out


def parse_date(raw: str) -> date:
    return date.fromisoformat(raw)
