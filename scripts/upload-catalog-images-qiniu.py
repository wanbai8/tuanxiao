#!/usr/bin/env python3
"""将小毛群开团配图上传到七牛，并写回 catalog_products.cover_image。

匹配逻辑：团长公告文本含产品名 → 取前后 3 分钟内同群图片消息 → wechat-cli 解析本地路径 → 上传七牛。
"""
from __future__ import annotations

import argparse
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from sqlalchemy import select

from shared.db.session import get_session_factory
from shared.integrations.qiniu_storage import QiniuNotConfiguredError, load_qiniu_config, upload_local_file
from shared.integrations.wechat_cli_core import run_cli_data
from shared.integrations.wechat_media import resolve_image_path
from shared.models.chat import Chat
from shared.models.product_catalog import ProductCatalog
from shared.models.subscription import ChatSubscription
from shared.services.catalog_service import CatalogService

USER_XIAOMAO = "8932acca-33ea-4dfd-9982-924781e090e0"
PRIMARY_CHAT = "🔴小毛真选㊣欢乐团购2️⃣群"
ANNOUNCE_RE = re.compile(r"团品|团购价|开团价|福利价|💰")
PRODUCT_EXTRA_KEYWORDS: dict[str, list[str]] = {
    "黄心瓜": ["黄心", "油桃"],
    "泡鲁达": ["泡鲁达"],
    "香菇卷粉": ["香菇", "小卷粉"],
    "混合卷粉": ["混合", "小卷粉", "董家湾"],
}


@dataclass
class TimelineItem:
    sent_at: datetime
    kind: str
    content: str
    local_id: int | None
    sender: str


def parse_time(raw: dict) -> datetime | None:
    for key in ("time_iso", "time"):
        val = raw.get(key)
        if not isinstance(val, str) or not val.strip():
            continue
        text = val.strip().replace(" ", "T", 1) if " " in val and "T" not in val else val.strip()
        try:
            dt = datetime.fromisoformat(text)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone(timedelta(hours=8)))
        except ValueError:
            continue
    return None


def load_timeline(chat_name: str, limit: int = 600) -> list[TimelineItem]:
    data = run_cli_data(["timeline", chat_name, "--limit", str(limit)], timeout=180)
    rows = data if isinstance(data, list) else data.get("messages") or data.get("items") or []
    items: list[TimelineItem] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        sent_at = parse_time(raw)
        if sent_at is None:
            continue
        kind = (raw.get("kind") or "text").strip().lower()
        text = (raw.get("text") or "").strip()
        if not text and kind != "image":
            text = f"[{kind}]"
        msg_id = raw.get("id") if isinstance(raw.get("id"), dict) else {}
        local_id = msg_id.get("local_id")
        items.append(
            TimelineItem(
                sent_at=sent_at,
                kind=kind,
                content=text,
                local_id=int(local_id) if local_id is not None else None,
                sender=(raw.get("sender") or "").strip(),
            )
        )
    items.sort(key=lambda x: x.sent_at)
    return items


def product_in_text(name: str, text: str) -> bool:
    if name in text:
        return True
    for kw in PRODUCT_EXTRA_KEYWORDS.get(name, []):
        if kw in text:
            return True
    return False


def find_image_path(chat_name: str, local_id: int) -> str | None:
    return resolve_image_path(chat_name, local_id)


def match_product_images(
    products: list[str],
    timeline: list[TimelineItem],
    *,
    window_sec: int = 180,
) -> dict[str, TimelineItem]:
    images = [t for t in timeline if t.kind == "image" and t.local_id is not None]
    matched: dict[str, TimelineItem] = {}

    for item in timeline:
        if item.kind != "text" or not ANNOUNCE_RE.search(item.content):
            continue
        if "小毛" not in item.sender and item.sender not in ("土特产店-小毛",):
            continue
        for name in products:
            if name in matched:
                continue
            if not product_in_text(name, item.content):
                continue
            best: TimelineItem | None = None
            best_delta = timedelta.max
            for img in images:
                delta = abs(img.sent_at - item.sent_at)
                if delta <= timedelta(seconds=window_sec) and delta < best_delta:
                    best = img
                    best_delta = delta
            if best is not None:
                matched[name] = best
    return matched


def main() -> int:
    parser = argparse.ArgumentParser(description="上传产品配图到七牛")
    parser.add_argument("--user-id", default=USER_XIAOMAO)
    parser.add_argument("--chat", default=PRIMARY_CHAT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="覆盖已有 cover_image")
    args = parser.parse_args()
    user_id = uuid.UUID(args.user_id)

    db = get_session_factory()()
    try:
        cfg = load_qiniu_config(db)
        if not cfg.is_ready:
            raise QiniuNotConfiguredError("请先运行 scripts/import-qiniu-settings.py")

        products = list(
            db.execute(
                select(ProductCatalog)
                .where(ProductCatalog.user_id == user_id)
                .order_by(ProductCatalog.canonical_name)
            ).scalars()
        )
        if not products:
            print("无产品")
            return 1

        names = [p.canonical_name for p in products]
        print(f"加载群时间线: {args.chat}")
        timeline = load_timeline(args.chat)
        matched = match_product_images(names, timeline)
        print(f"匹配到配图 {len(matched)} / {len(products)}")

        uploaded = 0
        for row in products:
            if row.cover_image and not args.force and row.cover_image.startswith("http"):
                continue
            hit = matched.get(row.canonical_name)
            if not hit or hit.local_id is None:
                continue
            path = find_image_path(args.chat, hit.local_id)
            if not path:
                print(f"  跳过 {row.canonical_name}: 无本地文件 local_id={hit.local_id}")
                continue
            if args.dry_run:
                print(f"  would upload {row.canonical_name}: {path}")
                continue
            url = upload_local_file(cfg, path)
            CatalogService(db).update(row.id, cover_image=url)
            print(f"  ✓ {row.canonical_name} → {url}")
            uploaded += 1

        if not args.dry_run:
            print(f"已上传 {uploaded} 张产品图")
        return 0
    except QiniuNotConfiguredError as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
