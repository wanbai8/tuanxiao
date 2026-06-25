"""采集 + 解析守护：轮询新消息并自动解读。"""

from __future__ import annotations

import argparse
import logging
import time

from analyzer.pipeline import AnalyzerPipeline
from collector.service import CollectorService
from shared.db.session import get_session_factory
from shared.services.catalog_sync_service import CatalogSyncService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")


def run_cycle(*, use_llm: bool) -> None:
    db = get_session_factory()()
    try:
        collect = CollectorService(db).poll_all()
        log.info(
            "采集 chats=%s fetched=%s inserted=%s errors=%s",
            collect.chats_polled,
            collect.messages_fetched,
            collect.messages_inserted,
            len(collect.errors),
        )
        for err in collect.errors:
            log.warning("采集 %s", err)

        sync = CatalogSyncService(db).process_recent_announcements(auto_sync_only=True)
        if sync.scanned:
            log.info(
                "产品库同步 scanned=%s matched=%s created=%s updated=%s unchanged=%s listings=%s aliases=%s skipped=%s",
                sync.scanned,
                sync.matched,
                sync.products_created,
                sync.products_updated,
                sync.products_unchanged,
                sync.listings_created,
                sync.aliases_added,
                sync.skipped,
            )
        for err in sync.errors:
            log.warning("产品库同步 %s", err)

        pipe = AnalyzerPipeline(db, use_llm_fallback=use_llm)
        missed = pipe.requeue_missed_orders()
        if missed:
            log.info("补排队漏解析 %s 条", missed)
        result = pipe.process_pending()
        log.info(
            "解析 scanned=%s parsed=%s skipped=%s failed=%s lines=%s cancelled=%s",
            result.scanned,
            result.parsed,
            result.skipped,
            result.failed,
            result.order_lines,
            result.cancelled,
        )
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="团效助手：新消息自动采集并解读")
    parser.add_argument("--once", action="store_true", help="执行一轮后退出")
    parser.add_argument("--no-llm", action="store_true", help="禁用 LLM，仅用规则解析")
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="轮询间隔秒（默认 60，含采集+解析）",
    )
    args = parser.parse_args()
    use_llm = not args.no_llm

    if args.once:
        run_cycle(use_llm=use_llm)
        return

    log.info("自动解读守护启动 interval=%ss llm=%s", args.interval, use_llm)
    while True:
        try:
            run_cycle(use_llm=use_llm)
        except Exception as exc:
            log.exception("本轮失败: %s", exc)
        time.sleep(max(15, args.interval))


if __name__ == "__main__":
    main()
