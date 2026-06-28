"""配置项元数据定义（group / key / label / 是否密钥）。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SettingFieldDef:
    key: str
    label: str
    description: str = ""
    is_secret: bool = False
    default: str = ""
    field_type: str = "string"  # string | boolean | textarea | url


@dataclass(frozen=True)
class SettingGroupDef:
    group: str
    label: str
    description: str
    fields: tuple[SettingFieldDef, ...]


SETTING_GROUPS: tuple[SettingGroupDef, ...] = (
    SettingGroupDef(
        group="wechat_mini",
        label="微信小程序",
        description="小程序登录、用户信息等能力所需的 AppID 与密钥",
        fields=(
            SettingFieldDef(
                key="app_id",
                label="AppID",
                description="微信公众平台 → 开发 → 开发管理 → 开发设置",
            ),
            SettingFieldDef(
                key="app_secret",
                label="AppSecret",
                description="小程序密钥，请勿泄露",
                is_secret=True,
            ),
        ),
    ),
    SettingGroupDef(
        group="wechat_pay",
        label="微信支付",
        description="微信支付 APIv3 商户配置（可选，未启用时不调用支付接口）",
        fields=(
            SettingFieldDef(
                key="enabled",
                label="启用微信支付",
                description="true / false",
                default="false",
                field_type="boolean",
            ),
            SettingFieldDef(key="mch_id", label="商户号", description="微信支付商户号"),
            SettingFieldDef(
                key="api_v3_key",
                label="APIv3 密钥",
                description="商户平台 → API 安全",
                is_secret=True,
            ),
            SettingFieldDef(
                key="cert_serial_no",
                label="证书序列号",
                description="商户 API 证书序列号",
            ),
            SettingFieldDef(
                key="private_key",
                label="商户私钥",
                description="apiclient_key.pem 文件内容（PEM）",
                is_secret=True,
                field_type="textarea",
            ),
            SettingFieldDef(
                key="notify_url",
                label="支付回调地址",
                description="HTTPS 公网可访问，如 https://域名/api/v1/pay/notify",
                field_type="url",
            ),
        ),
    ),
    SettingGroupDef(
        group="app",
        label="应用",
        description="JWT、管理员、对外访问地址",
        fields=(
            SettingFieldDef(
                key="tunnel_public_url",
                label="公网访问地址",
                description="内网穿透后的 HTTPS 根地址，供小程序 request 域名配置参考",
                field_type="url",
            ),
            SettingFieldDef(
                key="super_admin_openids",
                label="超级管理员 OpenID",
                description="逗号分隔，拥有用户审核与全部管理权限",
            ),
            SettingFieldDef(
                key="jwt_expire_hours",
                label="JWT 有效期（小时）",
                default="168",
            ),
            SettingFieldDef(
                key="trial_days",
                label="新用户试用天数",
                description="团长首次注册后的免费试用时长",
                default="7",
            ),
        ),
    ),
    SettingGroupDef(
        group="ollama",
        label="本地大模型（Ollama）",
        description="可选；若已使用 Cursor Agent 解析可留空",
        fields=(
            SettingFieldDef(
                key="base_url",
                label="Ollama 地址",
                default="http://host.docker.internal:11434",
                field_type="url",
            ),
            SettingFieldDef(
                key="model",
                label="默认模型",
                default="qwen2.5:7b-instruct",
            ),
        ),
    ),
    SettingGroupDef(
        group="cursor_agent",
        label="Cursor Agent 解析",
        description="Local + Agent.prompt；API Key 放 config/.env 的 CURSOR_API_KEY",
        fields=(
            SettingFieldDef(
                key="enabled",
                label="启用 Cursor 解析",
                default="true",
                field_type="boolean",
            ),
            SettingFieldDef(
                key="model",
                label="模型 ID",
                description="如 composer-2.5；可用 Cursor.models.list() 查看",
                default="composer-2.5",
            ),
            SettingFieldDef(
                key="workspace_path",
                label="工作目录",
                description="留空则使用项目根目录（tuanxiao/）",
                default="",
            ),
        ),
    ),
    SettingGroupDef(
        group="wechat_kit",
        label="WechatKit（Mac 微信桥）",
        description="在 Mac 运行 WechatKit App 后，于此填写桥接地址与密钥；须同时配置「应用」组的公网访问地址",
        fields=(
            SettingFieldDef(
                key="enabled",
                label="启用 WechatKit 远程桥",
                description="开启后读库/群发/Webhook 均走 Mac 上的 WechatKit（:8765）",
                default="false",
                field_type="boolean",
            ),
            SettingFieldDef(
                key="base_url",
                label="WechatKit 地址",
                description="本地开发默认 192.168.31.6:8765",
                default="http://192.168.31.6:8765",
                field_type="url",
            ),
            SettingFieldDef(
                key="api_secret",
                label="API 密钥",
                description="控制台密钥管理生成的 secret",
                is_secret=True,
            ),
            SettingFieldDef(
                key="api_key_id",
                label="API Key ID",
                description="可选，对应 key_xxxxxxxx",
            ),
            SettingFieldDef(
                key="webhook_secret",
                label="Webhook 验签密钥",
                description="默认同 API 密钥；回调 POST /api/v1/hooks/wechat-kit",
                is_secret=True,
            ),
            SettingFieldDef(
                key="force_send",
                label="群发跳过白名单",
                default="false",
                field_type="boolean",
            ),
            SettingFieldDef(
                key="subscription_id",
                label="Webhook 订阅 ID",
                description="系统自动写入，一般无需手改",
            ),
        ),
    ),
    SettingGroupDef(
        group="qiniu",
        label="七牛云存储",
        description="产品图、头像等直传七牛；与 baozi-supply-system 可共用 bucket",
        fields=(
            SettingFieldDef(
                key="enabled",
                label="启用七牛",
                default="false",
                field_type="boolean",
            ),
            SettingFieldDef(
                key="access_key",
                label="AccessKey",
                is_secret=True,
            ),
            SettingFieldDef(
                key="secret_key",
                label="SecretKey",
                is_secret=True,
            ),
            SettingFieldDef(key="bucket", label="存储空间名"),
            SettingFieldDef(
                key="region",
                label="机房",
                description="z0 华东 / z1 华北 / z2 华南",
                default="z2",
            ),
            SettingFieldDef(
                key="upload_url",
                label="上传域名",
                description="可空，按 region 自动推导",
                field_type="url",
            ),
            SettingFieldDef(
                key="public_url_base",
                label="CDN 访问根",
                description="无结尾 /，如 https://f.sx.o8o.work",
                default="https://f.sx.o8o.work",
                field_type="url",
            ),
            SettingFieldDef(
                key="key_prefix",
                label="对象键前缀",
                default="tuanxiao",
            ),
            SettingFieldDef(
                key="token_expire_seconds",
                label="上传凭证有效期（秒）",
                default="600",
            ),
        ),
    ),
)


def all_field_defs() -> list[tuple[str, SettingFieldDef]]:
    rows: list[tuple[str, SettingFieldDef]] = []
    for g in SETTING_GROUPS:
        for f in g.fields:
            rows.append((g.group, f))
    return rows


def get_group_def(group: str) -> SettingGroupDef | None:
    for g in SETTING_GROUPS:
        if g.group == group:
            return g
    return None
