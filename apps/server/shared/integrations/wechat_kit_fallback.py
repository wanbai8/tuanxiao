"""WechatKit HTTP 失败时是否回退本机 CLI。"""

from __future__ import annotations

from shared.integrations.wechat_kit_client import WechatKitError

# ponytail: 仅 401/400 等业务错误不回退；5xx/未实现一律 CLI
_FALLBACK_STATUS = frozenset({404, 405, 502, 503})


def should_fallback_to_cli(exc: WechatKitError) -> bool:
    code = exc.status_code
    if code is None:
        return True
    return code in _FALLBACK_STATUS
