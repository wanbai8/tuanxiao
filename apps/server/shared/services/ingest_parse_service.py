"""消息入库后立即解析（统计查询不再触发解析）。"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analyzer.pipeline import AnalyzerPipeline, AnalyzerRunResult
from shared.models.message import Message

log = logging.getLogger("ingest_parse")


def parse_after_ingest(
    db: Session,
    chat_ids: list[uuid.UUID],
    *,
    limit: int = 500,
    use_llm: bool = False,
) -> AnalyzerRunResult | None:
    """消化指定群内 pending 消息；无待解析则跳过。"""
    ids = [c for c in chat_ids if c]
    if not ids:
        return None
    pending = int(
        db.execute(
            select(func.count())
            .select_from(Message)
            .where(
                Message.chat_id.in_(ids),
                Message.parse_status == "pending",
            )
        ).scalar_one()
        or 0
    )
    if pending <= 0:
        return None
    effective = min(pending, max(1, limit))
    pipe = AnalyzerPipeline(
        db,
        use_llm_fallback=use_llm,
        requeue_recent_on_run=False,
    )
    result = pipe.process_pending(
        limit=effective,
        chat_ids=ids,
        requeue_missed=False,
    )
    if result.parsed or result.failed:
        log.info(
            "入库解析 chats=%s pending=%s parsed=%s lines=%s failed=%s",
            len(ids),
            pending,
            result.parsed,
            result.order_lines,
            result.failed,
        )
    return result
