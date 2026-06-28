# mcf 反向 SSH 隧道（本机 API → 服务器）

让 **mcf 服务器** 通过 SSH 反向隧道访问 **另一台电脑** 上运行的团小 API，无需改路由器、无需 VPN 反向路由。

## 适用场景

| 场景 | 是否适合 |
|------|----------|
| mcf 上跑脚本/服务要调本机 `:8088` API | ✅ |
| 临时联调、内网穿透 | ✅ |
| 微信小程序公网 HTTPS 访问 | ❌ 请用 [Cloudflare Tunnel](./PROJECT_DESIGN.md#102-cloudflare-tunnel-配置示例) |
| 需要 100% 免维护的长期公网入口 | ❌ 优先 Cloudflare Tunnel |

## 拓扑

```
另一台电脑（跑 API :8088）
    │
    │  SSH 出站（autossh 长连接）
    ▼
mcf 服务器 81.71.50.65
    │
    └── 127.0.0.1:18088  ──映射──►  电脑 127.0.0.1:8088
```

在 mcf 上访问 `http://127.0.0.1:18088/health` 即等于访问电脑上的团小 API。

---

## 前置条件

### 电脑端

- 能 SSH 登录 mcf：`ssh root@81.71.50.65`（或已配置 `Host mcf`）
- 本机已配置 SSH 私钥，且公钥已加入 mcf 的 `~/.ssh/authorized_keys`
- 团小 API 在本机监听（默认 `8088`）：

```bash
cd tuanxiao/apps/server
source .venv/bin/activate
uvicorn api.main:app --host 127.0.0.1 --port 8088
```

验证本机：

```bash
curl http://127.0.0.1:8088/health
```

### mcf 端（一次性）

确认 `sshd` 允许 TCP 转发。SSH 登录 mcf 后检查 `/etc/ssh/sshd_config`：

```
AllowTcpForwarding yes
ClientAliveInterval 60
ClientAliveCountMax 3
```

改完后：`systemctl restart sshd`（或 `service sshd restart`）。

反向端口建议只绑本机回环（脚本里已用 `127.0.0.1:18088`），不暴露到公网。

---

## 端口约定

| 位置 | 地址 | 说明 |
|------|------|------|
| 电脑本机 API | `127.0.0.1:8088` | 团小 FastAPI |
| mcf 反向入口 | `127.0.0.1:18088` | 映射到电脑 8088 |

多台电脑同时连 mcf 时，**每台用不同远程端口**，例如：

| 电脑 | mcf 上端口 |
|------|------------|
| A | `18088` |
| B | `18089` |
| C | `18090` |

---

## 一、SSH 配置（每台电脑做一次）

编辑 `~/.ssh/config`，增加或确认：

```sshconfig
Host mcf
    HostName 81.71.50.65
    User root
    Port 22
    IdentityFile ~/.ssh/id_rsa
    IdentitiesOnly yes
    ServerAliveInterval 30
    ServerAliveCountMax 3
    TCPKeepAlive yes
    ExitOnForwardFailure yes
```

测试：

```bash
ssh mcf 'hostname'
```

---

## 二、手动启动（验证用）

在 **跑 API 的那台电脑** 上：

```bash
ssh -N \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18088:127.0.0.1:8088 \
  mcf
```

保持该终端不关。另开终端，在 **mcf** 上验证：

```bash
ssh mcf 'curl -s http://127.0.0.1:18088/health'
```

看到 JSON 健康检查即成功。

---

## 三、长期保活：autossh

裸 `ssh -R` 会在网络闪断、电脑睡眠后断开；用 **autossh** 自动重连。

### macOS

```bash
brew install autossh
```

### Linux（Debian/Ubuntu）

```bash
sudo apt install autossh
```

### 前台运行（调试）

```bash
autossh -M 0 -N \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18088:127.0.0.1:8088 \
  mcf
```

`-M 0`：不占用额外监控端口，靠 SSH 保活检测断线。

---

## 四、开机自启

### macOS（LaunchAgent）

创建 `~/Library/LaunchAgents/com.tuanxiao.mcf-tunnel.plist`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.tuanxiao.mcf-tunnel</string>
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/autossh</string>
        <string>-M</string>
        <string>0</string>
        <string>-N</string>
        <string>-o</string>
        <string>ServerAliveInterval=30</string>
        <string>-o</string>
        <string>ServerAliveCountMax=3</string>
        <string>-R</string>
        <string>127.0.0.1:18088:127.0.0.1:8088</string>
        <string>mcf</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/mcf-tunnel.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/mcf-tunnel.err</string>
</dict>
</plist>
```

Intel Mac 若 autossh 在 `/usr/local/bin/autossh`，改对应路径。

加载：

```bash
launchctl load ~/Library/LaunchAgents/com.tuanxiao.mcf-tunnel.plist
launchctl start com.tuanxiao.mcf-tunnel
```

查看日志：

```bash
tail -f /tmp/mcf-tunnel.log /tmp/mcf-tunnel.err
```

卸载：

```bash
launchctl unload ~/Library/LaunchAgents/com.tuanxiao.mcf-tunnel.plist
```

### Linux（systemd 用户服务）

创建 `~/.config/systemd/user/mcf-tunnel.service`：

```ini
[Unit]
Description=Tuanxiao reverse SSH tunnel to mcf
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/bin/autossh -M 0 -N \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18088:127.0.0.1:8088 \
  mcf
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```

启用：

```bash
systemctl --user daemon-reload
systemctl --user enable --now mcf-tunnel.service
systemctl --user status mcf-tunnel.service
```

---

## 五、电脑端还需要做的

### 1. 尽量别让机器睡眠（跑 API 的机器）

- macOS：系统设置 → 锁定屏幕 / 电池 → 接通电源时关闭「使显示器进入睡眠」；或使用 `caffeinate -dims` 调试
- 睡眠会导致隧道断开；autossh/launchd 会在唤醒后重连，但会有空窗期

### 2. 代理/VPN 注意

若本机有 Clash 等全局 TUN，确保 **到 81.71.50.65 的 SSH 直连**，不要被错误代理。可在 `~/.ssh/config` 对 mcf 单独设：

```sshconfig
Host mcf
    ProxyCommand none
```

或在代理规则里把 `81.71.50.65` 设为 DIRECT。

### 3. 本机 API 先起来，再起隧道

顺序：Postgres/Redis → `uvicorn :8088` → autossh。

---

## 六、在 mcf 上使用

```bash
# 健康检查
curl http://127.0.0.1:18088/health

# API 文档（若未禁）
curl -I http://127.0.0.1:18088/docs
```

其他 mcf 上的服务把 `API_BASE` 设为 `http://127.0.0.1:18088` 即可。

---

## 七、故障排查

| 现象 | 可能原因 | 处理 |
|------|----------|------|
| `Connection refused`（mcf 上 curl 18088） | 隧道未建立 | 电脑端检查 autossh 是否在跑 |
| `ssh: connect to host ... timed out` | 网络/防火墙 | ping mcf；检查本机代理 |
| 隧道经常断 | 睡眠、NAT 超时 | autossh + ServerAlive；避免睡眠 |
| `Warning: remote port forwarding failed` | mcf 上 18088 已被占用 | 换端口或 `ssh mcf 'ss -lntp \| grep 18088'` 查占用 |
| mcf 能通但 API 502/空 | 本机 8088 未启动 | 先 `curl localhost:8088/health` |
| 换电脑后不通 | 新电脑未配密钥/端口冲突 | 配 authorized_keys；用 18089 等新端口 |

### 常用命令

```bash
# 电脑：隧道是否在跑
pgrep -fl autossh

# mcf：反向端口是否在听
ssh mcf 'ss -lntp | grep 18088'

# mcf：看 sshd 转发
ssh mcf 'grep -E "AllowTcp|ClientAlive" /etc/ssh/sshd_config'
```

---

## 八、与新电脑对接清单

在新电脑上按顺序做：

1. [ ] 生成 SSH 密钥：`ssh-keygen -t ed25519 -C "tuanxiao-tunnel"`
2. [ ] 公钥追加到 mcf：`ssh-copy-id root@81.71.50.65`（或手动写入 `authorized_keys`）
3. [ ] 配置 `~/.ssh/config` 的 `Host mcf`（见上文）
4. [ ] 克隆/部署团小，启动 API `:8088`
5. [ ] 手动 `ssh -R` 测通
6. [ ] 安装 autossh + LaunchAgent/systemd
7. [ ] 在 mcf 上 `curl http://127.0.0.1:18088/health` 确认

若已有其他电脑占用 `18088`，把文档中所有 `18088` 改成新端口（如 `18089`），并在 mcf 上用新端口访问。

---

## 九、与 VPN / Cloudflare 的关系

| 方案 | 作用 |
|------|------|
| 路由器 L2TP → mcf | 家里设备出站 VPN；**不能**替代反向隧道 |
| 本文 SSH 反向隧道 | mcf → 某台电脑的 API |
| Cloudflare Tunnel | 公网 HTTPS → 本机 API（小程序推荐） |

三者可并存：小程序走 Cloudflare；mcf 内部调试用反向隧道。

---

## 参考

- 项目部署总览：[PROJECT_DESIGN.md §10](./PROJECT_DESIGN.md)
- mcf SSH 别名示例：本机 `~/.ssh/config` 中 `Host mcf`
