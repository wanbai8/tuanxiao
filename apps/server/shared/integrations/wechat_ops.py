"""群发封装：优先 WechatKit（本机 RPA / 远程 HTTP），回退 wechat-ops 二进制。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from shared.integrations.wechat_kit_bridge import send_image as bridge_send_image
from shared.integrations.wechat_kit_bridge import send_text as bridge_send_text


def send_text(contact: str, content: str, *, force: bool = False) -> tuple[bool, str]:
    try:
        return bridge_send_text(contact, content, force=force)
    except Exception:
        return send_text_legacy(contact, content, force=force)


def send_image(contact: str, image_path: str, *, force: bool = False) -> tuple[bool, str]:
    try:
        return bridge_send_image(contact, image_path, force=force)
    except Exception:
        return send_image_legacy(contact, image_path, force=force)


def _ops_bin() -> Path | None:
    found = shutil.which("wechat-ops")
    if found:
        return Path(found)
    local = Path.home() / ".local/bin/wechat-ops"
    return local if local.is_file() else None


def send_text_legacy(contact: str, content: str, *, force: bool = False) -> tuple[bool, str]:
    ops = _ops_bin()
    if ops is None:
        return False, "未找到 wechat-ops"
    cmd = [str(ops), "send", contact, content]
    if force:
        cmd.append("--force")
    return _run(cmd)


def send_image_legacy(contact: str, image_path: str, *, force: bool = False) -> tuple[bool, str]:
    ops = _ops_bin()
    if ops is None:
        return False, "未找到 wechat-ops"
    path = Path(image_path)
    if not path.is_file():
        return False, f"图片不存在: {image_path}"
    cmd = [str(ops), "send-image", contact, str(path)]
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
