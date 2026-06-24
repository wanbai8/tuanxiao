"""采集守护：python -m collector.main [--once]"""

from __future__ import annotations

import argparse
import logging
import time

from shared.db.session import get_session_factory

from collector.service import CollectorService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("collector")


def run_once() -> int:
    db = get_session_factory()()
    try:
        result = CollectorService(db).poll_all()
        log.info(
            "采集完成 chats=%s fetched=%s inserted=%s errors=%s",
            result.chats_polled,
            result.messages_fetched,
            result.messages_inserted,
            len(result.errors),
        )
        for err in result.errors:
            log.warning("  %s", err)
        return 1 if result.errors and result.messages_inserted == 0 else 0
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="团效助手消息采集")
    parser.add_argument("--once", action="store_true", help="执行一轮后退出")
    parser.add_argument("--interval", type=int, default=120, help="轮询间隔秒（默认 120）")
    args = parser.parse_args()

    if args.once:
        raise SystemExit(run_once())

    log.info("采集守护启动，间隔 %ss", args.interval)
    while True:
        run_once()
        time.sleep(max(30, args.interval))


if __name__ == "__main__":
    main()
