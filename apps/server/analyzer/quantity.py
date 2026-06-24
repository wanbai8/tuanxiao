"""数量与单位写入 order_lines 前的规范化。"""

from __future__ import annotations

import re

_WEIGHT_UNITS = frozenset({"斤", "公斤", "千克", "kg", "克", "两"})


def normalize_unit(unit: str) -> str:
    u = (unit or "份").strip()
    if re.fullmatch(r"(?i)kg", u):
        return "公斤"
    if u == "千克":
        return "公斤"
    return u or "份"


def store_quantity(qty: float, unit: str) -> tuple[int, str, bool]:
    """
    将解析出的数量映射为 DB 整型 quantity + 展示用 unit。
    半斤等小数 → quantity=1, unit=半斤（避免 int(0.5)==0）。
    """
    unit = normalize_unit(unit)
    if qty <= 0:
        return 0, unit, True
    if 0 < qty < 1:
        if abs(qty - 0.5) < 0.01:
            base = unit if unit not in ("份", "") else "斤"
            return 1, f"半{base}", False
        return 1, unit, True
    if float(qty).is_integer():
        return int(qty), unit, False
    return int(round(qty)), unit, True
