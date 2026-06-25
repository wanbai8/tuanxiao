"""查询统计前：判断是否需要拉取新消息，并触发采集 + 解析。"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analyzer.llm import is_llm_enabled
from analyzer.pipeline import AnalyzerPipeline
from collector.service import CollectorService
from shared.models.message import Message, SyncCursor
from shared.services.member_avatar_service import MemberAvatarService
from shared.services.stats_service import StatsService

log = logging.getLogger("sync")

# 查询防抖：15 秒内重复点「查询」不重复调 wechat-cli
COLLECT_MIN_INTERVAL_SEC = 15

# 小程序「查询统计」用的轻量参数（不跑 LLM、少拉消息）
FAST_QUERY_SYNC: dict = {
    "use_llm": False,
    "analyze_limit": 15,
    "collect_limit_per_chat": 80,
    "history_timeout": 45,
}


@dataclass(frozen=True)
class SyncResult:
    ran_collect: bool
    skipped_recent: bool
    ran_analyze: bool
    messages_fetched: int
    messages_inserted: int
    parsed: int
    order_lines: int
    pending_remaining: int
    errors: tuple[str, ...]


class SyncService:
    def __init__(self, db: Session):
        self.db = db

    def sync_before_query(
        self,
        user_id: uuid.UUID,
        chat_ids: list[uuid.UUID],
        *,
        use_llm: bool | None = None,
        analyze_limit: int = 40,
        collect_limit_per_chat: int = 300,
        history_timeout: int = 120,
        run_collect: bool = True,
        run_analyze: bool = True,
    ) -> SyncResult:
        resolved = StatsService(self.db)._resolve_chat_ids(user_id, chat_ids)
        if not resolved:
            return SyncResult(False, True, False, 0, 0, 0, 0, 0, ())

        errors: list[str] = []
        ran_collect = False
        skipped_recent = False
        fetched = inserted = 0

        pending_before = self._pending_count(resolved)
        need_collect = run_collect and self._should_collect(resolved)

        if need_collect:
            ran_collect = True
            result = CollectorService(self.db).poll_chats(
                resolved,
                limit_per_chat=collect_limit_per_chat,
                history_timeout=history_timeout,
            )
            fetched = result.messages_fetched
            inserted = result.messages_inserted
            errors.extend(result.errors)
        elif run_collect:
            skipped_recent = True

        if run_collect and resolved:
            try:
                MemberAvatarService(self.db).sync_for_chat_ids(resolved)
            except Exception:
                log.exception("头像缓存同步失败 chats=%s", len(resolved))

        llm_on = use_llm if use_llm is not None else is_llm_enabled(self.db)
        ran_analyze = False
        parsed = order_lines = 0

        pending_after_collect = self._pending_count(resolved)
        if run_analyze and (pending_after_collect > 0 or inserted > 0):
            ran_analyze = True
            # ponytail: 积压时单次多消化，避免用户反复点查询数字阶梯上涨
            effective_limit = analyze_limit
            if pending_after_collect > analyze_limit:
                effective_limit = min(pending_after_collect, 500)
            pipe = AnalyzerPipeline(
                self.db,
                use_llm_fallback=llm_on,
                requeue_recent_on_run=llm_on,
            )
            analyze_result = pipe.process_pending(limit=effective_limit, chat_ids=resolved)
            parsed = analyze_result.parsed
            order_lines = analyze_result.order_lines
            if analyze_result.failed:
                errors.append(f"解析失败 {analyze_result.failed} 条")

        remaining = self._pending_count(resolved)
        return SyncResult(
            ran_collect=ran_collect,
            skipped_recent=skipped_recent and not ran_collect,
            ran_analyze=ran_analyze,
            messages_fetched=fetched,
            messages_inserted=inserted,
            parsed=parsed,
            order_lines=order_lines,
            pending_remaining=remaining,
            errors=tuple(errors),
        )

    def _should_collect(self, chat_ids: list[uuid.UUID]) -> bool:
        now = datetime.now(timezone.utc)
        for cid in chat_ids:
            cursor = self.db.get(SyncCursor, cid)
            if cursor is None or cursor.last_synced_at is None:
                return True
            age = (now - cursor.last_synced_at).total_seconds()
            if age > COLLECT_MIN_INTERVAL_SEC:
                return True
        return False

    def _pending_count(self, chat_ids: list[uuid.UUID]) -> int:
        return int(
            self.db.execute(
                select(func.count())
                .select_from(Message)
                .where(
                    Message.chat_id.in_(chat_ids),
                    Message.parse_status == "pending",
                )
            ).scalar_one()
            or 0
        )


def sync_before_query_in_thread(
    user_id: uuid.UUID,
    chat_ids: list[uuid.UUID],
    **kwargs,
) -> SyncResult:
    """供 FastAPI asyncio.to_thread 调用（独立 DB 会话）。"""
    from shared.db.session import get_session_factory

    db = get_session_factory()()
    try:
        return SyncService(db).sync_before_query(user_id, chat_ids, **kwargs)
    finally:
        db.close()


async def background_collect_for_query(user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> None:
    """后台拉微信（预留；统计查询已改回同步轻量采集）。"""
    import asyncio

    try:
        await asyncio.to_thread(
            sync_before_query_in_thread,
            user_id,
            chat_ids,
            **FAST_QUERY_SYNC,
        )
    except Exception:
        log.exception("后台采集失败 user=%s chats=%s", user_id, len(chat_ids))
