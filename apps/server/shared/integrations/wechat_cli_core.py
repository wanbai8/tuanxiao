"""团效 → wechat-kit 读库桥接（保留 config/.env 的 WECHAT_CLI_DB_ROOT）。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from wechat_kit.read import (
    CLI_CANDIDATES as R266_CLI_CANDIDATES,
    DEFAULT_TIMEOUT_SEC,
    ReadCliError,
    resolve_cli,
)
from wechat_kit.read import run_cli_data as _run_cli_data
from wechat_kit.read import run_cli_json as _run_cli_json

WechatCliError = ReadCliError

_PROJECT_CONFIG_ENV = Path(__file__).resolve().parents[4] / "config" / ".env"


def _ensure_project_db_root() -> None:
    if os.environ.get("WECHAT_CLI_DB_ROOT"):
        return
    if not _PROJECT_CONFIG_ENV.is_file():
        return
    for line in _PROJECT_CONFIG_ENV.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        if key.strip() == "WECHAT_CLI_DB_ROOT":
            root = value.strip().strip('"').strip("'")
            if root:
                os.environ["WECHAT_CLI_DB_ROOT"] = root
            break


def run_cli_json(args: list[str], *, timeout: int = DEFAULT_TIMEOUT_SEC) -> dict[str, Any]:
    _ensure_project_db_root()
    return _run_cli_json(args, timeout=timeout)


def run_cli_data(args: list[str], *, timeout: int = DEFAULT_TIMEOUT_SEC) -> Any:
    _ensure_project_db_root()
    return _run_cli_data(args, timeout=timeout)


__all__ = [
    "DEFAULT_TIMEOUT_SEC",
    "R266_CLI_CANDIDATES",
    "WechatCliError",
    "resolve_cli",
    "run_cli_data",
    "run_cli_json",
]
