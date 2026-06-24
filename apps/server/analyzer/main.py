"""解析 worker：python -m analyzer.main [--once] [--no-llm]"""

from __future__ import annotations

import argparse
import logging
import time

from shared.db.session import get_session_factory

from analyzer.pipeline import AnalyzerPipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("analyzer")


def run_once(*, use_llm: bool, reparse_skipped: bool = False, days: int = 0) -> int:
    db = get_session_factory()()
    try:
        pipe = AnalyzerPipeline(
            db,
            use_llm_fallback=use_llm,
        )
        if reparse_skipped:
            n = pipe.requeue_skipped_orders()
            log.info("重新排队 skipped 消息 %s 条", n)
        if days > 0:
            n = pipe.requeue_recent_skipped(days=days)
            log.info("重新排队近 %s 天 skipped/failed %s 条", days, n)
        result = pipe.process_pending()
        log.info(
            "解析完成 scanned=%s parsed=%s skipped=%s failed=%s lines=%s cancelled=%s",
            result.scanned,
            result.parsed,
            result.skipped,
            result.failed,
            result.order_lines,
            result.cancelled,
        )
        return 0
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="团效助手消息解析")
    parser.add_argument("--once", action="store_true", help="执行一轮后退出")
    parser.add_argument("--no-llm", action="store_true", help="禁用 Cursor LLM，仅用规则解析")
    parser.add_argument("--reparse-skipped", action="store_true", help="重解析曾被跳过的接龙消息")
    parser.add_argument("--days", type=int, default=0, help="重排队近 N 天 skipped/failed 文本消息")
    parser.add_argument("--interval", type=int, default=60, help="轮询间隔秒")
    args = parser.parse_args()
    use_llm = not args.no_llm

    if args.once:
        raise SystemExit(run_once(use_llm=use_llm, reparse_skipped=args.reparse_skipped, days=args.days))

    log.info("解析守护启动 interval=%ss llm=%s", args.interval, use_llm)
    while True:
        run_once(use_llm=use_llm, reparse_skipped=False)
        time.sleep(max(15, args.interval))


if __name__ == "__main__":
    main()
