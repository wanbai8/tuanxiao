from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.deps import get_current_admin, get_database
from shared.models.user import User
from shared.schemas.mini import OrderLineOut, OrderListResponse
from shared.services.order_line_service import OrderLineService
from shared.services.stats_service import StatsService

router = APIRouter(tags=["admin-stats"])


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


@router.get("/stats/orders", response_model=OrderListResponse)
def admin_stats_orders(
    from_: str = Query(alias="from"),
    to: str = Query(),
    chat_id: str = Query(default=""),
    product: str = Query(default=""),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_database),
    _: User = Depends(get_current_admin),
) -> OrderListResponse:
    d_from = _parse_date(from_)
    d_to = _parse_date(to)
    chat_uuid = uuid.UUID(chat_id) if chat_id else None
    lines, products = StatsService(db).admin_order_lines(
        d_from,
        d_to,
        chat_id=chat_uuid,
        product=product or None,
        limit=limit,
    )
    svc = OrderLineService(db)
    return OrderListResponse(
        items=[OrderLineOut(**row) for row in svc.lines_to_out(lines)],
        total=len(lines),
        stats_stale=False,
        products=products,
    )
