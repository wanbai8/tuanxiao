"""产品详情 Agent 排版生成。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from shared.integrations.cursor_agent_client import CursorAgentError, load_settings, prompt_json
from shared.models.product_catalog import ProductCatalog
from shared.services.catalog_service import CatalogService

_LAYOUT_PROMPT = """你是社区团购产品详情页排版助手。根据产品信息生成结构化详情布局 JSON。

产品名：{name}
简介：{short_desc}
详情：{detail}
标签：{tags}
公告：{announcement}

只输出一个 JSON 对象（不要 markdown）：
{{
  "theme": "warm_grocery",
  "themes_available": ["minimal", "warm_grocery", "editorial"],
  "blocks": [
    {{"type": "hero", "image_index": 0}},
    {{"type": "price_tag", "emphasis": true}},
    {{"type": "bullet_list", "items": ["要点1", "要点2"]}},
    {{"type": "rich_text", "content": "段落文字"}}
  ]
}}

blocks 类型仅允许：hero, price_tag, bullet_list, rich_text, tag_row
bullet_list items 2-6 条，从详情提炼，不要编造未提及的产地/功效
rich_text 用简洁中文，可分段
"""

_DEFAULT_LAYOUT = {
    "theme": "warm_grocery",
    "themes_available": ["minimal", "warm_grocery", "editorial"],
    "blocks": [
        {"type": "hero", "image_index": 0},
        {"type": "price_tag", "emphasis": True},
        {"type": "rich_text", "content": ""},
    ],
    "generated_at": None,
}


class ProductLayoutService:
    def __init__(self, db: Session):
        self.db = db

    def generate(self, catalog_id: uuid.UUID, *, announcement: str = "") -> dict:
        product = CatalogService(self.db).get_for_admin(catalog_id)
        prompt = _LAYOUT_PROMPT.format(
            name=product.canonical_name,
            short_desc=product.short_desc or "",
            detail=(product.detail or "")[:2000],
            tags=", ".join(product.tags or []),
            announcement=announcement[:500],
        )
        try:
            settings = load_settings(self.db)
            result, _meta = prompt_json(prompt, settings=settings)
            if not isinstance(result, dict) or "blocks" not in result:
                raise CursorAgentError("invalid layout json")
            layout = {
                "theme": result.get("theme") or "warm_grocery",
                "themes_available": result.get("themes_available")
                or ["minimal", "warm_grocery", "editorial"],
                "blocks": result.get("blocks") or _DEFAULT_LAYOUT["blocks"],
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        except CursorAgentError:
            layout = dict(_DEFAULT_LAYOUT)
            if product.detail:
                layout["blocks"] = [
                    {"type": "hero", "image_index": 0},
                    {"type": "price_tag", "emphasis": True},
                    {"type": "rich_text", "content": product.detail},
                ]
            layout["generated_at"] = datetime.now(timezone.utc).isoformat()

        product.detail_layout = layout
        self.db.commit()
        self.db.refresh(product)
        return layout
