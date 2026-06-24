from pydantic import BaseModel, Field


class QiniuTokenRequest(BaseModel):
    file_ext: str = Field(default="", alias="fileExt")
    scope: str = Field(default="product", description="product | catalog | avatar")

    model_config = {"populate_by_name": True}


class QiniuUploadTokenOut(BaseModel):
    token: str
    key: str
    upload_url: str
    public_url: str
