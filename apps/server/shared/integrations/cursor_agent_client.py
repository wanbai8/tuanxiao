"""Cursor Agent SDK（Local + 一次性 Agent.prompt）封装。"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.services.settings_service import SettingsService

# apps/server/shared/integrations -> 项目根 tuanxiao/
_SERVER_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = _SERVER_ROOT.parent.parent

# cursor-sdk / httpx 会读取 shell 代理变量；本服务直连 Cursor API，不走系统代理
_PROXY_ENV_KEYS = (
    "ALL_PROXY",
    "all_proxy",
    "HTTP_PROXY",
    "http_proxy",
    "HTTPS_PROXY",
    "https_proxy",
)


def _use_direct_http() -> None:
    for key in _PROXY_ENV_KEYS:
        os.environ.pop(key, None)


class CursorAgentError(RuntimeError):
    """Cursor Agent 调用失败。"""


class CursorAgentNotConfiguredError(CursorAgentError):
    """缺少 API Key 或功能未启用。"""


@dataclass(frozen=True)
class CursorAgentSettings:
    enabled: bool
    model: str
    workspace: Path


@dataclass(frozen=True)
class CursorPromptResult:
    text: str
    status: str
    latency_ms: int
    model: str


def resolve_api_key() -> str:
    key = (os.environ.get("CURSOR_API_KEY") or get_settings().cursor_api_key or "").strip()
    if not key:
        raise CursorAgentNotConfiguredError(
            "未配置 CURSOR_API_KEY，请在 config/.env 设置或在 Cursor Dashboard → Integrations 创建"
        )
    return key


def load_settings(db: Session) -> CursorAgentSettings:
    raw = SettingsService(db).get_plain_values("cursor_agent")
    workspace_raw = (raw.get("workspace_path") or "").strip()
    enabled_raw = (raw.get("enabled") or "true").strip().lower()
    return CursorAgentSettings(
        enabled=enabled_raw in ("1", "true", "yes", "on"),
        model=(raw.get("model") or "composer-2.5").strip(),
        workspace=Path(workspace_raw).expanduser() if workspace_raw else PROJECT_ROOT,
    )


def probe(api_key: str | None = None) -> tuple[str, str]:
    """管理端探活：校验 SDK 与 API Key，不发起完整 Agent 任务。"""
    _use_direct_http()
    try:
        from cursor_sdk import Cursor
    except ImportError:
        return "fail", "未安装 cursor-sdk（pip install cursor-sdk）"

    key = (api_key or "").strip()
    if not key:
        try:
            key = resolve_api_key()
        except CursorAgentNotConfiguredError as exc:
            return "unknown", str(exc)

    try:
        models = Cursor.models.list(api_key=key)
        count = len(models) if isinstance(models, list) else 0
        return "ok", f"API Key 有效，账号可见模型 {count} 个"
    except Exception as exc:
        return "fail", str(exc)


def prompt_once(
    prompt: str,
    *,
    settings: CursorAgentSettings,
    api_key: str | None = None,
) -> CursorPromptResult:
    """Local 模式一次性 Agent.prompt。"""
    if not settings.enabled:
        raise CursorAgentNotConfiguredError("管理端已关闭 Cursor Agent 解析")

    _use_direct_http()
    key = (api_key or resolve_api_key()).strip()
    workspace = settings.workspace
    if not workspace.is_dir():
        raise CursorAgentError(f"工作目录不存在: {workspace}")

    try:
        from cursor_sdk import Agent, AgentOptions, CursorAgentError as SdkError, LocalAgentOptions
    except ImportError as exc:
        raise CursorAgentError("未安装 cursor-sdk，请执行: pip install cursor-sdk") from exc

    started = time.perf_counter()
    try:
        run = Agent.prompt(
            prompt,
            AgentOptions(
                api_key=key,
                model=settings.model,
                local=LocalAgentOptions(cwd=str(workspace)),
            ),
        )
    except SdkError as exc:
        raise CursorAgentError(f"Agent 启动失败: {exc.message}") from exc

    latency_ms = int((time.perf_counter() - started) * 1000)
    return _result_from_run(run, latency_ms=latency_ms, model=settings.model)


def _agent_options(settings: CursorAgentSettings, api_key: str) -> object:
    from cursor_sdk import AgentOptions, LocalAgentOptions

    return AgentOptions(
        api_key=api_key,
        model=settings.model,
        local=LocalAgentOptions(cwd=str(settings.workspace)),
    )


def create_chat_agent(*, settings: CursorAgentSettings, api_key: str | None = None) -> str:
    """创建可多轮对话的 Cursor Agent，返回 agent_id。"""
    if not settings.enabled:
        raise CursorAgentNotConfiguredError("管理端已关闭 Cursor Agent")
    _use_direct_http()
    key = (api_key or resolve_api_key()).strip()
    if not settings.workspace.is_dir():
        raise CursorAgentError(f"工作目录不存在: {settings.workspace}")
    try:
        from cursor_sdk import Agent, CursorAgentError as SdkError
    except ImportError as exc:
        raise CursorAgentError("未安装 cursor-sdk") from exc
    try:
        agent = Agent.create(_agent_options(settings, key))
        return agent.agent_id
    except SdkError as exc:
        raise CursorAgentError(f"Agent 创建失败: {exc.message}") from exc


def send_chat_message(
    agent_id: str,
    message: str,
    *,
    settings: CursorAgentSettings,
    api_key: str | None = None,
) -> CursorPromptResult:
    """向已有 Agent 发送一条消息并等待回复。"""
    if not settings.enabled:
        raise CursorAgentNotConfiguredError("管理端已关闭 Cursor Agent")
    _use_direct_http()
    key = (api_key or resolve_api_key()).strip()
    if not settings.workspace.is_dir():
        raise CursorAgentError(f"工作目录不存在: {settings.workspace}")
    try:
        from cursor_sdk import Agent, CursorAgentError as SdkError
    except ImportError as exc:
        raise CursorAgentError("未安装 cursor-sdk") from exc

    started = time.perf_counter()
    try:
        agent = Agent.resume(agent_id, _agent_options(settings, key))
        run = agent.send(message.strip())
        result = run.wait()
    except SdkError as exc:
        raise CursorAgentError(f"Agent 对话失败: {exc.message}") from exc

    latency_ms = int((time.perf_counter() - started) * 1000)
    return _result_from_run(result, latency_ms=latency_ms, model=settings.model)


def _result_from_run(run: object, *, latency_ms: int, model: str) -> CursorPromptResult:
    status = getattr(run, "status", "unknown") or "unknown"
    if status == "error":
        raise CursorAgentError("Agent 执行失败（run status=error）")
    text = _extract_result_text(run)
    return CursorPromptResult(text=text, status=str(status), latency_ms=latency_ms, model=model)


def prompt_json(
    prompt: str,
    *,
    settings: CursorAgentSettings,
    api_key: str | None = None,
) -> tuple[dict[str, Any], CursorPromptResult]:
    """prompt_once + 从回复中解析 JSON 对象。"""
    result = prompt_once(prompt, settings=settings, api_key=api_key)
    data = _parse_json_object(result.text)
    return data, result


def _extract_result_text(run: object) -> str:
    result = getattr(run, "result", None)
    if isinstance(result, str) and result.strip():
        return result.strip()
    if result is not None:
        return str(result).strip()

    # 部分版本 result 在 transcript / messages 中
    for attr in ("transcript", "output", "text"):
        value = getattr(run, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()

    return ""


def _parse_json_object(text: str) -> dict[str, Any]:
    raw = text.strip()
    if not raw:
        raise CursorAgentError("模型返回为空")

    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines).strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CursorAgentError(f"模型返回非 JSON: {raw[:200]}") from exc

    if not isinstance(data, dict):
        raise CursorAgentError("模型 JSON 必须是对象")
    return data
