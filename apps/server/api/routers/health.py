from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.deps import get_database

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_database)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "tuanxiao-api"}
