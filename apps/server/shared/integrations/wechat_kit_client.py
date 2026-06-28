"""WechatKit 外部 HTTP API 客户端（docs/external-api.md）。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import httpx

from shared.integrations.wechat_kit_auth import sign_headers
from shared.integrations.wechat_kit_config import WechatKitConfig

log = logging.getLogger(__name__)


class WechatKitClientError(RuntimeError):
    pass


class WechatKitClient:
    def __init__(self, config: WechatKitConfig, *, timeout: float = 60.0):
        if not config.base_url or not config.api_secret:
            raise WechatKitClientError("未配置 WECHAT_KIT_BASE_URL / WECHAT_KIT_API_SECRET")
        self.config = config
        self.timeout = timeout

    @classmethod
    def from_config(cls, config: WechatKitConfig) -> WechatKitClient | None:
        if not config.is_remote:
            return None
        return cls(config)

    def _headers(self, sign_body: str) -> dict[str, str]:
        return sign_headers(
            self.config.api_secret,
            sign_body,
            api_key_id=self.config.api_key_id,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        sign_body: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.config.base_url}{path}"
        if params:
            url = f"{url}?{urlencode(params, doseq=True)}"
        headers = self._headers(sign_body)
        try:
            with httpx.Client(trust_env=False, timeout=self.timeout) as client:
                resp = client.request(
                    method,
                    url,
                    headers=headers,
                    json=json_body,
                    files=files,
                    data=data,
                )
        except httpx.HTTPError as exc:
            raise WechatKitClientError(f"WechatKit 请求失败: {exc}") from exc
        if resp.status_code >= 400:
            detail = resp.text[:500]
            try:
                payload = resp.json()
                detail = str(payload.get("detail") or payload)
            except Exception:
                pass
            raise WechatKitClientError(f"WechatKit HTTP {resp.status_code}: {detail}")
        try:
            payload = resp.json()
        except json.JSONDecodeError as exc:
            raise WechatKitClientError("WechatKit 返回非 JSON") from exc
        if not isinstance(payload, dict):
            raise WechatKitClientError("WechatKit JSON 根节点必须是对象")
        if payload.get("ok") is False:
            raise WechatKitClientError(str(payload.get("detail") or payload))
        return payload

    def health(self) -> dict[str, Any]:
        url = f"{self.config.base_url}/api/v1/health"
        try:
            with httpx.Client(trust_env=False, timeout=10) as client:
                resp = client.get(url)
            return resp.json() if resp.status_code == 200 else {"ok": False, "status": resp.status_code}
        except httpx.HTTPError as exc:
            return {"ok": False, "error": str(exc)}

    def list_sessions(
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
        limit: int = 20,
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
        chat: str | None = None,
        *,
        cursor: str = "",
        since_local_id: int | None = None,
        limit: int = 50,
        mode: str = "messages",
    ) -> dict[str, Any]:
        name = (chat or "").strip()
        if mode == "messages" and name:
            sign_body = f"wechat/messages/tail\n{name}"
        else:
            sign_body = "wechat/messages/tail"
        params: dict[str, Any] = {"limit": limit, "mode": mode}
        if name:
            params["chat"] = name
        if cursor:
            params["cursor"] = cursor
        elif since_local_id is not None:
            params["since_local_id"] = since_local_id
        return self._request(
            "GET",
            "/api/v1/wechat/messages/tail",
            sign_body=sign_body,
            params=params,
        )

    def batch_avatars(self, wxids: list[str], *, fmt: str = "jpeg") -> dict[str, Any]:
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

    def voice_transcript(self, chat: str, local_id: int, *, wait_sec: int = 5) -> dict[str, Any]:
        name = chat.strip()
        return self._request(
            "POST",
            "/api/v1/wechat/voice/transcript",
            sign_body=f"wechat/voice/transcript\n{name}\n{local_id}",
            json_body={"chat": name, "local_id": local_id, "wait_sec": wait_sec},
        )

    def send_text(self, contact: str, text: str, *, force: bool | None = None) -> dict[str, Any]:
        name = contact.strip()
        data = {
            "contact": name,
            "message_type": "text",
            "text": text,
        }
        if force is None:
            force = self.config.force_send
        if force:
            data["force"] = "1"
        return self._request(
            "POST",
            "/api/v1/message/send",
            sign_body=f"message/send\n{name}",
            data=data,
        )

    def send_image(self, contact: str, image_path: str, *, force: bool | None = None) -> dict[str, Any]:
        name = contact.strip()
        path = Path(image_path)
        if not path.is_file():
            raise WechatKitClientError(f"图片不存在: {image_path}")
        data: dict[str, str] = {"contact": name, "message_type": "image"}
        if force is None:
            force = self.config.force_send
        if force:
            data["force"] = "1"
        with path.open("rb") as fh:
            files = {"image": (path.name, fh, "application/octet-stream")}
            return self._request(
                "POST",
                "/api/v1/message/send",
                sign_body=f"message/send\n{name}",
                data=data,
                files=files,
            )

    def list_subscriptions(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/subscriptions", sign_body="subscriptions")

    def create_subscription(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/subscriptions",
            sign_body="subscriptions/create",
            json_body=body,
        )

    def patch_subscription(self, sub_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}",
            sign_body=f"subscriptions/update/{sub_id}",
            json_body=body,
        )

    def delete_subscription(self, sub_id: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}",
            sign_body=f"subscriptions/delete/{sub_id}",
        )

    def resume_subscription(self, sub_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}/resume",
            sign_body=f"subscriptions/resume/{sub_id}",
        )

    def test_subscription(self, sub_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/subscriptions/{quote(sub_id, safe='')}/test",
            sign_body=f"subscriptions/test/{sub_id}",
        )
