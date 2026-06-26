"""从 wechat-cli 定位群图片，并尽量解码为高清 JPEG（含 WXGF 原图）。"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from shared.integrations.wechat_cli_core import WechatCliError, run_cli_json
from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client
from shared.integrations.wechat_kit_fallback import should_fallback_to_cli

log = logging.getLogger(__name__)

V2_MAGIC_FULL = b"\x07\x08V2\x08\x07"
_WXCLI_CONFIG = Path.home() / ".config/wxcli/config.json"


def _aligned_aes_size(aes_size: int) -> int:
    if aes_size % 16:
        return aes_size + (16 - aes_size % 16)
    return aes_size + 16


def _load_wx_image_keys() -> tuple[bytes, int] | None:
    """读取 wxkey 写入的 V4 图片密钥（本机 ~/.config/wxcli/config.json）。"""
    if not _WXCLI_CONFIG.is_file():
        return None
    try:
        cfg = json.loads(_WXCLI_CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    raw_key = (cfg.get("image_key") or "").strip()
    if len(raw_key) < 16:
        return None
    aes_key = raw_key.encode("ascii", errors="ignore")[:16]
    xor_raw = cfg.get("image_xor_key", 0x88)
    try:
        xor_key = int(xor_raw, 0) if isinstance(xor_raw, str) else int(xor_raw)
    except (TypeError, ValueError):
        xor_key = 0x88
    return aes_key, xor_key


def _pkcs7_unpad(data: bytes) -> bytes | None:
    if not data:
        return None
    pad = data[-1]
    if pad < 1 or pad > 16 or pad > len(data):
        return None
    if data[-pad:] != bytes([pad]) * pad:
        return None
    return data[:-pad]


def decrypt_v2_dat_file(dat_path: str | Path, *, aes_key: bytes, xor_key: int) -> bytes | None:
    """解密微信 V2 .dat，返回明文（可能是 jpg/png 或 wxgf 容器）。"""
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    data = Path(dat_path).read_bytes()
    if len(data) < 15 or data[:6] != V2_MAGIC_FULL:
        return None
    aes_size, xor_size = struct.unpack_from("<LL", data, 6)
    aligned = _aligned_aes_size(aes_size)
    offset = 15
    if offset + aligned > len(data):
        return None
    cipher = Cipher(algorithms.AES(aes_key[:16]), modes.ECB(), default_backend())
    dec = cipher.decryptor()
    dec_aes = _pkcs7_unpad(dec.update(data[offset : offset + aligned]) + dec.finalize())
    if dec_aes is None:
        return None
    offset += aligned
    raw_end = len(data) - xor_size
    raw_data = data[offset:raw_end] if offset < raw_end else b""
    xor_data = data[raw_end:]
    dec_xor = bytes(b ^ (xor_key & 0xFF) for b in xor_data)
    return dec_aes + raw_data + dec_xor


def _ffmpeg_available() -> bool:
    try:
        proc = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _wxgf_to_jpeg(wxgf: bytes, out_path: Path) -> bool:
    """WXGF/HEVC 容器转 JPEG；需要本机 ffmpeg。"""
    if not _ffmpeg_available() or len(wxgf) < 8:
        return False
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wxgf-") as tmp:
        src = Path(tmp) / "in.wxgf"
        src.write_bytes(wxgf)
        # ponytail: 先试 wxgf 容器，再试裸 HEVC（部分版本解密后直接是 NALU）
        for args in (
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-frames:v", "1", str(out_path)],
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "hevc", "-i", str(src), "-frames:v", "1", str(out_path)],
        ):
            proc = subprocess.run(args, capture_output=True, timeout=120, check=False)
            if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
                return True
    return False


def _is_thumb_path(path: str) -> bool:
    name = Path(path).name
    return "_t-" in name or name.endswith("_t.dat") or "/_t." in path


def _file_size(path: str) -> int:
    try:
        return Path(path).stat().st_size
    except OSError:
        return 0


def _collect_decoded_paths(media_row: dict) -> list[tuple[str, int, bool]]:
    """(path, size, is_thumb)"""
    out: list[tuple[str, int, bool]] = []
    for img in media_row.get("images") or []:
        if isinstance(img, dict) and isinstance(img.get("path"), str):
            p = img["path"]
            if Path(p).is_file():
                out.append((p, _file_size(p), _is_thumb_path(p)))
    for res in media_row.get("resources") or []:
        if not isinstance(res, dict):
            continue
        for p in res.get("decoded_local_paths") or res.get("direct_readable_local_paths") or []:
            if isinstance(p, str) and Path(p).is_file():
                out.append((p, _file_size(p), _is_thumb_path(p)))
        for detail in res.get("local_path_details") or []:
            if not isinstance(detail, dict):
                continue
            dec = detail.get("decoded_path")
            if isinstance(dec, str) and Path(dec).is_file():
                out.append((dec, _file_size(dec), _is_thumb_path(dec)))
    return out


# ponytail: 微信未点开过的图往往只有 _t.dat（约 20KB/210px），低于此阈值视为非原图
_MIN_IMAGE_BYTES = 40_000


def is_acceptable_image(path: str) -> bool:
    """过滤缩略图/低清解码结果，避免上传后覆盖已有原图。"""
    size = _file_size(path)
    if size < _MIN_IMAGE_BYTES:
        return False
    if _is_thumb_path(path) and size < 80_000:
        return False
    return True


def _sibling_full_dat(thumb_dat: str) -> str | None:
    """xxx_t.dat 旁若存在 xxx.dat 则返回原图路径。"""
    p = Path(thumb_dat)
    if "_t.dat" not in p.name:
        return str(p) if p.is_file() else None
    full = p.with_name(p.name.replace("_t.dat", ".dat"))
    return str(full) if full.is_file() else None


def _iter_dat_paths(media_row: dict) -> list[str]:
    paths: list[str] = []
    for key in ("media_local_paths",):
        for p in media_row.get(key) or []:
            if isinstance(p, str) and p.endswith(".dat") and Path(p).is_file():
                paths.append(p)
    for res in media_row.get("resources") or []:
        if not isinstance(res, dict):
            continue
        for p in res.get("local_paths") or []:
            if isinstance(p, str) and p.endswith(".dat") and Path(p).is_file():
                paths.append(p)
    for hint in media_row.get("media_read_hints") or []:
        if not isinstance(hint, dict):
            continue
        for p in hint.get("local_paths") or []:
            if isinstance(p, str) and p.endswith(".dat") and Path(p).is_file():
                paths.append(p)
        for detail in hint.get("local_path_details") or []:
            if not isinstance(detail, dict):
                continue
            p = detail.get("path")
            if isinstance(p, str) and p.endswith(".dat") and Path(p).is_file():
                paths.append(p)
    # 去重保序
    seen: set[str] = set()
    out: list[str] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _full_dat_path(media_row: dict) -> str | None:
    """取非缩略图的 .dat 原图路径。"""
    dats = _iter_dat_paths(media_row)
    for p in dats:
        if "_t.dat" not in p:
            return p
    for p in dats:
        if "_t.dat" in p:
            sibling = _sibling_full_dat(p)
            if sibling:
                return sibling
    return None


def _cache_jpeg_path(md5: str) -> Path:
    wxid = os.environ.get("WECHAT_CLI_WXID", "T50131_be2d")
    return Path.home() / ".wechat-cli" / "media-cache" / wxid / f"{md5}-full.jpg"


def decode_full_image(dat_path: str | Path, *, md5: str | None = None) -> Path | None:
    """尽力把原图 .dat 解成 JPEG；成功返回本地路径。"""
    keys = _load_wx_image_keys()
    if keys is None:
        return None
    aes_key, xor_key = keys
    plain = decrypt_v2_dat_file(dat_path, aes_key=aes_key, xor_key=xor_key)
    if not plain:
        return None

    stem = md5 or Path(dat_path).stem.replace("_t", "").replace("_h", "")
    out = _cache_jpeg_path(stem)

    if plain[:3] == b"\xff\xd8\xff":
        out.write_bytes(plain)
        return out
    if plain[:4] == b"\x89PNG":
        out = out.with_suffix(".png")
        out.write_bytes(plain)
        return out
    if plain[:4] == b"wxgf" and _wxgf_to_jpeg(plain, out):
        return out
    return None


def _find_bubble_dat(md5: str) -> Path | None:
    """微信气泡缓存里的 _b.dat，常为已解好的高清 JPEG。"""
    root = Path.home() / "Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files"
    if not root.is_dir():
        return None
    for p in root.glob(f"*/cache/*/Message/*/Bubble/{md5}_b.dat"):
        if p.is_file():
            return p
    return None


def _decode_best_dat(media_row: dict, *, md5: str | None) -> Path | None:
    """按体积优先尝试各 .dat 路径，解出可接受的原图。"""
    candidates: list[Path] = []
    if md5:
        bubble = _find_bubble_dat(md5)
        if bubble:
            candidates.append(bubble)
    for p in _iter_dat_paths(media_row):
        path = Path(p)
        if path not in candidates:
            candidates.append(path)
    candidates.sort(key=lambda p: (("_t.dat" in p.name), -p.stat().st_size))
    for dat in candidates:
        out = decode_full_image(dat, md5=md5)
        if out and out.is_file() and is_acceptable_image(str(out)):
            return out
    return None


def prewarm_image(chat_name: str, local_id: int) -> bool:
    """采集后主动解码原图到本地缓存，供后续产品同步直接上传。"""
    return resolve_image_path(chat_name, local_id) is not None


def resolve_image_path(chat_name: str, local_id: int) -> str | None:
    """返回可读图片路径：优先原图，其次最大已解码文件。"""
    client = get_wechat_kit_client()
    if client is not None:
        try:
            payload = client.media(chat_name, local_id)
            if payload.get("acceptable") and payload.get("data_base64"):
                md5 = str(payload.get("md5") or local_id)
                out = _cache_jpeg_path(md5)
                out.write_bytes(base64.b64decode(payload["data_base64"]))
                if is_acceptable_image(str(out)):
                    return str(out)
        except WechatKitError as exc:
            if not should_fallback_to_cli(exc):
                log.debug("wechat-kit media failed chat=%s lid=%s err=%s", chat_name, local_id, exc)

    try:
        payload = run_cli_json(
            ["media", chat_name, "--local-id", str(local_id), "--include-debug=true"],
            timeout=90,
        )
    except WechatCliError:
        return None
    data = payload.get("data", payload)
    media = data.get("media") if isinstance(data, dict) else None
    if not isinstance(media, list) or not media:
        return None
    row = media[0]
    if not isinstance(row, dict):
        return None

    md5 = None
    for res in row.get("resources") or []:
        if isinstance(res, dict) and isinstance(res.get("md5"), str):
            md5 = res["md5"]
            break

    decoded = _decode_best_dat(row, md5=md5)
    if decoded:
        return str(decoded)

    if md5:
        cached = _cache_jpeg_path(md5)
        if cached.is_file() and is_acceptable_image(str(cached)):
            return str(cached)

    candidates = _collect_decoded_paths(row)
    if not candidates:
        return None
    # 优先非缩略图，再比文件大小；拒绝低清结果
    candidates.sort(key=lambda x: (x[2], -x[1]))
    for path, _size, _thumb in candidates:
        if is_acceptable_image(path):
            return path
    return None


# ponytail: 有 wxkey 配置时，WXGF 原图应明显大于 20KB 缩略图
def _self_check() -> None:
    keys = _load_wx_image_keys()
    assert keys is not None or not _WXCLI_CONFIG.is_file()
    assert _aligned_aes_size(1024) == 1040


if __name__ == "__main__":
    _self_check()
    print("ok")
