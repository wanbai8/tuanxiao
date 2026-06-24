"""解析可信状态与规则优先路径测试。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from analyzer.pipeline import AnalyzerPipeline
from analyzer.trust import PARSE_SOURCE_RULE, REVIEW_AUTO_OK
from shared.models.message import Message


def _msg(content: str) -> Message:
    return Message(
        id=uuid.uuid4(),
        chat_id=uuid.uuid4(),
        external_msg_id="t1",
        sender_nickname="张三",
        content=content,
        msg_type="text",
        parse_status="pending",
        sent_at=datetime.now(timezone.utc),
    )


def test_rule_path_auto_ok():
    db = MagicMock()
    pipe = AnalyzerPipeline(db, use_llm_fallback=False)
    msg = _msg("冬瓜 2斤")
    with patch.object(pipe, "_create_orders", return_value=(1, set())) as co:
        n, _c, _users, status = pipe._process_one(msg)
    assert status == "parsed"
    assert n == 1
    co.assert_called_once()
    kwargs = co.call_args.kwargs
    assert kwargs["parse_source"] == PARSE_SOURCE_RULE
    assert kwargs["review_status"] == REVIEW_AUTO_OK


def test_llm_fallback_when_rules_miss():
    db = MagicMock()
    pipe = AnalyzerPipeline(db, use_llm_fallback=True)
    msg = _msg("要那个新到的土鸡蛋各来两份谢谢团长")
    with patch("analyzer.pipeline.is_llm_enabled", return_value=True):
        with patch.object(pipe, "_try_rules", return_value=None):
            with patch.object(pipe, "_process_with_llm", return_value=(1, 0, set(), "parsed")) as llm:
                pipe._process_one(msg)
    llm.assert_called_once()
