"""开团公告配图：从群消息时间窗定位图片并上传七牛。"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.catalog_announcement import ANNOUNCE_RE, SENDER_MARKERS, pick_cover_image
from shared.integrations.qiniu_storage import load_qiniu_config, upload_local_file
from shared.integrations.wechat_cli_core import WechatCliError, run_cli_data
from shared.integrations.wechat_media import is_acceptable_image, resolve_image_path
from shared.models.chat import Chat
from shared.models.message import Message
from shared.integrations.catalog_variants import parse_variant_index_from_announcement

log = logging.getLogger(__name__)


@dataclass
class AnnouncementImages:
    cover_image: str = ""
    images: list[str] | None = None

    def __post_init__(self) -> None:
        if self.images is None:
            self.images = []


def parse_image_local_id(msg: Message) -> int | None:
    ext = (msg.external_msg_id or "").strip()
    if ext.startswith("local:"):
        try:
            return int(ext.split(":", 1)[1])
        except (TypeError, ValueError):
            return None
    return None


def _max_images_for_announcement(content: str) -> int:
    variant_n = len(parse_variant_index_from_announcement(content or ""))
    if variant_n >= 4:
        return min(15, variant_n + 2)
    return 8


def _images_near_sent_at(
    db: Session,
    chat_id: uuid.UUID,
    sent_at: datetime,
    *,
    before_sec: int = 90,
    after_sec: int = 600,
    max_images: int = 8,
) -> list[int]:
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)
    after_end = sent_at + timedelta(seconds=after_sec)
    before_start = sent_at - timedelta(seconds=before_sec)

    after_rows = list(
        db.execute(
            select(Message)
            .where(
                Message.chat_id == chat_id,
                Message.msg_type == "image",
                Message.sent_at > sent_at,
                Message.sent_at <= after_end,
            )
            .order_by(Message.sent_at.asc())
            .limit(max_images + 3)
        ).scalars()
    )
    local_ids: list[int] = []
    for msg in after_rows:
        if len(local_ids) >= max_images:
            break
        lid = parse_image_local_id(msg)
        if lid is not None:
            local_ids.append(lid)

    if len(local_ids) < max_images:
        before_rows = list(
            db.execute(
                select(Message)
                .where(
                    Message.chat_id == chat_id,
                    Message.msg_type == "image",
                    Message.sent_at >= before_start,
                    Message.sent_at < sent_at,
                )
                .order_by(Message.sent_at.desc())
                .limit(max_images)
            ).scalars()
        )
        before_ids: list[int] = []
        for msg in before_rows:
            lid = parse_image_local_id(msg)
            if lid is not None:
                before_ids.insert(0, lid)
            if len(before_ids) + len(local_ids) >= max_images:
                break
        local_ids = (before_ids + local_ids)[:max_images]
    return local_ids


@dataclass
class _TimelineItem:
    sent_at: datetime
    kind: str
    content: str
    local_id: int | None


def _parse_timeline_time(raw: dict) -> datetime | None:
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


def _load_timeline(chat_name: str, limit: int = 500) -> list[_TimelineItem]:
    data = run_cli_data(["timeline", chat_name, "--limit", str(limit)], timeout=120)
    rows = data if isinstance(data, list) else data.get("messages") or data.get("items") or []
    items: list[_TimelineItem] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        sent_at = _parse_timeline_time(raw)
        if sent_at is None:
            continue
        kind = (raw.get("kind") or "text").strip().lower()
        text = (raw.get("text") or "").strip() or f"[{kind}]"
        msg_id = raw.get("id") if isinstance(raw.get("id"), dict) else {}
        local_id = msg_id.get("local_id")
        items.append(
            _TimelineItem(
                sent_at=sent_at,
                kind=kind,
                content=text,
                local_id=int(local_id) if local_id is not None else None,
            )
        )
    items.sort(key=lambda x: x.sent_at)
    return items


def _timeline_images_near(
    chat_name: str,
    sent_at: datetime,
    content: str,
    *,
    max_images: int = 8,
) -> list[int]:
    try:
        timeline = _load_timeline(chat_name)
    except WechatCliError as exc:
        log.warning("timeline 读取失败 chat=%s: %s", chat_name, exc)
        return []
    if not timeline:
        return []

    key = re.sub(r"\s+", "", content[:120])
    text_idx: int | None = None
    for i, item in enumerate(timeline):
        if item.kind != "text":
            continue
        if abs((item.sent_at - sent_at).total_seconds()) > 180:
            continue
        blob = re.sub(r"\s+", "", item.content[:120])
        if key[:40] and key[:40] in blob:
            text_idx = i
            break
    if text_idx is None:
        return []

    after: list[int] = []
    before: list[int] = []
    base = timeline[text_idx]
    for item in timeline[text_idx + 1 :]:
        delta = (item.sent_at - base.sent_at).total_seconds()
        if delta > 600:
            break
        if item.kind == "text" and ANNOUNCE_RE.search(item.content):
            if any(m in (item.content or "") for m in SENDER_MARKERS):
                break
        if item.kind == "image" and item.local_id is not None:
            after.append(item.local_id)
            if len(after) >= max_images:
                break
    if len(after) < max_images:
        for item in reversed(timeline[:text_idx]):
            delta = (base.sent_at - item.sent_at).total_seconds()
            if delta > 90:
                break
            if item.kind == "image" and item.local_id is not None:
                before.insert(0, item.local_id)
                if len(before) + len(after) >= max_images:
                    break
    return (before + after)[:max_images]


def _upload_local_ids(
    db: Session,
    chat_name: str,
    local_ids: list[int],
    *,
    canonical_name: str,
    announcement_text: str,
) -> AnnouncementImages:
    if not local_ids:
        return AnnouncementImages()
    try:
        cfg = load_qiniu_config(db)
    except Exception:
        return AnnouncementImages()
    if not cfg.is_ready:
        return AnnouncementImages()

    urls: list[str] = []
    for lid in local_ids:
        path = resolve_image_path(chat_name, lid)
        if not path:
            log.warning("配图跳过 local_id=%s: 未解析到本地文件", lid)
            continue
        if not is_acceptable_image(path):
            log.warning(
                "配图跳过 local_id=%s: 仅缩略图或低清（%s bytes），请在微信中点开原图后再同步",
                lid,
                Path(path).stat().st_size if Path(path).is_file() else 0,
            )
            continue
        try:
            urls.append(upload_local_file(cfg, path))
        except Exception as exc:
            log.warning("上传配图失败 local_id=%s: %s", lid, exc)
    if not urls:
        return AnnouncementImages()
    cover = pick_cover_image(canonical_name, urls, announcement_text=announcement_text)
    return AnnouncementImages(cover_image=cover or urls[0], images=urls)


def resolve_announcement_images(
    db: Session,
    hit: AnnouncementHit,
    canonical_name: str,
) -> AnnouncementImages:
    chat = db.get(Chat, hit.chat_id)
    if chat is None:
        return AnnouncementImages()

    max_images = _max_images_for_announcement(hit.content)
    local_ids = _images_near_sent_at(db, hit.chat_id, hit.sent_at, max_images=max_images)
    if not local_ids:
        local_ids = _timeline_images_near(
            chat.name, hit.sent_at, hit.content, max_images=max_images
        )
    return _upload_local_ids(
        db,
        chat.name,
        local_ids,
        canonical_name=canonical_name,
        announcement_text=hit.content,
    )
