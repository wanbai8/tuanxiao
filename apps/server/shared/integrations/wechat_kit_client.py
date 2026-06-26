"""WechatKit external-api HTTP 客户端（HMAC 鉴权）。"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from shared.integrations.wechat_kit_config import WechatKitConfig, get_wechat_kit_config

log = logging.getLogger(__name__)


class WechatKitError(Exception):
    """WechatKit HTTP 或业务错误。"""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def sign_headers(secret: str, sign_body: str, *, api_key_id: str | None = None) -> dict[str, str]:
    ts = str(int(time.time()))
    msg = f"{ts}\n{sign_body}".encode()
    sig = hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    headers = {"X-Timestamp": ts, "X-Signature": sig}
    if api_key_id:
        headers["X-Api-Key-Id"] = api_key_id
    return headers


def verify_webhook_signature(
    secret: str,
    timestamp: str,
    body: str,
    signature: str,
    *,
    max_skew_sec: int = 300,
) -> bool:
    if not timestamp or not signature:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts) > max_skew_sec:
        return False
    expected = hmac.new(
        secret.encode(),
        f"{timestamp}\n{body}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


class WechatKitClient:
    def __init__(self, config: WechatKitConfig) -> None:
        self._cfg = config

    def _headers(self, sign_body: str) -> dict[str, str]:
        return sign_headers(self._cfg.api_secret, sign_body, api_key_id=self._cfg.api_key_id)

    def _request(
        self,
        method: str,
        path: str,
        *,
        sign_body: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._cfg.base_url}{path}"
        headers = self._headers(sign_body)
        try:
            with httpx.Client(timeout=self._cfg.request_timeout_sec, trust_env=False) as client:
                resp = client.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    data=data,
                    files=files,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise WechatKitError(f"WechatKit 请求失败: {exc}") from exc
        if resp.status_code >= 400:
            detail = resp.text[:500]
            try:
                payload = resp.json()
                detail = str(payload.get("detail") or payload)
            except Exception:
                pass
            raise WechatKitError(
                f"WechatKit {resp.status_code}: {detail}",
                status_code=resp.status_code,
            )
        try:
            payload = resp.json()
        except json.JSONDecodeError as exc:
            raise WechatKitError("WechatKit 响应非 JSON") from exc
        if not payload.get("ok", True):
            raise WechatKitError(str(payload.get("error") or payload))
        return payload

    def health(self) -> dict[str, Any]:
        url = f"{self._cfg.base_url}/api/v1/health"
        with httpx.Client(timeout=10, trust_env=False) as client:
            resp = client.get(url)
        resp.raise_for_status()
        return resp.json()

    def sessions(
        self,
        *,
        keyword: str = "",
        limit: int = 200,
        type_filter: str = "group",
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/api/v1/wechat/sessions",
            sign_body="wechat/sessions",
            params={
                "keyword": keyword,
                "limit": limit,
                "type_filter": type_filter,
                "offset": offset,
            },
        )

    def timeline(
        self,
        chat: str,
        *,
        limit: int = 200,
        offset: int = 0,
        display_order: str = "desc",
    ) -> dict[str, Any]:
        name = chat.strip()
        return self._request(
            "GET",
            "/api/v1/wechat/messages/timeline",
            sign_body=f"wechat/messages/timeline\n{name}",
            params={
                "chat": name,
                "limit": limit,
                "offset": offset,
                "display_order": display_order,
            },
        )

    def tail(
        self,
        chat: str = "",
        *,
        cursor: str = "",
        since_local_id: int | None = None,
        limit: int = 50,
        mode: str = "messages",
    ) -> dict[str, Any]:
        name = chat.strip()
        sign_body = f"wechat/messages/tail\n{name}" if name else "wechat/messages/tail"
        params: dict[str, Any] = {"limit": limit, "mode": mode}
        if name:
            params["chat"] = name
        if cursor:
            params["cursor"] = cursor
        if since_local_id is not None:
            params["since_local_id"] = since_local_id
        return self._request(
            "GET",
            "/api/v1/wechat/messages/tail",
            sign_body=sign_body,
            params=params,
        )

    def send_text(self, contact: str, text: str, *, force: bool | None = None) -> tuple[bool, str]:
        name = contact.strip()
        data: dict[str, str] = {
            "contact": name,
            "message_type": "text",
            "text": text,
        }
        if force if force is not None else self._cfg.force_send:
            data["force"] = "1"
        payload = self._request(
            "POST",
            "/api/v1/message/send",
            sign_body=f"message/send\n{name}",
            data=data,
        )
        sent = bool(payload.get("sent"))
        err = payload.get("error")
        return sent, str(err or ("成功" if sent else "发送失败"))

    def send_image(self, contact: str, image_path: str, *, force: bool | None = None) -> tuple[bool, str]:
        name = contact.strip()
        path = _resolve_image_file(image_path)
        data: dict[str, str] = {
            "contact": name,
            "message_type": "image",
        }
        if force if force is not None else self._cfg.force_send:
            data["force"] = "1"
        with path.open("rb") as fh:
            files = {"image": (path.name, fh, "image/jpeg")}
            payload = self._request(
                "POST",
                "/api/v1/message/send",
                sign_body=f"message/send\n{name}",
                data=data,
                files=files,
            )
        sent = bool(payload.get("sent"))
        err = payload.get("error")
        return sent, str(err or ("成功" if sent else "发送失败"))

    # --- 订阅 Webhook（external-api §5）---

    def list_subscriptions(self) -> list[dict[str, Any]]:
        payload = self._request("GET", "/api/v1/subscriptions", sign_body="subscriptions")
        items = payload.get("subscriptions")
        return items if isinstance(items, list) else []

    def create_subscription(
        self,
        *,
        chats: list[str],
        callback_url: str,
        webhook_secret: str | None = None,
        kind_filter: list[str] | None = None,
        delivery: str = "batch",
        poll_interval_sec: int = 2,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "chats": chats,
            "callback_url": callback_url,
            "subscription_type": "message",
            "delivery": delivery,
            "poll_interval_sec": poll_interval_sec,
            "from_me": False,
        }
        if kind_filter:
            body["kind_filter"] = kind_filter
        secret = webhook_secret or self._cfg.webhook_secret
        if secret:
            body["webhook_secret"] = secret
        return self._request(
            "POST",
            "/api/v1/subscriptions",
            sign_body="subscriptions/create",
            json_body=body,
        )

    def patch_subscription(self, sub_id: str, **fields: Any) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}",
            sign_body=f"subscriptions/update/{sub_id}",
            json_body=fields,
        )

    def delete_subscription(self, sub_id: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}",
            sign_body=f"subscriptions/delete/{sub_id}",
        )

    # --- 头像 / 媒体 / 语音转写 ---

    def contact_avatars(self, wxids: list[str], *, fmt: str = "jpeg") -> dict[str, Any]:
        joined = ",".join(w.strip() for w in wxids if w.strip())
        return self._request(
            "GET",
            "/api/v1/wechat/contacts/avatars",
            sign_body="wechat/contacts/avatars",
            params={"wxids": joined, "format": fmt},
        )

    def media(
        self,
        chat: str,
        local_id: int,
        *,
        min_bytes: int = 40_000,
        delivery: str = "base64",
    ) -> dict[str, Any]:
        name = chat.strip()
        return self._request(
            "GET",
            "/api/v1/wechat/media",
            sign_body=f"wechat/media\n{name}\n{local_id}",
            params={
                "chat": name,
                "local_id": local_id,
                "min_bytes": min_bytes,
                "delivery": delivery,
            },
        )

    def voice_transcript(
        self,
        chat: str,
        local_id: int,
        *,
        wait_sec: int = 5,
    ) -> dict[str, Any]:
        name = chat.strip()
        return self._request(
            "POST",
            "/api/v1/wechat/voice/transcript",
            sign_body=f"wechat/voice/transcript\n{name}\n{local_id}",
            json_body={"chat": name, "local_id": local_id, "wait_sec": wait_sec},
        )


def get_wechat_kit_client() -> WechatKitClient | None:
    cfg = get_wechat_kit_config()
    if cfg is None:
        return None
    return WechatKitClient(cfg)


def _resolve_image_file(path_or_url: str) -> Path:
    raw = path_or_url.strip()
    if raw.startswith(("http://", "https://")):
        import tempfile

        with httpx.Client(timeout=60, follow_redirects=True, trust_env=False) as client:
            resp = client.get(raw)
        if resp.status_code != 200:
            raise WechatKitError(f"图片下载失败: HTTP {resp.status_code}")
        suffix = ".jpg"
        tmp = Path(tempfile.mkstemp(suffix=suffix)[1])
        tmp.write_bytes(resp.content)
        return tmp
    path = Path(raw)
    if not path.is_file():
        raise WechatKitError(f"图片不存在: {raw}")
    return path
