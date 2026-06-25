from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import HTTPException, status


def parse_uuid_list(raw: str | None) -> list[UUID]:
    if not raw or not raw.strip():
        return []
    out: list[UUID] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(UUID(part))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"非法群 ID: {part}",
            ) from None
    return out


def parse_date(raw: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"非法日期: {raw}",
        ) from None
