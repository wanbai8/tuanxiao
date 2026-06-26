"""接龙语法常量（与 docs/ORDER_SYNTAX.md 对应）。"""

from __future__ import annotations

import re

# 实测群聊中出现过的量词（含英文 kg，团员常用）
UNITS = "份|斤|个|盒|袋|瓶|根|只|公斤|千克|kg|克|把|两|提|筐|件|板"
QTY = r"(?:\d+(?:\.\d+)?|[一二两俩三四五六七八九十半]+)"

# 5kg / 1KG → 5公斤（规则与 ORDER_HINT 统一走中文单位）
_LATIN_KG = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*kg\b")


def normalize_units(text: str) -> str:
    """将英文 kg 规范为公斤，避免 looks_like_order 真但 parse 空。"""
    t = _LATIN_KG.sub(r"\1公斤", text.strip())
    # ponytail: 群聊 OCR/手写常把 1 打成字母 l（老醬鱼l份）
    t = re.sub(r"(?i)l(?=[份个盒袋瓶斤])", "1", t)
    return t


_QTY_UNIT_SPAN = re.compile(rf"(?:{QTY})(?:{UNITS})")


def count_qty_unit_spans(text: str) -> int:
    """原文中「数量+单位」片段个数，用于检测空格/逗号多品是否漏拆。"""
    return len(_QTY_UNIT_SPAN.findall(normalize_units(text)))

CN_NUM: dict[str, float] = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "俩": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "半": 0.5,
}

SKIP_PREFIXES = ("[图片]", "[视频]", "[语音]", "[文件]", "[链接]", "[位置]", "[动画表情]")
ANNOUNCEMENT = re.compile(
    r"团品|团购价|欢迎群|到货|预定|福利价|福利啦|做福利|💰|⏰|群公告|汇总|报量了|敬请谅解|"
    r"原价|现价|包邮|到店|不多咯|喜欢的家人们|微信我预留|一致好评|解腻又开胃|"
    r"今日店上|可直接到店|爆汁|起定哦|分钟左右到"
)
PRICE_NOISE = re.compile(r"[\d]+元|✅|❌|原价|现价|福利价")

ORDER_HINT = re.compile(
    rf"{QTY}\s*(?:{UNITS})|(?:{UNITS})\s*{QTY}|{QTY}(?:{UNITS})|各{QTY}(?:{UNITS})|[+加]\s*\d+|各\d+"
)

CANCEL_HINT = re.compile(
    r"取消订单|订单取消|请取消|取消了|不要了|不要[了订]?|退订|删[了掉]|作废"
)

MODIFY_HINT = re.compile(r"改成|改为|换成|改[成为]")
