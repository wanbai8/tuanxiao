# apps/admin — PC 管理端（超级管理员）

Vue3 + Vite + Element Plus + Pinia，奢华金主题（`#C58E4B`）。

## 页面

| 路由 | 功能 |
|------|------|
| `/login` | ADMIN_TOKEN 登录 |
| `/dashboard` | 工作台总览 |
| `/users/pending` | 用户审核 |
| `/users` | 全部用户 / 改角色 |
| `/chats` | 群列表 |
| `/chats/subscriptions` | 订阅总览 |
| `/analyze/review` | 解析复核队列 |
| `/analyze/replay` | 重跑解析 |
| `/broadcasts` | 群发审计 |
| `/system/settings` | 系统配置（微信/支付/应用/Ollama） |
| `/system/status` | 服务状态探针 |

## 开发

```bash
# 根目录
npm run admin:install   # 首次
npm run server:dev      # API :8088
npm run admin:dev       # PC :5173
```

登录令牌：`config/.env` 中的 `ADMIN_TOKEN`（默认 `change-me-admin-token`）。

## API

管理端路由前缀：`/api/v1/admin/*`，请求头 `X-Admin-Token`。
