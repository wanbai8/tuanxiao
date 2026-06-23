from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.crypto import decrypt_value, encrypt_value, mask_secret
from shared.models.system_setting import SystemSetting
from shared.schemas.settings import (
    SettingGroupSchema,
    SettingGroupUpdate,
    SettingGroupValues,
    SettingFieldSchema,
    SettingValueItem,
    SettingsListResponse,
    SettingsSchemaResponse,
)
from shared.settings_registry import SETTING_GROUPS, all_field_defs, get_group_def


class SettingsService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_seed(self) -> None:
        """确保元数据定义中的配置项均存在（迁移后或首次启动调用）。"""
        existing = {
            (r.group, r.key): r
            for r in self.db.execute(select(SystemSetting)).scalars().all()
        }
        for group, field in all_field_defs():
            k = (group, field.key)
            if k in existing:
                row = existing[k]
                row.label = field.label
                row.description = field.description
                row.is_secret = field.is_secret
                row.sort_order = _sort_index(group, field.key)
                if row.value is None and field.default:
                    row.value = _store_value(field.default, field.is_secret)
            else:
                self.db.add(
                    SystemSetting(
                        group=group,
                        key=field.key,
                        value=_store_value(field.default, field.is_secret) if field.default else None,
                        is_secret=field.is_secret,
                        label=field.label,
                        description=field.description,
                        sort_order=_sort_index(group, field.key),
                    )
                )
        self.db.commit()

    def get_schema(self) -> SettingsSchemaResponse:
        groups = []
        for g in SETTING_GROUPS:
            groups.append(
                SettingGroupSchema(
                    group=g.group,
                    label=g.label,
                    description=g.description,
                    fields=[
                        SettingFieldSchema(
                            key=f.key,
                            label=f.label,
                            description=f.description,
                            field_type=f.field_type,
                            is_secret=f.is_secret,
                            default=f.default,
                        )
                        for f in g.fields
                    ],
                )
            )
        return SettingsSchemaResponse(groups=groups)

    def list_all(self, *, reveal_secrets: bool = False) -> SettingsListResponse:
        rows = self.db.execute(
            select(SystemSetting).order_by(SystemSetting.group, SystemSetting.sort_order)
        ).scalars().all()
        by_group: dict[str, list[SystemSetting]] = {}
        for r in rows:
            by_group.setdefault(r.group, []).append(r)

        result: list[SettingGroupValues] = []
        for g in SETTING_GROUPS:
            items = []
            for row in by_group.get(g.group, []):
                plain = _read_value(row)
                items.append(
                    SettingValueItem(
                        key=row.key,
                        label=row.label,
                        value=plain if reveal_secrets else "",
                        display_value=_display_value(plain, row.is_secret, reveal_secrets),
                        is_secret=row.is_secret,
                        field_type=_field_type(g.group, row.key),
                        description=row.description,
                        is_set=bool(plain),
                    )
                )
            result.append(
                SettingGroupValues(
                    group=g.group,
                    label=g.label,
                    description=g.description,
                    items=items,
                )
            )
        return SettingsListResponse(groups=result)

    def get_group(self, group: str, *, reveal_secrets: bool = False) -> SettingGroupValues | None:
        gdef = get_group_def(group)
        if not gdef:
            return None
        rows = self.db.execute(
            select(SystemSetting)
            .where(SystemSetting.group == group)
            .order_by(SystemSetting.sort_order)
        ).scalars().all()
        items = []
        for row in rows:
            plain = _read_value(row)
            items.append(
                SettingValueItem(
                    key=row.key,
                    label=row.label,
                    value=plain if reveal_secrets else "",
                    display_value=_display_value(plain, row.is_secret, reveal_secrets),
                    is_secret=row.is_secret,
                    field_type=_field_type(group, row.key),
                    description=row.description,
                    is_set=bool(plain),
                )
            )
        return SettingGroupValues(
            group=gdef.group,
            label=gdef.label,
            description=gdef.description,
            items=items,
        )

    def update_group(self, group: str, payload: SettingGroupUpdate) -> SettingGroupValues | None:
        gdef = get_group_def(group)
        if not gdef:
            return None
        allowed = {f.key: f for f in gdef.fields}
        rows = self.db.execute(
            select(SystemSetting).where(SystemSetting.group == group)
        ).scalars().all()
        row_map = {r.key: r for r in rows}

        for key, raw in payload.values.items():
            if key not in allowed:
                continue
            field_def = allowed[key]
            row = row_map.get(key)
            if row is None:
                continue
            # 密钥留空 = 不修改
            if field_def.is_secret and (raw is None or raw == ""):
                continue
            if raw is None or raw == "":
                row.value = None
            else:
                row.value = _store_value(str(raw), field_def.is_secret)

        self.db.commit()
        return self.get_group(group, reveal_secrets=False)

    def get_plain_values(self, group: str) -> dict[str, str]:
        """内部服务读取解密后的配置。"""
        rows = self.db.execute(
            select(SystemSetting).where(SystemSetting.group == group)
        ).scalars().all()
        return {r.key: _read_value(r) for r in rows}


def _sort_index(group: str, key: str) -> int:
    gdef = get_group_def(group)
    if not gdef:
        return 0
    for i, f in enumerate(gdef.fields):
        if f.key == key:
            return i
    return 0


def _field_type(group: str, key: str) -> str:
    gdef = get_group_def(group)
    if not gdef:
        return "string"
    for f in gdef.fields:
        if f.key == key:
            return f.field_type
    return "string"


def _store_value(plain: str, is_secret: bool) -> str:
    return encrypt_value(plain) if is_secret else plain


def _read_value(row: SystemSetting) -> str:
    if not row.value:
        return ""
    return decrypt_value(row.value) if row.is_secret else row.value


def _display_value(plain: str, is_secret: bool, reveal: bool) -> str:
    if not plain:
        return ""
    if is_secret and not reveal:
        return mask_secret(plain)
    return plain
