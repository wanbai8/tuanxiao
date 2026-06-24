"""r266-tech/wechat-cli 底层调用（collector / API 共用）。"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

R266_CLI_CANDIDATES = (
    Path.home() / ".local/bin/wechat-cli",
    Path.home() / ".local/share/wechat-cli/wechat-cli",
)
DEFAULT_TIMEOUT_SEC = 120
_PROJECT_CONFIG_ENV = Path(__file__).resolve().parents[4] / "config" / ".env"


class WechatCliError(RuntimeError):
    pass


def resolve_cli() -> str:
    override = (os.environ.get("WECHAT_CLI_BIN") or "").strip()
    if override:
        path = Path(override).expanduser()
        if path.is_file():
            return str(path)
        raise WechatCliError(f"WECHAT_CLI_BIN 不存在: {override}")

    for path in R266_CLI_CANDIDATES:
        if path.is_file():
            return str(path)

    raise WechatCliError(
        "未找到 r266 wechat-cli。请安装: "
        "curl -fsSL https://raw.githubusercontent.com/r266-tech/wechat-cli/main/scripts/install-release.sh | zsh"
    )


def _unwrap_envelope(payload: dict[str, Any]) -> Any:
    if payload.get("ok") is False:
        err = payload.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or err.get("code") or json.dumps(err, ensure_ascii=False)
        else:
            msg = str(err or "wechat-cli 返回错误")
        raise WechatCliError(msg)
    if "ok" in payload and payload.get("ok") is True:
        return payload.get("data")
    return payload


def _cli_env() -> dict[str, str]:
    env = os.environ.copy()
    if env.get("WECHAT_CLI_DB_ROOT"):
        return env
    if not _PROJECT_CONFIG_ENV.is_file():
        return env
    for line in _PROJECT_CONFIG_ENV.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        if key.strip() == "WECHAT_CLI_DB_ROOT":
            root = value.strip().strip('"').strip("'")
            if root:
                env["WECHAT_CLI_DB_ROOT"] = root
            break
    return env


def run_cli_json(args: list[str], *, timeout: int = DEFAULT_TIMEOUT_SEC) -> dict[str, Any]:
    cli = resolve_cli()
    try:
        proc = subprocess.run(
            [cli, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_cli_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise WechatCliError(f"wechat-cli 超时（>{timeout}s）") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "wechat-cli 执行失败").strip()
        raise WechatCliError(err)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise WechatCliError("wechat-cli 返回非 JSON") from exc
    if not isinstance(payload, dict):
        raise WechatCliError("wechat-cli JSON 根节点必须是对象")
    return payload


def run_cli_data(args: list[str], *, timeout: int = DEFAULT_TIMEOUT_SEC) -> Any:
    payload = run_cli_json(args, timeout=timeout)
    return _unwrap_envelope(payload)
