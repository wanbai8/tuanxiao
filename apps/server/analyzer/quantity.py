"""数量与单位写入 order_lines 前的规范化。"""

from __future__ import annotations

import re

_WEIGHT_UNITS = frozenset({"斤", "公斤", "千克", "kg", "克", "两"})
# 接龙计数单位互通（1:1，入库/统计按产品库单位归一）
COUNT_UNITS = frozenset({"份", "个", "盒", "袋", "瓶", "只", "把", "提", "件", "板"})
_HALF_UNIT_RE = re.compile(r"^半(.+)$")


def normalize_unit(unit: str) -> str:
    u = (unit or "份").strip()
    if re.fullmatch(r"(?i)kg", u):
        return "公斤"
    if u == "千克":
        return "公斤"
    return u or "份"


def normalize_qty_unit(qty: float, unit: str) -> tuple[float, str]:
    """半公斤、半斤等写在 unit 里时拆成标准重量；斤统一换算为公斤。"""
    u = (unit or "份").strip()
    m = _HALF_UNIT_RE.match(u)
    if m:
        qty, unit = 0.5, normalize_unit(m.group(1))
    elif u == "半":
        qty, unit = 0.5, "斤"
    else:
        qty, unit = float(qty), normalize_unit(u)
    if unit == "斤":
        return round(qty * 0.5, 3), "公斤"
    return qty, unit


def is_one_fen_order(qty: float, unit: str) -> bool:
    """一份 — 口语计数，入库按产品库登记单位。"""
    q, u = normalize_qty_unit(qty, unit)
    return u == "份" and abs(q - 1.0) < 0.01


def count_units_compatible(order_unit: str, catalog_unit: str) -> bool:
    ou = normalize_unit(order_unit)
    cu = normalize_unit(catalog_unit)
    return ou in COUNT_UNITS and cu in COUNT_UNITS


def is_fen_generic_unit(unit: str) -> bool:
    return normalize_unit(unit) == "份"


def coerce_to_catalog_unit(qty: float, order_unit: str, catalog_unit: str) -> tuple[float, str]:
    """离散计数单位 1:1 换算为产品库登记单位；「份」口语跟产品库单位。"""
    qty, ou = normalize_qty_unit(qty, order_unit)
    cu = normalize_unit(catalog_unit or ou)
    if ou == cu:
        return qty, ou
    if is_fen_generic_unit(ou) and cu in COUNT_UNITS:
        return qty, cu
    if count_units_compatible(ou, cu):
        return qty, cu
    return qty, ou


def bucket_count_unit(unit: str) -> str:
    """统计分桶：无产品库时个/份/盒合并为份。"""
    u = normalize_unit(unit)
    return "份" if u in COUNT_UNITS else u


def store_quantity(qty: float, unit: str) -> tuple[float, str, bool]:
    """
    解析数量 → DB quantity + 展示 unit。
    重量单位支持 0.5 公斤等小数量；非重量半份仍用 1+半斤 展示。
    """
    qty, unit = normalize_qty_unit(qty, unit)
    if qty <= 0:
        return 0.0, unit, True

    if float(qty).is_integer():
        return float(int(qty)), unit, False

    if unit in _WEIGHT_UNITS:
        return round(qty, 3), unit, False

    if 0 < qty < 1 and abs(qty - 0.5) < 0.01:
        base = unit if unit not in ("份", "") else "斤"
        half_qty, half_unit = normalize_qty_unit(1, f"半{base}")
        return half_qty, half_unit, False

    return round(qty, 3), unit, True


# ponytail: 斤 → 公斤（1斤=0.5公斤）
assert normalize_qty_unit(1, "斤") == (0.5, "公斤")
assert normalize_qty_unit(2, "斤") == (1.0, "公斤")
assert normalize_qty_unit(1, "半公斤") == (0.5, "公斤")
assert normalize_qty_unit(1, "半斤") == (0.25, "公斤")
assert store_quantity(1, "斤") == (0.5, "公斤", False)
assert store_quantity(0.5, "公斤")[0] == 0.5
assert coerce_to_catalog_unit(2, "个", "份") == (2, "份")
assert coerce_to_catalog_unit(1, "盒", "个") == (1, "个")
assert coerce_to_catalog_unit(1, "份", "袋") == (1, "袋")
assert coerce_to_catalog_unit(2, "份", "瓶") == (2, "瓶")
assert coerce_to_catalog_unit(4, "瓶", "份") == (4, "份")
assert is_one_fen_order(1, "份")
assert not is_one_fen_order(2, "份")
assert bucket_count_unit("盒") == "份"
