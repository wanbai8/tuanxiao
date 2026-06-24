"""数量与单位写入 order_lines 前的规范化。"""

from __future__ import annotations

import re

_WEIGHT_UNITS = frozenset({"斤", "公斤", "千克", "kg", "克", "两"})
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
