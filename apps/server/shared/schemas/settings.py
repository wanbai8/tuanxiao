from pydantic import BaseModel, Field


class SettingFieldSchema(BaseModel):
    key: str
    label: str
    description: str = ""
    field_type: str = "string"
    is_secret: bool = False
    default: str = ""


class SettingGroupSchema(BaseModel):
    group: str
    label: str
    description: str = ""
    fields: list[SettingFieldSchema]


class SettingValueItem(BaseModel):
    key: str
    label: str
    value: str = ""
    display_value: str = ""  # 密钥脱敏后的展示值
    is_secret: bool = False
    field_type: str = "string"
    description: str = ""
    is_set: bool = False


class SettingGroupValues(BaseModel):
    group: str
    label: str
    description: str = ""
    items: list[SettingValueItem]


class SettingGroupUpdate(BaseModel):
    values: dict[str, str | None] = Field(
        default_factory=dict,
        description="key -> value；传 null 或空字符串表示清空；密钥留空表示不修改",
    )


class SettingsSchemaResponse(BaseModel):
    groups: list[SettingGroupSchema]


class SettingsListResponse(BaseModel):
    groups: list[SettingGroupValues]
