"""入库后立即解析。"""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

from shared.services.ingest_parse_service import parse_after_ingest


def test_parse_after_ingest_skips_when_no_pending():
    db = MagicMock()
    db.execute.return_value.scalar_one.return_value = 0
    assert parse_after_ingest(db, [uuid.uuid4()]) is None


def test_parse_after_ingest_calls_pipeline():
    db = MagicMock()
    db.execute.return_value.scalar_one.return_value = 3
    chat_id = uuid.uuid4()
    pipe_result = MagicMock(parsed=2, order_lines=2, failed=0)
    with patch("shared.services.ingest_parse_service.AnalyzerPipeline") as pipe_cls:
        pipe_cls.return_value.process_pending.return_value = pipe_result
        result = parse_after_ingest(db, [chat_id], limit=50)
    assert result is pipe_result
    pipe_cls.return_value.process_pending.assert_called_once_with(
        limit=3,
        chat_ids=[chat_id],
        requeue_missed=False,
    )
