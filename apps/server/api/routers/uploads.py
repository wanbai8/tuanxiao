from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_database
from shared.integrations.qiniu_storage import (
    QiniuNotConfiguredError,
    issue_upload_token,
    load_qiniu_config,
    upload_local_file,
)
from shared.models.user import User
from shared.schemas.uploads import QiniuTokenRequest, QiniuUploadTokenOut

router = APIRouter(tags=["uploads"])

MAX_BYTES = 10 * 1024 * 1024
ALLOWED = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


def upload_dir() -> Path:
    root = Path(__file__).resolve().parents[2] / "data" / "uploads"
    root.mkdir(parents=True, exist_ok=True)
    return root


@router.post("/uploads/qiniu-token", response_model=QiniuUploadTokenOut)
def qiniu_upload_token(
    body: QiniuTokenRequest | None = None,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> QiniuUploadTokenOut:
    cfg = load_qiniu_config(db)
    req = body or QiniuTokenRequest()
    scope = (req.scope or "product").strip().lower()
    try:
        dto = issue_upload_token(
            cfg,
            scope=scope,
            file_ext=req.file_ext,
            user_id=str(user.id) if scope == "avatar" else None,
        )
    except QiniuNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return QiniuUploadTokenOut(
        token=dto.token,
        key=dto.key,
        upload_url=dto.upload_url,
        public_url=dto.public_url,
    )


@router.post("/uploads/image")
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> dict:
    suffix = Path(file.filename or "image.jpg").suffix.lower() or ".jpg"
    if suffix not in ALLOWED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 jpg/png/gif/webp")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="图片不能超过 10MB")

    cfg = load_qiniu_config(db)
    if cfg.is_ready:
        name = f"{user.id.hex[:8]}_{uuid.uuid4().hex}{suffix}"
        path = upload_dir() / name
        path.write_bytes(data)
        try:
            url = upload_local_file(cfg, path)
        finally:
            path.unlink(missing_ok=True)
        return {"image_url": url, "filename": name, "storage": "qiniu"}

    name = f"{user.id.hex[:8]}_{uuid.uuid4().hex}{suffix}"
    path = upload_dir() / name
    path.write_bytes(data)
    return {"image_url": str(path.resolve()), "filename": name, "storage": "local"}
