from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """轻量探活，不访问数据库，避免被慢请求拖死。"""
    return {"status": "ok", "service": "tuanxiao-api"}
