"""出站 HTTP 客户端：默认不读取系统代理环境变量。"""

from __future__ import annotations

import httpx


def async_client(**kwargs) -> httpx.AsyncClient:
    """创建 AsyncClient；trust_env=False 避免误用 ALL_PROXY 等 SOCKS 代理。"""
    kwargs.setdefault("trust_env", False)
    return httpx.AsyncClient(**kwargs)
