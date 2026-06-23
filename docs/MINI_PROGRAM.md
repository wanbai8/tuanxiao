# 小程序功能规格（团长 / 合伙人端）

> 配套 `PROJECT_DESIGN.md` v0.2  
> **页面关系、结构线框、逐页 UI 提示词** → 见 [MINI_PAGES.md](./MINI_PAGES.md)

---

## 页面一览（15 页）

| 类型 | 页面 |
|------|------|
| 鉴权 | `auth/login`、`auth/pending` |
| Tab 主页 | `home/index`、`stats/query`、`subscription/list`、`mine/index` |
| 订阅 | `subscription/search` |
| 群发 | `broadcast/compose`、`progress`、`history` |
| 统计 | `stats/orders`、`order-edit`、`export` |
| 我的 | `mine/guide`、`mine/review`（超管） |

## 用户流程

```
打开小程序 → 微信授权登录
  ├─ 未审核 → pending（可填手机号）
  └─ 已审核 → Tab 首页
        ├─ 首次 → 引导订阅群
        └─ 已有订阅 → 工作台数据 + 统计/群发
```

## 文档索引

| 文档 | 内容 |
|------|------|
| [MINI_PAGES.md](./MINI_PAGES.md) | 页面关系图、pages.json、结构线框、**逐页设计提示词** |
| [UI_DESIGN_PROMPTS.md](./UI_DESIGN_PROMPTS.md) | 全局基线、Design Tokens、出图建议 |

## 核心 API

| 场景 | API |
|------|-----|
| 登录 | `POST /auth/wx-login` |
| 群订阅 | `GET /chats/available`、`POST/DELETE /subscriptions` |
| 统计 | `GET /stats/summary`、`GET /stats/orders`、`POST /stats/regenerate` |
| 明细 | `DELETE/PATCH/POST /order-lines` |
| 导出 | `GET /stats/export` |
| 群发 | `POST /broadcasts`、`GET /broadcasts/{id}` |
