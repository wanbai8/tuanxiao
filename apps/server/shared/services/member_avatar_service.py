from __future__ import annotations

import logging
import re
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.wechat_avatar import fetch_avatars_batch, fetch_small_head_jpeg, is_valid_wxid, normalize_wxid
from shared.models.message import Message
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription

log = logging.getLogger(__name__)

_FILENAME_SAFE = re.compile(r"[^a-zA-Z0-9@._-]+")


class MemberAvatarService:
    def __init__(self, db: Session | None = None):
        self.db = db

    @staticmethod
    def storage_dir() -> Path:
        root = Path(__file__).resolve().parents[2] / "data" / "member-avatars"
        root.mkdir(parents=True, exist_ok=True)
        return root

    @staticmethod
    def cache_filename(wxid: str) -> str:
        safe = _FILENAME_SAFE.sub("_", normalize_wxid(wxid))
        return f"{safe}.jpg"

    def cache_path(self, wxid: str) -> Path:
        return self.storage_dir() / self.cache_filename(wxid)

    @staticmethod
    def public_path(wxid: str) -> str:
        wxid = normalize_wxid(wxid)
        if not is_valid_wxid(wxid):
            return ""
        return f"/api/v1/member-avatars/{quote(wxid, safe='')}.jpg"

    def ensure_cached(self, wxid: str) -> bool:
        wxid = normalize_wxid(wxid)
        if not is_valid_wxid(wxid):
            return False
        path = self.cache_path(wxid)
        if path.is_file() and path.stat().st_size > 0:
            return True
        blob = fetch_small_head_jpeg(wxid)
        if not blob:
            return False
        path.write_bytes(blob)
        return True

    def sync_wxids(self, wxids: set[str]) -> int:
        valid = [normalize_wxid(w) for w in wxids if is_valid_wxid(normalize_wxid(w))]
        if not valid:
            return 0
        batch = fetch_avatars_batch(valid)
        saved = 0
        for wxid in valid:
            path = self.cache_path(wxid)
            if path.is_file() and path.stat().st_size > 0:
                saved += 1
                continue
            blob = batch.get(wxid) or fetch_small_head_jpeg(wxid)
            if not blob:
                continue
            path.write_bytes(blob)
            saved += 1
        return saved

    def sync_for_chat_ids(self, chat_ids: list) -> int:
        if self.db is None or not chat_ids:
            return 0
        wxids = set(
            self.db.execute(
                select(Message.sender_external_id)
                .where(
                    Message.chat_id.in_(chat_ids),
                    Message.sender_external_id.isnot(None),
                    Message.sender_external_id != "",
                )
                .distinct()
            ).scalars()
        )
        wxids = {normalize_wxid(w) for w in wxids if w}
        return self.sync_wxids(wxids)

    def sync_for_user(self, user_id) -> int:
        if self.db is None:
            return 0
        chat_ids = list(
            self.db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )
        return self.sync_for_chat_ids(chat_ids)

    def url_map(self, wxids: set[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for wxid in wxids:
            wxid = normalize_wxid(wxid)
            if not wxid:
                continue
            if self.cache_path(wxid).is_file():
                out[wxid] = self.public_path(wxid)
        return out

    def sender_wxid_by_message_id(self, message_ids: set) -> dict:
        if self.db is None or not message_ids:
            return {}
        rows = self.db.execute(
            select(Message.id, Message.sender_external_id).where(Message.id.in_(message_ids))
        ).all()
        return {
            row.id: normalize_wxid(row.sender_external_id)
            for row in rows
            if row.sender_external_id
        }

    def avatar_url_for_line(self, line: OrderLine, wxid_by_message: dict) -> str:
        if not line.message_id:
            return ""
        wxid = wxid_by_message.get(line.message_id, "")
        if not wxid:
            return ""
        return self.url_map({wxid}).get(wxid, "")
