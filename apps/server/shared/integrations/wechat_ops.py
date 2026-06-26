"""群发封装：优先 WechatKit HTTP，回退本机 `wechat send`。"""

from __future__ import annotations

import subprocess
from pathlib import Path

from wechat_kit.bin import resolve_wechat

from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client


def send_text(contact: str, content: str, *, force: bool = False) -> tuple[bool, str]:
    client = get_wechat_kit_client()
    if client is not None:
        try:
            return client.send_text(contact, content, force=force)
        except WechatKitError as exc:
            return False, str(exc)
    try:
        wechat = resolve_wechat()
    except FileNotFoundError as exc:
        return False, str(exc)
    cmd = [wechat, "send", contact, content]
    if force:
        cmd.append("--force")
    return _run(cmd)


def send_image(contact: str, image_path: str, *, force: bool = False) -> tuple[bool, str]:
    client = get_wechat_kit_client()
    if client is not None:
        try:
            return client.send_image(contact, image_path, force=force)
        except WechatKitError as exc:
            return False, str(exc)
    try:
        wechat = resolve_wechat()
    except FileNotFoundError as exc:
        return False, str(exc)
    path = Path(image_path)
    if not path.is_file() and not image_path.strip().startswith(("http://", "https://")):
        return False, f"图片不存在: {image_path}"
    cmd = [wechat, "send-image", contact, str(path)]
    if force:
        cmd.append("--force")
    return _run(cmd)


def _run(cmd: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False, "发送超时"
    out = (proc.stdout or proc.stderr or "").strip()
    return proc.returncode == 0, out or ("成功" if proc.returncode == 0 else "发送失败")
