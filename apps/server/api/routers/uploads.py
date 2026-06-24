from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from api.deps import get_current_leader
from shared.models.user import User

router = APIRouter(tags=["uploads"])

MAX_BYTES = 10 * 1024 * 1024
ALLOWED = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


def upload_dir() -> Path:
    root = Path(__file__).resolve().parents[2] / "data" / "uploads"
    root.mkdir(parents=True, exist_ok=True)
    return root


@router.post("/uploads/image")
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_leader),
) -> dict:
    suffix = Path(file.filename or "image.jpg").suffix.lower() or ".jpg"
    if suffix not in ALLOWED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 jpg/png/gif/webp")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="图片不能超过 10MB")
    name = f"{user.id.hex[:8]}_{uuid.uuid4().hex}{suffix}"
    path = upload_dir() / name
    path.write_bytes(data)
    return {"image_url": str(path.resolve()), "filename": name}
