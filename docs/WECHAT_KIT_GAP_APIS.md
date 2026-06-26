# WechatKit 缺口 API 说明（团效对接）

本文档描述团效助手（tuanxiao）曾依赖本机 `wechat-cli` 的三类能力及对应 HTTP API。**上述接口已在 wechat-kit 实现**；团效在配置 `WECHAT_KIT_*` 后优先走 HTTP，失败时回退 CLI。

| 能力 | 团效现状 | 文件 |
|------|----------|------|
| 团员头像 | SQL 读 `head_image.db` / `contact.db` | `apps/server/shared/integrations/wechat_avatar.py` |
| 群图原图 | `media --local-id` + V2 dat 解密 | `apps/server/shared/integrations/wechat_media.py` |
| 语音转文字 | timeline 消息体 `voice.transcript` | `apps/server/shared/integrations/wechat_history.py` |

鉴权、错误码、端口与 [wechat-kit external-api.md](https://github.com/sx/wechat-kit/blob/main/docs/external-api.md) 保持一致：**HMAC-SHA256**，默认 `:8765`。

---

## 1. 团员头像 `GET /api/v1/wechat/contacts/avatars`

### 背景

团效在统计明细、团员列表展示小头像（约 132×132 JPEG）。当前逻辑：

1. 查 `head_image.db` → `head_image.image_buffer`（本地 BLOB）
2. 无 BLOB 时查 `contact.db` → `small_head_url`，再 HTTP 下载

云端团效服务无法访问 Mac 上的 SQLite，必须在 **WechatKit 本机**完成读取。

### 请求

```http
GET /api/v1/wechat/contacts/avatars?wxids=wxid_a,wxid_b,wxid_c
```

| 参数 | 说明 |
|------|------|
| `wxids` | 必填，逗号分隔，单次最多 **50** 个 |
| `format` | 可选，`jpeg`（默认）或 `url`（仅 CDN 小图，无本地 BLOB 时） |

**sign_body**（固定）：

```
wechat/contacts/avatars
```

### 响应

```json
{
  "ok": true,
  "count": 2,
  "avatars": [
    {
      "wxid": "wxid_abc123",
      "found": true,
      "source": "head_image_db",
      "content_type": "image/jpeg",
      "data_base64": "/9j/4AAQSkZJRg...",
      "bytes": 4521,
      "updated_at": "2026-06-25T10:00:00+08:00"
    },
    {
      "wxid": "wxid_missing",
      "found": false,
      "source": null,
      "content_type": null,
      "data_base64": null,
      "bytes": 0,
      "updated_at": null
    }
  ]
}
```

| 字段 | 说明 |
|------|------|
| `source` | `head_image_db` / `contact_cdn` / `null` |
| `data_base64` | JPEG 二进制 Base64；`found=false` 时为 `null` |
| `url` | 当 `format=url` 且仅有 CDN 时返回，团效可自行下载 |

### 实现要点（wechat-kit）

```python
# wechat_kit/console/bill_backend.py（示意）
def batch_contact_avatars(wxids: list[str], *, fmt: str = "jpeg") -> dict:
    from wechat_kit.read import ReadCliError, run_cli_data

    out = []
    for wxid in wxids[:50]:
        blob = _fetch_head_image_blob(wxid)  # 复用团效 wechat_avatar 同款 SQL
        if blob:
            out.append({"wxid": wxid, "found": True, "source": "head_image_db", ...})
            continue
        url = _fetch_contact_small_head_url(wxid)
        if url and fmt == "url":
            out.append({"wxid": wxid, "found": True, "source": "contact_cdn", "url": url, ...})
        elif url:
            blob = _download_jpeg(url)
            out.append({...})
        else:
            out.append({"wxid": wxid, "found": False, ...})
    return {"avatars": out, "count": len(out)}
```

### 团效调用示例

```python
from shared.integrations.wechat_kit_client import WechatKitClient, get_wechat_kit_client

client = get_wechat_kit_client()
payload = client.contact_avatars(["wxid_a", "wxid_b"])
for item in payload["avatars"]:
    if item["found"] and item.get("data_base64"):
        jpeg = base64.b64decode(item["data_base64"])
```

---

## 2. 群图媒体 `GET /api/v1/wechat/media`

### 背景

团效产品库同步需群消息里的**原图**（非 20KB 缩略图）。当前流程：

1. `wechat-cli media {群名} --local-id {id}` 定位 `.dat` / 已解码路径
2. 用 `~/.config/wxcli/config.json` 的 `image_key` 解密 V2 `.dat`
3. WXGF 容器经 `ffmpeg` 转 JPEG
4. 缓存到 `~/.wechat-cli/media-cache/{wxid}/{md5}-full.jpg`

解密密钥与文件均在 Mac 本机，**不能**把 `.dat` 路径裸传给云端。

### 请求

```http
GET /api/v1/wechat/media?chat=客户群A&local_id=216&min_bytes=40000
```

| 参数 | 说明 |
|------|------|
| `chat` | 必填，群显示名 |
| `local_id` | 必填，消息 `local_id` |
| `min_bytes` | 可选，默认 `40000`，低于视为缩略图拒绝 |
| `delivery` | `path`（默认，仅本机路径，调试用）或 `base64`（推荐对外） |

**sign_body**：

```
wechat/media\n{chat}\n{local_id}
```

示例：`wechat/media\n客户群A\n216`

### 响应

```json
{
  "ok": true,
  "chat": "客户群A",
  "local_id": 216,
  "found": true,
  "acceptable": true,
  "md5": "a1b2c3d4e5f6...",
  "content_type": "image/jpeg",
  "bytes": 128400,
  "source": "decoded_dat",
  "data_base64": "/9j/4AAQ...",
  "is_thumb": false
}
```

| `source` | 含义 |
|----------|------|
| `bubble_cache` | 微信气泡目录 `{md5}_b.dat` |
| `decoded_dat` | V2 dat 解密 |
| `direct_path` | timeline 已给出的可读 jpg/png |
| `null` | 未找到 |

`found=true` 但 `acceptable=false`：仅有缩略图，团效应跳过上传。

### 实现要点

```python
def resolve_media(chat: str, local_id: int, *, min_bytes: int = 40_000, delivery: str = "base64"):
    # 1. run_cli_json(["media", chat, "--local-id", str(local_id), "--include-debug=true"])
    # 2. 复用团效 wechat_media.resolve_image_path / decode_full_image 逻辑迁入 wechat-kit
    path = resolve_image_path(chat, local_id)
    if not path or not is_acceptable_image(path):
        return {"ok": True, "found": bool(path), "acceptable": False, ...}
    if delivery == "base64":
        data = Path(path).read_bytes()
        return {"ok": True, "found": True, "acceptable": True, "data_base64": b64encode(data), ...}
    return {"ok": True, "path": path, ...}  # delivery=path 仅本机调试
```

**依赖**：Mac 需配置 `wxcli` 图片密钥；无密钥时 HTTP 502，`error: "image_key not configured"`。

### 团效调用示例

```python
payload = client.media("客户群A", local_id=216)
if payload.get("acceptable") and payload.get("data_base64"):
    tmp = Path("/tmp") / f"{payload['md5']}.jpg"
    tmp.write_bytes(base64.b64decode(payload["data_base64"]))
    upload_to_qiniu(tmp)
```

---

## 3. 语音转文字（timeline / tail 消息体扩展）

### 背景

团效解析订单时，若语音已转写为文本，应使用转写内容而非 `[语音]` 占位。当前从 timeline 原始消息读取：

```python
# wechat_history.py
voice = raw.get("voice")
if isinstance(voice, dict):
    transcript = voice.get("transcript")
```

external-api **3.4** 未文档化 `voice` 字段；需保证 **timeline / tail / Webhook** 三种出口字段一致。

### 建议消息 schema（写入 external-api 3.4）

```json
{
  "local_id": 215,
  "kind": "voice",
  "text": "[语音]",
  "voice": {
    "duration_sec": 3.2,
    "transcript": "牛奶两瓶馒头一袋",
    "transcript_status": "ok",
    "transcript_source": "wechat_local"
  },
  "sender": "阿香",
  "sender_wxid": "wxid_xxx",
  "id": { "local_id": 215, "talker": "44230208853@chatroom" }
}
```

| `voice.transcript_status` | 说明 |
|---------------------------|------|
| `ok` | 有可用转写 |
| `pending` | 微信尚未生成本地转写 |
| `unavailable` | 无转写能力或消息过旧 |

**无需单独 HTTP 接口**：只要读库解析层（`wechat_kit.read.timeline_messages` / `tail_events`）透传 wechat-cli 的 `voice` 对象即可。

### 可选：按需转写 `POST /api/v1/wechat/voice/transcript`

若本地库无转写、需触发微信 UI 或 ASR 补全时使用（**低优先级**）。

```http
POST /api/v1/wechat/voice/transcript
Content-Type: application/json
```

```json
{ "chat": "客户群A", "local_id": 215, "wait_sec": 5 }
```

**sign_body**：`wechat/voice/transcript\n{chat}\n{local_id}`

```json
{
  "ok": true,
  "transcript": "牛奶两瓶",
  "transcript_status": "ok"
}
```

团效仅在 `kind=voice` 且 `transcript_status!=ok` 时调用，避免热路径压力。

---

## 4. sign_body 汇总（新增接口）

| 方法 | 路径 | sign_body |
|------|------|-----------|
| GET | `/api/v1/wechat/contacts/avatars` | `wechat/contacts/avatars` |
| GET | `/api/v1/wechat/media?chat=X&local_id=N` | `wechat/media\n{X}\n{N}` |
| POST | `/api/v1/wechat/voice/transcript` | `wechat/voice/transcript\n{chat}\n{local_id}` |

---

## 5. 错误码（与现有文档对齐）

| HTTP | 场景 |
|------|------|
| 400 | wxids 为空、local_id 无效 |
| 401 | 验签失败 |
| 404 | 群名不存在 |
| 502 | wechat-cli 不可用 / 解密失败 / 无 image_key |
| 503 | 服务未就绪 |

---

## 6. 团效对接状态

| 接口 | 状态 |
|------|------|
| sessions / timeline / tail / message/send / subscriptions | ✅ 已实现 |
| Webhook 入站（团效 `POST /api/v1/hooks/wechat-kit`） | ✅ 团效侧 |
| `GET /api/v1/wechat/contacts/avatars` | ✅ 已实现 |
| `GET /api/v1/wechat/media` | ✅ 已实现 |
| `voice` 字段（timeline/tail/Webhook） | ✅ 透传 wechat-cli |
| `POST /api/v1/wechat/voice/transcript` | ✅ 已实现（按需补全） |

配置见团效 `config/.env.example` 中 `WECHAT_KIT_*`。完整 API 文档：[wechat-kit/docs/external-api.md](https://github.com/sx/wechat-kit/blob/main/docs/external-api.md)（或同仓库 `docs/external-api.md`）。

**WechatKit 运行环境**：`media` 解密依赖 `cryptography`；若 HTTP 返回 503，在 WechatKit 所用 Python 执行 `pip install cryptography` 后**重启 WechatKit**。团效在 502/503 时会自动回退本机 CLI。

冒烟脚本：`scripts/wechat-kit-gap-smoke.sh`
