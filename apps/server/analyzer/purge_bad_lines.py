"""清理规则误解析产生的 order_lines，并将对应消息重新排队。"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import datetime

from sqlalchemy import delete, select, update

from shared.db.session import get_session_factory
from shared.models.message import Message
from shared.models.order_line import OrderLine

from analyzer.prefilter import is_plausible_order_line

log = logging.getLogger("analyzer.purge")

_BAD_NAME = re.compile(r"多少|怎么|谢谢|请问|订单取消|回复|猪肝.*猪蹄|咋卖|[\d]+元|✅|❌|现价|原价|多余|有没有")
_REPLY_LONG = re.compile(r"^↳\s*回复")


def _is_bad_line(line: OrderLine) -> bool:
    raw = line.raw_text or ""
    name = line.product_name or ""
    if _REPLY_LONG.search(raw.strip()) and len(raw) > 60:
        return True
    if not is_plausible_order_line(name, line.quantity, raw):
        return True
    if _BAD_NAME.search(name):
        return True
    if name in ("各", "加单", "块", "1") or len(name) <= 1:
        return True
    return False


def purge(*, dry_run: bool = False, since: datetime | None = None) -> tuple[int, int]:
    db = get_session_factory()()
    try:
        q = select(OrderLine).where(OrderLine.deleted_at.is_(None))
        if since:
            q = q.where(OrderLine.message_at >= since)
        lines = list(db.execute(q).scalars())

        bad_ids: list = []
        requeue_msg_ids: set = set()
        for line in lines:
            if not _is_bad_line(line):
                continue
            bad_ids.append(line.id)
            requeue_msg_ids.add(line.message_id)

        log.info("发现可疑 order_lines %s 条，涉及消息 %s 条", len(bad_ids), len(requeue_msg_ids))
        if dry_run:
            return len(bad_ids), len(requeue_msg_ids)

        if bad_ids:
            db.execute(delete(OrderLine).where(OrderLine.id.in_(bad_ids)))
        if requeue_msg_ids:
            db.execute(
                update(Message)
                .where(Message.id.in_(requeue_msg_ids))
                .values(parse_status="pending")
            )
        db.commit()
        return len(bad_ids), len(requeue_msg_ids)
    finally:
        db.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="清理误解析 order_lines")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--since", help="仅处理该日及之后，格式 YYYY-MM-DD")
    args = parser.parse_args()
    since = None
    if args.since:
        since = datetime.fromisoformat(args.since)
    n, m = purge(dry_run=args.dry_run, since=since)
    log.info("完成 deleted_lines=%s requeued_messages=%s dry_run=%s", n, m, args.dry_run)


if __name__ == "__main__":
    main()
