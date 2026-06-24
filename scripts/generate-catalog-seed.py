#!/usr/bin/env python3
"""从小毛群订单 + 开团公告生成团长产品库种子数据。

用法:
  apps/server/.venv/bin/python scripts/generate-catalog-seed.py --user-id <UUID>
  apps/server/.venv/bin/python scripts/generate-catalog-seed.py --user-id <UUID> --apply
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from sqlalchemy import select, text

from shared.db.session import get_session_factory
from shared.models.order_line import OrderLine
from shared.models.subscription import ChatSubscription
from shared.services.catalog_service import CatalogService

USER_XIAOMAO = "8932acca-33ea-4dfd-9982-924781e090e0"

# 已归并到标准品名的旧库记录，--apply 时软删除
PRUNE_CANONICAL = [
    "好鲁达",
    "小卷粉香菇",
    "@②土特产店-小毛\u2005泡鲁达",
    "叉烧包1份糖腿包",
    "菖蒲艾叶",
    "凉卷粉",
    "小西瓜",
]

# 解析噪声品名，不入库
JUNK_NAMES = {
    "。谢谢！",
    "未命名",
    "[流泪]10块钱",
    "@②土特产店-小毛\u2005给我留",
    "叉烧包1份糖腿包",
    "芒果2斤   菠萝饭",
}

# 别名归并到标准品名
ALIAS_TO_CANONICAL: dict[str, str] = {
    "连雾": "莲雾",
    "掛饰": "挂饰",
    "平安挂饰": "挂饰",
    "好鲁达": "泡鲁达",
    "@②土特产店-小毛\u2005泡鲁达": "泡鲁达",
    "凉卷粉": "卷粉",
    "小卷粉香菇": "香菇卷粉",
    "混合卷粉": "混合卷粉",
}

# 公告价 + 单位 + 分类（人工从开团文案整理，可迭代）
ENRICHMENT: dict[str, dict] = {
    "生蚝": {
        "unit": "件",
        "unit_price": 18.9,
        "spec": "中大蚝14~16个/件",
        "category": "海鲜",
        "short_desc": "鹅蛋牌深海生蚝，泡沫箱装",
        "aliases": ["鹅蛋生蚝", "深海生蚝"],
        "tags": ["海鲜", "生蚝"],
    },
    "荔枝": {
        "unit": "公斤",
        "unit_price": 68.0,
        "spec": "中大果无核荔枝",
        "category": "水果",
        "short_desc": "有机无核荔枝，基地直采",
        "aliases": ["无核荔枝", "有机荔枝"],
        "tags": ["水果", "荔枝"],
    },
    "莲雾": {
        "unit": "公斤",
        "unit_price": 29.0,
        "spec": "海南黑金刚大果",
        "category": "水果",
        "short_desc": "黑金刚莲雾，含水量高",
        "aliases": ["黑金刚莲雾", "海南莲雾"],
        "is_weighted": True,
        "tags": ["水果", "莲雾"],
    },
    "紫洋芋": {
        "unit": "公斤",
        "unit_price": 7.9,
        "spec": "丽江紫洋芋大果",
        "category": "蔬菜",
        "short_desc": "农科院丽江紫洋芋",
        "aliases": ["丽江紫洋芋", "紫土豆"],
        "is_weighted": True,
        "tags": ["蔬菜", "洋芋"],
    },
    "黄心瓜": {
        "unit": "个",
        "unit_price": 15.9,
        "spec": "约2公斤/个",
        "category": "水果",
        "short_desc": "厚尊黄心瓜福利瓜",
        "aliases": ["黄心油桃", "厚尊黄心瓜"],
        "tags": ["水果", "瓜"],
    },
    "火烧肉米线": {
        "unit": "份",
        "unit_price": 14.9,
        "spec": "云边腾冲招牌火烧肉干拌",
        "category": "米线小吃",
        "short_desc": "火烧肉干拌米线",
        "aliases": ["火烧肉干拌米线", "腾冲火烧肉米线"],
        "tags": ["米线", "熟食"],
    },
    "凉米线": {
        "unit": "份",
        "unit_price": 14.9,
        "spec": "火烧肉凉米线",
        "category": "米线小吃",
        "short_desc": "云边腾冲火烧肉凉米线",
        "aliases": ["火烧肉凉米线", "菠萝火烧肉凉米线"],
        "tags": ["米线"],
    },
    "回饼": {
        "unit": "盒",
        "unit_price": 22.0,
        "spec": "500克/盒",
        "category": "点心",
        "short_desc": "个旧冬瓜回饼",
        "aliases": ["冬瓜回饼", "个旧回饼"],
        "tags": ["点心", "个旧"],
    },
    "李子": {
        "unit": "公斤",
        "unit_price": 19.0,
        "spec": "五月脆李子",
        "category": "水果",
        "short_desc": "姨妈家生态五月脆",
        "aliases": ["五月脆", "五月脆李子"],
        "is_weighted": True,
        "tags": ["水果", "李子"],
    },
    "混合卷粉": {
        "unit": "份",
        "unit_price": 14.0,
        "spec": "董家湾76号",
        "category": "米线小吃",
        "short_desc": "越南小卷粉混合口味",
        "aliases": ["董家湾卷粉", "小卷粉"],
        "tags": ["卷粉", "小吃"],
    },
    "香菇卷粉": {
        "unit": "份",
        "unit_price": 14.0,
        "spec": "董家湾76号香菇馅",
        "category": "米线小吃",
        "short_desc": "董家湾香菇小卷粉",
        "aliases": ["小卷粉香菇", "香菇小卷粉"],
        "tags": ["卷粉"],
    },
    "木耳卷粉": {
        "unit": "份",
        "unit_price": 14.0,
        "spec": "董家湾76号",
        "category": "米线小吃",
        "short_desc": "董家湾木耳小卷粉",
        "aliases": [],
        "tags": ["卷粉"],
    },
    "泡鲁达": {
        "unit": "份",
        "unit_price": 12.0,
        "spec": "董家湾76号",
        "category": "饮品甜点",
        "short_desc": "傣味泡鲁达",
        "aliases": ["好鲁达"],
        "tags": ["甜品"],
    },
    "卷粉": {
        "unit": "份",
        "unit_price": 14.0,
        "category": "米线小吃",
        "short_desc": "凉卷粉/卷粉",
        "aliases": ["凉卷粉"],
        "tags": ["卷粉"],
    },
    "叉烧包": {
        "unit": "份",
        "unit_price": 8.5,
        "spec": "5个/份",
        "category": "点心",
        "short_desc": "桃源破酥叉烧包",
        "aliases": ["破酥叉烧包"],
        "tags": ["包子", "破酥包"],
    },
    "黄焖鸡": {
        "unit": "份",
        "unit_price": 39.9,
        "spec": "净鸡500克/份",
        "category": "熟食",
        "short_desc": "沾益辣子鸡/黄焖鸡现炒",
        "aliases": ["沾益辣子鸡", "辣子鸡"],
        "tags": ["熟食", "鸡肉"],
    },
    "芒果": {
        "unit": "公斤",
        "unit_price": 14.9,
        "spec": "太阳蜜芒",
        "category": "水果",
        "short_desc": "太阳蜜芒，核薄肉厚",
        "aliases": ["太阳蜜芒", "蜜芒"],
        "is_weighted": True,
        "tags": ["水果", "芒果"],
    },
    "西瓜": {
        "unit": "个",
        "unit_price": 0,
        "category": "水果",
        "short_desc": "时令西瓜",
        "aliases": ["小西瓜"],
        "tags": ["水果", "西瓜"],
    },
    "小香粽": {
        "unit": "袋",
        "unit_price": 0,
        "category": "节庆",
        "short_desc": "小香粽",
        "aliases": [],
        "tags": ["端午", "粽子"],
    },
    "粽子": {
        "unit": "个",
        "unit_price": 0,
        "category": "节庆",
        "short_desc": "传统粽子",
        "aliases": [],
        "tags": ["端午"],
    },
    "菖蒲": {
        "unit": "份",
        "unit_price": 0,
        "category": "节庆",
        "short_desc": "端午菖蒲",
        "aliases": ["菖蒲艾叶"],
        "tags": ["端午"],
    },
    "挂饰": {
        "unit": "个",
        "unit_price": 0,
        "category": "百货",
        "short_desc": "平安挂饰",
        "aliases": ["掛饰", "平安挂饰"],
        "tags": ["节庆"],
    },
    "鹅掌": {
        "unit": "只",
        "unit_price": 6.0,
        "category": "熟食",
        "short_desc": "富民卤鹅掌",
        "aliases": [],
        "tags": ["卤味"],
    },
    "乳饼": {
        "unit": "份",
        "unit_price": 55.0,
        "spec": "500克/份",
        "category": "特产",
        "short_desc": "大理乳扇/乳饼",
        "aliases": ["大理乳扇", "乳扇"],
        "tags": ["大理", "乳制品"],
    },
    "粉蒸牛肉": {
        "unit": "份",
        "unit_price": 0,
        "category": "熟食",
        "short_desc": "粉蒸牛肉",
        "aliases": [],
        "tags": ["熟食"],
    },
    "木耳": {
        "unit": "份",
        "unit_price": 14.0,
        "category": "米线小吃",
        "short_desc": "卷粉木耳馅（接龙「1份木耳」常指卷粉）",
        "aliases": [],
        "tags": ["卷粉"],
    },
    "鸡蛋": {
        "unit": "板",
        "unit_price": 0,
        "category": "生鲜",
        "short_desc": "土鸡蛋",
        "aliases": [],
        "tags": ["鸡蛋"],
    },
    "牛奶": {
        "unit": "份",
        "unit_price": 0,
        "category": "饮品甜点",
        "short_desc": "泡鲁达搭配牛奶等",
        "aliases": [],
        "tags": ["饮品"],
    },
    "鲜肉包": {
        "unit": "盒",
        "unit_price": 0,
        "category": "点心",
        "short_desc": "鲜肉包",
        "aliases": [],
        "tags": ["包子"],
    },
    "蒜蓉酥皮鸡脚": {
        "unit": "盒",
        "unit_price": 0,
        "category": "熟食",
        "short_desc": "蒜蓉酥皮鸡脚",
        "aliases": [],
        "tags": ["熟食"],
    },
}

WEIGHT_UNITS = {"公斤", "斤", "kg", "千克", "公两"}


def canonicalize(name: str) -> str | None:
    n = (name or "").strip()
    if not n or n in JUNK_NAMES:
        return None
    return ALIAS_TO_CANONICAL.get(n, n)


def pick_unit(units: set[str], enrichment: dict | None) -> str:
    if enrichment and enrichment.get("unit"):
        return enrichment["unit"]
    if not units:
        return "份"
    # 优先称重单位
    for u in ("公斤", "斤", "件", "盒", "袋", "个", "只", "板", "份"):
        if u in units:
            return u
    return sorted(units)[0]


def aggregate_orders(db, chat_ids: list[uuid.UUID]) -> dict[str, dict]:
    rows = db.execute(
        select(
            OrderLine.product_name,
            OrderLine.unit,
            OrderLine.quantity,
            OrderLine.raw_text,
        ).where(
            OrderLine.chat_id.in_(chat_ids),
            OrderLine.deleted_at.is_(None),
        )
    ).all()

    stats: dict[str, dict] = defaultdict(
        lambda: {
            "line_count": 0,
            "total_qty": 0,
            "units": set(),
            "raw_samples": [],
        }
    )
    for pname, unit, qty, raw in rows:
        canon = canonicalize(pname)
        if not canon:
            continue
        s = stats[canon]
        s["line_count"] += 1
        s["total_qty"] += int(qty or 0)
        if unit:
            s["units"].add(unit.strip())
        if raw and len(s["raw_samples"]) < 8 and raw not in s["raw_samples"]:
            s["raw_samples"].append(raw.strip())

    # 订单里出现的原名也记为别名候选
    alias_hits: dict[str, set[str]] = defaultdict(set)
    for pname, _, _, _ in rows:
        canon = canonicalize(pname)
        if not canon:
            continue
        orig = (pname or "").strip()
        if orig and orig != canon:
            alias_hits[canon].add(orig)

    result = {}
    for name, s in stats.items():
        if s["line_count"] < 1:
            continue
        enrich = ENRICHMENT.get(name, {})
        result[name] = {
            "canonical_name": name,
            "unit": pick_unit(s["units"], enrich),
            "unit_price": enrich.get("unit_price", 0),
            "spec": enrich.get("spec", ""),
            "category": enrich.get("category", ""),
            "short_desc": enrich.get("short_desc", ""),
            "tags": enrich.get("tags", []),
            "is_weighted": enrich.get(
                "is_weighted",
                bool(s["units"] & WEIGHT_UNITS),
            ),
            "enabled": True,
            "status": "active",
            "aliases": sorted(
                set(enrich.get("aliases", [])) | alias_hits.get(name, set())
            ),
            "stats": {
                "line_count": s["line_count"],
                "total_qty": s["total_qty"],
                "units_seen": sorted(s["units"]),
            },
            "raw_samples": s["raw_samples"][:5],
        }
    return result


def merge_enrichment_only(products: dict[str, dict]) -> None:
    """补充有公告价但近期无订单的品。"""
    for name, enrich in ENRICHMENT.items():
        if name in products:
            continue
        products[name] = {
            "canonical_name": name,
            "unit": enrich.get("unit", "份"),
            "unit_price": enrich.get("unit_price", 0),
            "spec": enrich.get("spec", ""),
            "category": enrich.get("category", ""),
            "short_desc": enrich.get("short_desc", ""),
            "tags": enrich.get("tags", []),
            "is_weighted": enrich.get("is_weighted", False),
            "enabled": True,
            "status": "active",
            "aliases": list(enrich.get("aliases", [])),
            "stats": {"line_count": 0, "total_qty": 0, "units_seen": []},
            "raw_samples": [],
        }


def prune_merged(db, user_id: uuid.UUID) -> int:
    svc = CatalogService(db)
    existing = {c.canonical_name: c for c in svc.list_for_user(user_id)}
    removed = 0
    for name in PRUNE_CANONICAL:
        row = existing.get(name)
        if row:
            svc.delete(row.id)
            removed += 1
    return removed


def apply_seed(db, user_id: uuid.UUID, products: list[dict]) -> tuple[int, int, int]:
    svc = CatalogService(db)
    existing = {c.canonical_name: c for c in svc.list_for_user(user_id)}
    created = updated = aliases_added = 0

    for p in products:
        name = p["canonical_name"]
        body = {
            "unit": p["unit"],
            "unit_price": p["unit_price"],
            "spec": p.get("spec", ""),
            "category": p.get("category", ""),
            "short_desc": p.get("short_desc", ""),
            "tags": p.get("tags", []),
            "is_weighted": p.get("is_weighted", False),
            "enabled": p.get("enabled", True),
            "status": p.get("status", "active"),
        }
        if name in existing:
            row = svc.update(existing[name].id, **body)
            updated += 1
        else:
            row = svc.create(user_id, canonical_name=name, **body)
            existing[name] = row
            created += 1

        existing_aliases = {a.alias for a in svc.list_aliases(row.id)}
        for alias in p.get("aliases", []):
            a = alias.strip()
            if not a or a == name or a in existing_aliases:
                continue
            try:
                svc.add_alias(user_id, row.id, a, source="seed")
                existing_aliases.add(a)
                aliases_added += 1
            except Exception:
                pass

    return created, updated, aliases_added


def apply_all(db, user_id: uuid.UUID, products: list[dict]) -> tuple[int, int, int, int]:
    pruned = prune_merged(db, user_id)
    created, updated, aliases = apply_seed(db, user_id, products)
    return created, updated, aliases, pruned


def main() -> int:
    parser = argparse.ArgumentParser(description="生成小毛群产品库种子")
    parser.add_argument("--user-id", default=USER_XIAOMAO)
    parser.add_argument(
        "--out",
        default=str(ROOT / "apps" / "data" / "catalog" / "xiaomao_seed.json"),
    )
    parser.add_argument("--apply", action="store_true", help="写入 catalog_products")
    parser.add_argument("--min-lines", type=int, default=2, help="最少订单行数才入库")
    args = parser.parse_args()

    user_id = uuid.UUID(args.user_id)
    db = get_session_factory()()
    try:
        chat_rows = db.execute(
            select(ChatSubscription.chat_id).where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.enabled.is_(True),
            )
        ).scalars()
        chat_ids = list(chat_rows)
        if not chat_ids:
            print("无订阅群")
            return 1

        chat_names = db.execute(
            text(
                """
                SELECT cg.name FROM chat_groups cg
                WHERE cg.id = ANY(CAST(:ids AS uuid[]))
                ORDER BY cg.name
                """
            ),
            {"ids": [str(c) for c in chat_ids]},
        ).scalars()

        products_map = aggregate_orders(db, chat_ids)
        merge_enrichment_only(products_map)

        # 按订单量排序，过滤低频
        filtered = [
            p
            for p in products_map.values()
            if p["stats"]["line_count"] >= args.min_lines
            or p["canonical_name"] in ENRICHMENT
        ]
        filtered.sort(
            key=lambda x: (-x["stats"]["line_count"], x["canonical_name"])
        )

        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "user_id": str(user_id),
            "source": "order_lines + group announcements",
            "chats": list(chat_names),
            "product_count": len(filtered),
            "products": [
                {k: v for k, v in p.items() if k != "raw_samples"}
                for p in filtered
            ],
            "samples": {p["canonical_name"]: p.get("raw_samples", []) for p in filtered},
        }

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"已生成 {len(filtered)} 个产品 → {out_path}")

        if args.apply:
            created, updated, aliases, pruned = apply_all(db, user_id, filtered)
            print(f"已写入数据库: 新建 {created}，更新 {updated}，别名 {aliases}，清理 {pruned}")

        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
