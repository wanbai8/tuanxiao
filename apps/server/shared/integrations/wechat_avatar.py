"""从微信本地 head_image.db 读取团员小头像（约 132×132 JPEG）。"""

from __future__ import annotations

import binascii
import logging
import re

import httpx

from shared.integrations.wechat_cli_core import WechatCliError, run_cli_data
from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client
from shared.integrations.wechat_kit_fallback import should_fallback_to_cli

log = logging.getLogger(__name__)

_WXID_RE = re.compile(r"^[\w@.-]{1,128}$")


def normalize_wxid(wxid: str | None) -> str:
    return (wxid or "").strip()


def is_valid_wxid(wxid: str) -> bool:
    return bool(wxid and _WXID_RE.match(wxid))


def _sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _fetch_head_image_blob(wxid: str) -> bytes | None:
    try:
        data = run_cli_data(
            [
                "sql",
                "SELECT hex(image_buffer) AS hexdata, length(image_buffer) AS n "
                f"FROM head_image WHERE username = {_sql_literal(wxid)} LIMIT 1",
                "--subdir",
                "head_image",
                "--file",
                "head_image.db",
            ],
            timeout=30,
        )
    except WechatCliError:
        return None
    rows = data.get("rows") if isinstance(data, dict) else None
    if not rows:
        return None
    row = rows[0]
    hexdata = row.get("hexdata")
    if not isinstance(hexdata, str) or not hexdata:
        return None
    try:
        blob = binascii.unhexlify(hexdata)
    except (binascii.Error, ValueError):
        return None
    if len(blob) < 4 or blob[:2] != b"\xff\xd8":
        return None
    return blob


def _fetch_contact_small_head_url(wxid: str) -> str | None:
    try:
        data = run_cli_data(
            [
                "sql",
                "SELECT small_head_url FROM contact "
                f"WHERE username = {_sql_literal(wxid)} LIMIT 1",
                "--subdir",
                "contact",
                "--file",
                "contact.db",
            ],
            timeout=30,
        )
    except WechatCliError:
        return None
    rows = data.get("rows") if isinstance(data, dict) else None
    if not rows:
        return None
    url = rows[0].get("small_head_url")
    if isinstance(url, str) and url.startswith("http"):
        return url
    return None


def _download_jpeg(url: str) -> bytes | None:
    try:
        with httpx.Client(trust_env=False, timeout=15, follow_redirects=True) as client:
            resp = client.get(url)
        if resp.status_code != 200:
            return None
        blob = resp.content
        if len(blob) >= 4 and blob[:2] == b"\xff\xd8":
            return blob
    except httpx.HTTPError as exc:
        log.debug("avatar download failed url=%s err=%s", url[:80], exc)
    return None


def fetch_small_head_jpeg(wxid: str) -> bytes | None:
    """优先 head_image.db 本地缓存；无 BLOB 时回退 contact.db 小图 CDN。"""
    wxid = normalize_wxid(wxid)
    if not is_valid_wxid(wxid):
        return None
    client = get_wechat_kit_client()
    if client is not None:
        try:
            payload = client.contact_avatars([wxid])
            for item in payload.get("avatars") or []:
                if not isinstance(item, dict) or item.get("wxid") != wxid:
                    continue
                if not item.get("found"):
                    break
                b64 = item.get("data_base64")
                if isinstance(b64, str) and b64:
                    try:
                        blob = binascii.a2b_base64(b64)
                        if len(blob) >= 4 and blob[:2] == b"\xff\xd8":
                            return blob
                    except (binascii.Error, ValueError):
                        pass
                url = item.get("url")
                if isinstance(url, str) and url.startswith("http"):
                    blob = _download_jpeg(url)
                    if blob:
                        return blob
        except WechatKitError as exc:
            if not should_fallback_to_cli(exc):
                log.debug("wechat-kit avatar failed wxid=%s err=%s", wxid, exc)
            # 502/503 等回退 CLI
    blob = _fetch_head_image_blob(wxid)
    if blob:
        return blob
    url = _fetch_contact_small_head_url(wxid)
    if not url:
        return None
    return _download_jpeg(url)


def fetch_avatars_batch(wxids: list[str]) -> dict[str, bytes]:
    """批量拉头像；WechatKit 优先，未命中项由调用方逐条 CLI 补拉。"""
    out: dict[str, bytes] = {}
    clean = [normalize_wxid(w) for w in wxids if is_valid_wxid(normalize_wxid(w))]
    if not clean:
        return out
    client = get_wechat_kit_client()
    if client is None:
        return out
    for i in range(0, len(clean), 50):
        chunk = clean[i : i + 50]
        try:
            payload = client.contact_avatars(chunk)
        except WechatKitError:
            continue
        for item in payload.get("avatars") or []:
            if not isinstance(item, dict) or not item.get("found"):
                continue
            wxid = normalize_wxid(str(item.get("wxid") or ""))
            b64 = item.get("data_base64")
            if not wxid or not isinstance(b64, str) or not b64:
                url = item.get("url")
                if isinstance(url, str) and url.startswith("http"):
                    blob = _download_jpeg(url)
                    if blob:
                        out[wxid] = blob
                continue
            try:
                blob = binascii.a2b_base64(b64)
                if len(blob) >= 4 and blob[:2] == b"\xff\xd8":
                    out[wxid] = blob
            except (binascii.Error, ValueError):
                pass
    return out
