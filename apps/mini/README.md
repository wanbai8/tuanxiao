# apps/mini — 微信小程序（团长 / 合伙人）

uni-app + Vue3 + Pinia，奢华金主题（`#C58E4B`）。

## 职责

- 群订阅、统计查询、订单明细、导出、批量群发
- Tab：首页 / 统计 / 消息 / 我的

## 目录说明

见 [docs/DIRECTORY_STRUCTURE.md](../../docs/DIRECTORY_STRUCTURE.md) §2。

## 开发

推荐在**项目根目录**执行（见根 `package.json` / `Makefile`）：

```bash
npm run mini:install    # 首次安装依赖
npm run mini:dev        # 监听编译 → dist/dev/mp-weixin
npm run mini:build      # 单次构建 → dist/build/mp-weixin
```

也可在本目录：

```bash
npm install
npm run dev:mp-weixin   # 微信开发者工具导入 dist/dev/mp-weixin
npm run build:mp-weixin
npm run dev:h5          # H5 预览
```

Agent 修改 `src/` 后会按 `.cursor/rules/mini-auto-build.mdc` 自动跑根目录 `npm run mini:build`。

### 环境变量

| 文件 | 说明 |
|------|------|
| `.env.development` | `VITE_API_BASE_URL` 默认 `http://127.0.0.1:8088` |

### 登录页

- 路径：`src/pages/auth/login.vue`
- 流程：`uni.login` → `POST /api/v1/auth/wx-login`
- 未配置 AppID 时，后端开发模式用 `dev_{code}` 自动通过审核

## 设计参考

- [MINI_PAGES.md](../../docs/MINI_PAGES.md) — **页面关系、结构、逐页 UI 提示词（15 页）**
- [MINI_PROGRAM.md](../../docs/MINI_PROGRAM.md)
- [UI_DESIGN_PROMPTS.md](../../docs/UI_DESIGN_PROMPTS.md) — 全局基线 & Tokens
