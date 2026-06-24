# 微信容器化部署方案

> 目标：在 **Linux 服务器 / NAS** 上用 Docker 跑微信 + 团效助手后端，实现 7×24 采集，无需 Mac 本机常开。

## 架构

```
┌─ Docker Compose ─────────────────────────────────────────────┐
│                                                              │
│  ┌─────────────┐    pid 共享     ┌──────────────────────┐  │
│  │ wechat      │◄───────────────│ wechat-keyagent       │  │
│  │ Linux 客户端 │   读进程内存    │ wechat-decrypt 提钥   │  │
│  │ Web/VNC登录 │                 │ → 解密 db → 共享卷    │  │
│  └──────┬──────┘                 └──────────┬───────────┘  │
│         │ xwechat_files 卷                   │ decrypted 卷 │
│         │                                    ▼              │
│  ┌──────┴──────┐  ┌─────────┐  ┌─────────┐  (Phase 2)      │
│  │ postgres    │  │ redis   │  │ api     │  collector-linux │
│  └─────────────┘  └─────────┘  └─────────┘                  │
└──────────────────────────────────────────────────────────────┘
         ▲
         │ 浏览器 :5800 扫码登录
```

## 与 Mac 方案的区别

| 项目 | Mac 宿主机（现状） | Docker 微信（本方案） |
|------|-------------------|----------------------|
| 微信客户端 | macOS WeChat.app | **Linux 微信**（容器内） |
| 采集工具 | `wechat-cli` | **wechat-decrypt** 提钥 + 解密库（Phase 2 接 collector） |
| 登录方式 | 本机扫码 | 浏览器打开 `:5800` 扫码 |
| 多账号 | Mac 多开分身 | 多个 wechat 容器 / [WechatOnCloud](https://github.com/Gloridust/WechatOnCloud) 面板 |
| 部署机 | 你的 Mac | Linux NAS / 云主机（**推荐 amd64**） |

**重要**：`r266-tech/wechat-cli` 仅支持 **macOS / Windows**，不能直接读 Linux 容器里的微信库。容器方案用 **Linux 微信 + 内存提钥解密** 替代。

## 快速启动

### 1. 环境要求

- Linux 主机（或 Mac 上 Docker Desktop，但性能一般，仅适合试玩）
- Docker Compose v2
- 建议 **4GB+ 内存**（微信 GUI 容器约 1–2GB）

### 2. 配置

```bash
cp config/.env.example config/.env
# 可选：
# WECHAT_WEB_PORT=5800
# WECHAT_KEYAGENT_INTERVAL_SEC=300
```

### 3. 启动

```bash
npm run docker:full:up
# 或
bash scripts/wechat-docker-up.sh
```

### 4. 登录微信

1. 浏览器打开 `http://<服务器IP>:5800`
2. 扫码登录
3. 随便打开一个群聊（触发数据库写入）
4. 查看密钥侧车：`docker logs -f tuanxiao-wechat-keyagent`
   - 出现 `ok keys+decrypt` 表示解密卷已有数据

### 5. 数据卷位置

| 卷名 | 内容 |
|------|------|
| `wechat_xwechat` | Linux 微信原始数据 `xwechat_files` |
| `wechat_decrypted` | 解密后的 SQLite（供后续 collector 读取） |
| `wechat_keys` | 提取的密钥 JSON |

查看解密结果：

```bash
docker run --rm -v tuanxiao_wechat_decrypted:/data alpine ls -la /data
```

## 多账号 / 多开

### 方案 A：重复 compose 服务（简单）

复制 `docker-compose.wechat.yml` 里的 `wechat` / `wechat-keyagent`，改端口与卷名：

```yaml
wechat-2:
  ...
  ports:
    - "5801:5800"
  volumes:
    - wechat2_xwechat:/root/Documents/xwechat_files
```

### 方案 B：WechatOnCloud 面板（推荐多账号）

[Gloridust/WechatOnCloud](https://github.com/Gloridust/WechatOnCloud) 提供 Web 面板，一键创建多个微信实例：

- 面板端口默认 `36080`
- 支持 amd64 / arm64（飞牛 NAS、群晖等）
- 微信升级后可在面板里刷新实例

与团效助手集成：每个实例的数据卷单独挂给对应的 keyagent + collector。

## 实施阶段

### Phase 1（本仓库已提供）✅

- [x] `infra/docker-compose.wechat.yml` — Linux 微信 + 密钥侧车
- [x] `infra/Dockerfile.wechat-keyagent` — 基于 [wechat-decrypt](https://github.com/sheldonzipingchen/wechat-decrypt)
- [x] `scripts/wechat-docker-up.sh` — 一键启动

### Phase 2（待开发）— collector 读解密库

在 `apps/server/collector/` 增加 `linux_decrypt` 适配器：

1. 监听 `wechat_decrypted` 卷中的 `message_*.db`
2. 增量读取新消息，写入 `msg_messages`（字段与现网一致）
3. 头像改读 Linux `contact` 表或 CDN（不再依赖 Mac `head_image.db`）

环境变量草案：

```bash
COLLECTOR_BACKEND=linux_decrypt
WECHAT_DECRYPTED_ROOT=/data/decrypted
```

### Phase 3（可选）— 群发

Linux 容器内微信可通过 VNC 自动化或独立发消息服务；与 Mac `wechat-mcp` 不同，需单独评估。

## 常见问题

**Q: Mac 上能跑吗？**  
能试，但 Docker 里是 Linux 微信，体验和性能不如本机 Mac 微信 + wechat-cli。生产采集仍建议 Linux 服务器。

**Q: 微信升级后怎么办？**  
拉新镜像并重启容器；登录状态在卷里一般保留。WechatOnCloud 提供「刷新实例」。

**Q: keyagent 一直 skip？**  
先确认 Web UI 里已登录并打开过群聊；`docker logs tuanxiao-wechat` 看微信进程是否在跑。

**Q: 安全吗？**  
微信容器需 `privileged` + keyagent 需 `SYS_PTRACE` 才能读进程内存提钥。仅部署在可信内网，勿暴露 `:5800` 到公网。

## 相关链接

- [ricwang/docker-wechat](https://github.com/RICwang/docker-wechat) — 本方案微信镜像
- [Gloridust/WechatOnCloud](https://github.com/Gloridust/WechatOnCloud) — 多实例面板
- [sheldonzipingchen/wechat-decrypt](https://github.com/sheldonzipingchen/wechat-decrypt) — Linux 提钥解密
- [r266-tech/wechat-cli](https://github.com/r266-tech/wechat-cli) — Mac/Windows 采集（非 Linux 容器）
