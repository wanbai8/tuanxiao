from __future__ import annotations

import csv
import hashlib
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.config import get_settings
from shared.models.broadcast import BroadcastJob
from shared.models.chat import Chat
from shared.integrations.wechat_ops import send_image, send_text
from shared.services.chat_service import ChatService


class BroadcastService:
    def __init__(self, db: Session):
        self.db = db
        self.chats = ChatService(db)

    def create_job(
        self,
        user_id: uuid.UUID,
        *,
        chat_ids: list[uuid.UUID],
        msg_type: str,
        content: str,
        image_url: str | None,
    ) -> BroadcastJob:
        names: list[dict] = []
        for cid in chat_ids:
            chat = self.chats.get_owned_chat(user_id, cid)
            if chat is None:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"未订阅群 {cid}")
            names.append({"chat_id": str(cid), "chat_name": chat.name, "status": "pending"})
        digest = hashlib.sha256(f"{msg_type}:{content}:{image_url}".encode()).hexdigest()[:16]
        job = BroadcastJob(
            id=uuid.uuid4(),
            user_id=user_id,
            msg_type=msg_type,
            content=content,
            image_url=image_url,
            status="running",
            chat_ids=[n["chat_id"] for n in names],
            results=names,
            content_hash=digest,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    def get_job(self, user_id: uuid.UUID, job_id: uuid.UUID) -> BroadcastJob:
        job = self.db.get(BroadcastJob, job_id)
        if job is None or job.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
        return job

    def list_recent(self, user_id: uuid.UUID, limit: int = 20) -> list[BroadcastJob]:
        return list(
            self.db.execute(
                select(BroadcastJob)
                .where(BroadcastJob.user_id == user_id)
                .order_by(BroadcastJob.created_at.desc())
                .limit(limit)
            ).scalars()
        )

    def run_job(self, job_id: uuid.UUID) -> None:
        job = self.db.get(BroadcastJob, job_id)
        if job is None:
            return
        results = list(job.results or [])
        for item in results:
            if item.get("status") == "success":
                continue
            item["status"] = "sending"
            job.results = results
            self.db.commit()
            name = item.get("chat_name") or ""
            if job.msg_type == "image" and job.image_url:
                ok, err = send_image(name, job.image_url)
            else:
                ok, err = send_text(name, job.content or "")
            item["status"] = "success" if ok else "failed"
            if not ok:
                item["error"] = err
        job.results = results
        job.status = "completed"
        job.completed_at = datetime.now(timezone.utc)
        self.db.commit()

    def retry_failed(self, user_id: uuid.UUID, job_id: uuid.UUID) -> BroadcastJob:
        job = self.get_job(user_id, job_id)
        results = list(job.results or [])
        for item in results:
            if item.get("status") == "failed":
                item["status"] = "pending"
                item.pop("error", None)
        job.results = results
        job.status = "running"
        job.completed_at = None
        self.db.commit()
        self.run_job(job.id)
        self.db.refresh(job)
        return job

    @staticmethod
    def job_to_out(job: BroadcastJob) -> dict:
        results = job.results or []
        done = sum(1 for r in results if r.get("status") == "success")
        return {
            "id": str(job.id),
            "type": job.msg_type,
            "content": job.content,
            "status": "completed" if job.status == "completed" else "running",
            "progress": done,
            "total": len(results),
            "items": [
                {
                    "chat_id": r.get("chat_id", ""),
                    "chat_name": r.get("chat_name", ""),
                    "status": r.get("status", "pending"),
                    "error": r.get("error"),
                }
                for r in results
            ],
            "created_at": job.created_at.isoformat(),
        }

    @staticmethod
    def record_from_job(job: BroadcastJob) -> dict:
        results = job.results or []
        failed = sum(1 for r in results if r.get("status") == "failed")
        success = sum(1 for r in results if r.get("status") == "success")
        if failed and success:
            st = "partial"
        elif failed:
            st = "failed"
        else:
            st = "success"
        return {
            "id": str(job.id),
            "sent_at": (job.completed_at or job.created_at).isoformat(),
            "group_count": len(results),
            "status": st,
            "type": job.msg_type,
            "preview": (job.content or "")[:40],
        }


def run_broadcast_job(job_id: uuid.UUID) -> None:
    """后台任务专用：独立 DB 会话，避免占用请求线程。"""
    from shared.db.session import get_session_factory

    db = get_session_factory()()
    try:
        BroadcastService(db).run_job(job_id)
    finally:
        db.close()


class ExportService:
    def __init__(self, db: Session):
        self.db = db
        from shared.services.stats_service import StatsService

        self.stats = StatsService(db)
        self.order_lines = __import__(
            "shared.services.order_line_service", fromlist=["OrderLineService"]
        ).OrderLineService(db)

    @staticmethod
    def export_dir() -> Path:
        root = Path(__file__).resolve().parents[3] / "data" / "exports"
        root.mkdir(parents=True, exist_ok=True)
        return root

    def build(
        self,
        user_id: uuid.UUID,
        *,
        chat_ids: list[uuid.UUID],
        date_from: date,
        date_to: date,
        fmt: str,
        include_summary: bool,
        include_detail: bool,
    ) -> tuple[str, Path]:
        rows, total = self.stats.summary_rows(user_id, chat_ids, date_from, date_to)
        lines, _ = self.stats.order_lines(user_id, chat_ids, date_from, date_to)
        names = self.order_lines.chat_name_map(lines, user_id=user_id)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        ext = "xlsx" if fmt == "xlsx" else "csv"
        filename = f"tuanxiao_{user_id.hex[:8]}_{stamp}.{ext}"
        path = self.export_dir() / filename

        if fmt == "csv":
            self._write_csv(path, rows, lines, names, include_summary, include_detail)
        else:
            self._write_xlsx(path, rows, lines, names, include_summary, include_detail)

        base = get_settings()
        api_base = (base.cors_origin_list[0] if base.cors_origin_list else "http://127.0.0.1:8088").rstrip("/")
        download_url = f"{api_base}/api/v1/exports/{filename}"
        return download_url, path

    def _write_csv(self, path: Path, rows, lines, names, include_summary, include_detail) -> None:
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if include_summary:
                w.writerow(["汇总"])
                w.writerow(["群名", "商品", "规格", "单价", "数量", "单位", "人数", "金额"])
                for r in rows:
                    w.writerow(
                        [
                            r["chat_name"],
                            r["product"],
                            r["spec"],
                            r["unit_price"],
                            r["quantity"],
                            r.get("unit", "份"),
                            r["buyer_count"],
                            r["amount"],
                        ]
                    )
                w.writerow([])
            if include_detail:
                w.writerow(["明细"])
                w.writerow(["群名", "团员", "商品", "数量", "单位", "时间", "原文"])
                for line in lines:
                    w.writerow(
                        [
                            names.get(line.chat_id, ""),
                            line.buyer_nickname,
                            line.product_name,
                            line.quantity,
                            line.unit,
                            line.message_at.isoformat(),
                            line.raw_text,
                        ]
                    )

    def _write_xlsx(self, path: Path, rows, lines, names, include_summary, include_detail) -> None:
        try:
            from openpyxl import Workbook
        except ImportError as exc:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="未安装 openpyxl，请使用 CSV 或安装依赖",
            ) from exc
        wb = Workbook()
        if include_summary:
            ws = wb.active
            ws.title = "汇总"
            ws.append(["群名", "商品", "规格", "单价", "数量", "单位", "人数", "金额"])
            for r in rows:
                ws.append(
                    [
                        r["chat_name"],
                        r["product"],
                        r["spec"],
                        r["unit_price"],
                        r["quantity"],
                        r.get("unit", "份"),
                        r["buyer_count"],
                        r["amount"],
                    ]
                )
        if include_detail:
            ws2 = wb.create_sheet("明细") if include_summary else wb.active
            if not include_summary:
                ws2.title = "明细"
            ws2.append(["群名", "团员", "商品", "数量", "单位", "时间", "原文"])
            for line in lines:
                ws2.append(
                    [
                        names.get(line.chat_id, ""),
                        line.buyer_nickname,
                        line.product_name,
                        line.quantity,
                        line.unit,
                        line.message_at.isoformat(),
                        line.raw_text,
                    ]
                )
        wb.save(path)
