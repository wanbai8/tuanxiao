#!/usr/bin/env python3
"""从团长开团公告完善产品库：介绍、规格、价格、配图、别名。

匹配：公告文本含产品名 → 取公告**之后**的图片 → 解析字段写回 catalog_products。

用法:
  apps/server/.venv/bin/python scripts/enrich-catalog-from-announcements.py --dry-run
  apps/server/.venv/bin/python scripts/enrich-catalog-from-announcements.py --product 荔枝
  apps/server/.venv/bin/python scripts/enrich-catalog-from-announcements.py --force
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
from shared.integrations.catalog_announcement import (
    ANNOUNCE_RE,
    SENDER_MARKERS,
    is_summary_announcement,
    parse_announcement,
    pick_cover_image,
    product_in_text,
)
from shared.integrations.catalog_variants import _MARKER_CHAR
from shared.integrations.qiniu_storage import QiniuNotConfiguredError, load_qiniu_config, upload_local_file
from shared.integrations.wechat_media import resolve_image_path
from shared.integrations.wechat_cli_core import run_cli_data
from shared.models.product_catalog import ProductCatalog
from shared.services.catalog_service import CatalogService

USER_XIAOMAO = "8932acca-33ea-4dfd-9982-924781e090e0"
PRIMARY_CHAT = "🔴小毛真选㊣欢乐团购2️⃣群"


@dataclass
class TimelineItem:
    sent_at: datetime
    kind: str
    content: str
    local_id: int | None
    sender: str
    chat: str = ""


_VARIANT_MARKER_RE = re.compile(_MARKER_CHAR)


def load_subscribed_chats(db, user_id: uuid.UUID) -> list[str]:
    from shared.models.chat import Chat
    from shared.models.subscription import ChatSubscription

    rows = db.execute(
        select(Chat.name)
        .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
        .where(ChatSubscription.user_id == user_id, ChatSubscription.enabled.is_(True))
        .order_by(ChatSubscription.short_name, Chat.name)
    ).scalars()
    return [n for n in rows if n]


def merge_timelines(chats: list[str], limit: int) -> list[TimelineItem]:
    merged: list[TimelineItem] = []
    for chat in chats:
        for item in load_timeline(chat, limit=limit):
            merged.append(TimelineItem(**{**item.__dict__, "chat": chat}))
    merged.sort(key=lambda x: x.sent_at)
    return merged


def detail_from_announcement(ann: TimelineItem, parsed) -> str:
    """有编号口味表时保留完整公告原文，便于解析包子①⑦。"""
    if _VARIANT_MARKER_RE.search(ann.content):
        return ann.content.strip()
    return parsed.detail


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


def load_timeline(chat_name: str, limit: int = 800) -> list[TimelineItem]:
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


def is_announcement_sender(sender: str) -> bool:
    return any(m in sender for m in SENDER_MARKERS)


def find_latest_announcement(canonical: str, timeline: list[TimelineItem]) -> TimelineItem | None:
    """最近一次含该品名的团长开团公告（用于 last_published_at）。"""
    latest: TimelineItem | None = None
    for item in timeline:
        if item.kind != "text" or not ANNOUNCE_RE.search(item.content):
            continue
        if not is_announcement_sender(item.sender):
            continue
        if not product_in_text(canonical, item.content):
            continue
        if latest is None or item.sent_at > latest.sent_at:
            latest = item
    return latest


def find_best_announcement(
    canonical: str,
    timeline: list[TimelineItem],
    *,
    count_nearby_images,
) -> tuple[TimelineItem | None, int]:
    """选配图最丰富的开团公告，跳过「团品汇总」类简讯。"""
    candidates: list[tuple[int, int, TimelineItem, int]] = []
    for i, item in enumerate(timeline):
        if item.kind != "text" or not ANNOUNCE_RE.search(item.content):
            continue
        if not is_announcement_sender(item.sender):
            continue
        if not product_in_text(canonical, item.content):
            continue
        img_count = count_nearby_images(i)
        is_summary = is_summary_announcement(item.content)
        has_variants = bool(_VARIANT_MARKER_RE.search(item.content))
        # 优先：有编号口味表 > 有图 > 非汇总 > 文本更长 > 时间更新
        score = (
            (2000 if has_variants else 0)
            + img_count * 1000
            + (0 if is_summary else 500)
            + min(len(item.content), 400)
            + i
        )
        candidates.append((score, i, item, img_count))

    if not candidates:
        return None, -1
    candidates.sort(key=lambda x: x[0], reverse=True)
    _, idx, item, _ = candidates[0]
    return item, idx


def images_near_text(
    timeline: list[TimelineItem],
    text_idx: int,
    *,
    before_sec: int = 30,
    after_sec: int = 300,
    max_images: int = 6,
) -> list[TimelineItem]:
    """取公告前后时间窗内的配图（先取公告后，不足再补公告前）。"""
    base = timeline[text_idx]
    after: list[TimelineItem] = []
    before: list[TimelineItem] = []

    for item in timeline[text_idx + 1 :]:
        delta = (item.sent_at - base.sent_at).total_seconds()
        if delta > after_sec:
            break
        if item.kind == "text" and ANNOUNCE_RE.search(item.content) and is_announcement_sender(item.sender):
            break
        if item.kind == "image" and item.local_id is not None:
            after.append(item)
            if len(after) >= max_images:
                break

    if len(after) < max_images:
        for item in reversed(timeline[:text_idx]):
            delta = (base.sent_at - item.sent_at).total_seconds()
            if delta > before_sec:
                break
            if item.kind == "image" and item.local_id is not None:
                before.insert(0, item)
                if len(before) + len(after) >= max_images:
                    break

    return (before + after)[:max_images]


def count_nearby_images(timeline: list[TimelineItem], text_idx: int) -> int:
    return len(images_near_text(timeline, text_idx, before_sec=60, after_sec=300, max_images=8))


def find_image_path(chat_name: str, local_id: int) -> str | None:
    return resolve_image_path(chat_name, local_id)


def upload_images(cfg, chat: str, image_items: list[TimelineItem]) -> list[str]:
    urls: list[str] = []
    for item in image_items:
        if item.local_id is None:
            continue
        path = find_image_path(chat, item.local_id)
        if not path:
            continue
        urls.append(upload_local_file(cfg, path))
    return urls


def should_update_field(current: str | float | list | None, new_val, *, force: bool) -> bool:
    if force:
        return bool(new_val)
    if new_val is None:
        return False
    if isinstance(new_val, str):
        return bool(new_val.strip()) and not (current or "").strip()
    if isinstance(new_val, (int, float)):
        return (not current or float(current) == 0) and float(new_val) > 0
    if isinstance(new_val, list):
        return not current and bool(new_val)
    return bool(new_val)


def main() -> int:
    parser = argparse.ArgumentParser(description="从开团公告完善产品库")
    parser.add_argument("--user-id", default=USER_XIAOMAO)
    parser.add_argument("--chat", help="指定群名（默认 2 群；与 --all-chats 互斥）")
    parser.add_argument("--all-chats", action="store_true", help="合并所有已订阅群的时间线")
    parser.add_argument("--product", help="仅处理指定品名")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="覆盖已有字段")
    parser.add_argument("--images-only", action="store_true", help="仅补无图产品")
    parser.add_argument("--fix-covers", action="store_true", help="仅按口味重选封面（不重传）")
    parser.add_argument(
        "--backfill-published-at",
        action="store_true",
        help="从群公告回填 last_published_at（不需七牛）",
    )
    parser.add_argument("--limit", type=int, default=1500)
    args = parser.parse_args()
    user_id = uuid.UUID(args.user_id)

    db = get_session_factory()()
    try:
        qiniu_cfg = load_qiniu_config(db)
        if (
            not qiniu_cfg.is_ready
            and not args.dry_run
            and not args.backfill_published_at
        ):
            raise QiniuNotConfiguredError("请先运行 scripts/import-qiniu-settings.py")

        q = select(ProductCatalog).where(ProductCatalog.user_id == user_id).order_by(ProductCatalog.canonical_name)
        if args.product:
            q = q.where(ProductCatalog.canonical_name == args.product)
        products = list(db.execute(q).scalars())
        if not products:
            print("无匹配产品")
            return 1

        if args.all_chats:
            chats = load_subscribed_chats(db, user_id)
            if not chats:
                print("无已订阅群")
                return 1
            print(f"加载 {len(chats)} 个群时间线: {', '.join(chats)}")
            timeline = merge_timelines(chats, limit=args.limit)
            image_chat = args.chat or chats[0]
        else:
            chat = args.chat or PRIMARY_CHAT
            print(f"加载群时间线: {chat}")
            timeline = load_timeline(chat, limit=args.limit)
            for item in timeline:
                item.chat = chat
            image_chat = chat
        svc = CatalogService(db)
        updated = 0

        if args.backfill_published_at:
            for row in products:
                name = row.canonical_name
                latest = find_latest_announcement(name, timeline)
                if not latest:
                    print(f"  · {name}: 未找到开团公告")
                    continue
                pub_at = latest.sent_at
                if pub_at.tzinfo is None:
                    pub_at = pub_at.replace(tzinfo=timezone.utc)
                if row.last_published_at and not args.force:
                    if row.last_published_at >= pub_at:
                        continue
                if args.dry_run:
                    print(f"  {name}: would last_published_at={pub_at.strftime('%Y-%m-%d %H:%M')}")
                    updated += 1
                    continue
                svc.update(row.id, last_published_at=pub_at)
                print(f"  ✓ {name}: {pub_at.strftime('%m-%d %H:%M')}")
                updated += 1
            print(f"\n完成：回填 {updated} 个产品发布时间")
            return 0

        for row in products:
            name = row.canonical_name
            if args.images_only and not args.force and (row.cover_image or (row.images or [])):
                continue

            if args.fix_covers:
                imgs = list(row.images or [])
                if not imgs and row.cover_image:
                    imgs = [row.cover_image]
                if not imgs:
                    print(f"  · {name}: 无 images 可修正")
                    continue
                cover = pick_cover_image(name, imgs)
                if cover and cover != row.cover_image:
                    if args.dry_run:
                        print(f"  {name}: would cover {row.cover_image[-40:]} → {cover[-40:]}")
                    else:
                        svc.update(row.id, cover_image=cover)
                        print(f"  ✓ {name}: 封面已切换")
                        updated += 1
                continue

            def _count_images(idx: int) -> int:
                return count_nearby_images(timeline, idx)

            ann, idx = find_best_announcement(name, timeline, count_nearby_images=_count_images)
            if not ann:
                print(f"  · {name}: 未找到开团公告")
                continue

            parsed = parse_announcement(ann.content, name)
            image_items = images_near_text(timeline, idx)
            image_paths = []
            for img in image_items:
                if img.local_id is not None:
                    p = find_image_path(img.chat or image_chat, img.local_id)
                    if p:
                        image_paths.append(p)

            print(f"\n=== {name} ===")
            print(f"  公告: {ann.sent_at.strftime('%m-%d %H:%M')} | 配图 {len(image_paths)} 张")
            if parsed.short_desc:
                print(f"  简介: {parsed.short_desc[:60]}")
            if parsed.spec:
                print(f"  规格: {parsed.spec}")
            if parsed.unit_price:
                print(f"  价格: {parsed.unit_price} 元/{parsed.unit or row.unit}")
            if parsed.aliases:
                print(f"  别名: {', '.join(parsed.aliases[:8])}")

            body: dict = {}
            latest = find_latest_announcement(name, timeline)
            if latest and (not row.last_published_at or args.force):
                pub_at = latest.sent_at
                if pub_at.tzinfo is None:
                    pub_at = pub_at.replace(tzinfo=timezone.utc)
                body["last_published_at"] = pub_at

            if not args.images_only:
                if should_update_field(row.short_desc, parsed.short_desc, force=args.force):
                    body["short_desc"] = parsed.short_desc
                if should_update_field(row.detail, detail_from_announcement(ann, parsed), force=args.force):
                    body["detail"] = detail_from_announcement(ann, parsed)
                if should_update_field(row.spec, parsed.spec, force=args.force):
                    body["spec"] = parsed.spec
                if parsed.unit_price and should_update_field(float(row.unit_price or 0), parsed.unit_price, force=args.force):
                    body["unit_price"] = parsed.unit_price
                if parsed.unit and should_update_field(row.unit, parsed.unit, force=args.force):
                    body["unit"] = parsed.unit
                if parsed.tags and should_update_field(row.tags, parsed.tags, force=args.force):
                    body["tags"] = parsed.tags

            image_urls: list[str] = []
            if image_paths and qiniu_cfg.is_ready:
                if args.dry_run:
                    image_urls = [f"file://{p}" for p in image_paths]
                else:
                    image_urls = upload_images(qiniu_cfg, image_chat, image_items)

            if image_urls:
                cover = pick_cover_image(name, image_urls, announcement_text=ann.content)
                if should_update_field(row.cover_image, cover, force=args.force or args.images_only):
                    body["cover_image"] = cover
                existing_images = list(row.images or [])
                if args.force or args.images_only or not existing_images:
                    body["images"] = image_urls
                elif image_urls and not existing_images:
                    body["images"] = image_urls

            if args.dry_run:
                print(f"  would update: {list(body.keys())}")
                for a in parsed.aliases:
                    print(f"  would alias: {a}")
                continue

            if body:
                svc.update(row.id, **body)
            alias_added = 0
            if not args.images_only:
                for alias in parsed.aliases:
                    try:
                        svc.add_alias(user_id, row.id, alias, source="announcement")
                        alias_added += 1
                    except Exception:
                        pass
            print(f"  ✓ 更新字段 {list(body.keys())}，别名 +{alias_added}")
            updated += 1

        print(f"\n完成：处理 {updated} 个产品")
        return 0
    except QiniuNotConfiguredError as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
