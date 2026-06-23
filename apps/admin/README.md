# apps/admin — PC 管理端（超级管理员）

Vue3 + Vite + Element Plus，与小程序同色板。

## 职责

- 用户审核、解析复核队列、群发审计
- 全站群/订阅总览、系统配置（Ollama、隧道、采集状态）
- 别名表在线编辑

## 目录说明

见 [docs/DIRECTORY_STRUCTURE.md](../../docs/DIRECTORY_STRUCTURE.md) §3。

## 开发（待初始化）

```bash
pnpm install
pnpm dev   # 默认 :5173，代理到 api:8080
```

## API

管理端路由前缀：`/api/v1/admin/*`，需 `super_admin` 角色。
