from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from api.deps import get_avatar_viewer
from shared.integrations.wechat_avatar import is_valid_wxid, normalize_wxid
from shared.models.user import User
from shared.services.member_avatar_service import MemberAvatarService

router = APIRouter(tags=["member-avatars"])


@router.get("/member-avatars/{wxid_path:path}")
def get_member_avatar(
    wxid_path: str,
    user: User = Depends(get_avatar_viewer),
) -> FileResponse:
    del user
    wxid = normalize_wxid(wxid_path.removesuffix(".jpg").removesuffix(".jpeg"))
    if not is_valid_wxid(wxid):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效 wxid")
    svc = MemberAvatarService()
    if not svc.ensure_cached(wxid):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="头像未缓存")
    path = svc.cache_path(wxid)
    return FileResponse(path, media_type="image/jpeg", filename=svc.cache_filename(wxid))
