---
name: tuanxiao-mini-ui
description: >-
  团效助手小程序 UI 实现规范。开发 apps/mini 页面、组件、样式时使用。
  强制奢华金 Design Tokens，结合微信官方规范与 B 端数据密集型布局。
  与 ui-craft、ui-design-brain、wechat-miniprogram-designUI 配合使用。
---

# 团效助手 · 小程序 UI 规范

## 何时使用

- 实现或修改 `apps/mini/**` 任意页面、组件、`pages.json`
- 将 `docs/MINI_PAGES.md` / `docs/UI_DESIGN_PROMPTS.md` 的设计落地为代码
- 评审小程序 UI 是否偏离品牌色或微信规范

## 必读文档（项目内）

| 文档 | 用途 |
|------|------|
| `docs/MINI_PAGES.md` | 15 页路由、结构线框、逐页提示词 |
| `docs/UI_DESIGN_PROMPTS.md` | 全局基线、Design Tokens |
| `assets/theme-colors.png` | 奢华金色板参考 |

## Design Tokens（强制）

```scss
// apps/mini/src/styles/tokens.scss
$color-primary: #C58E4B;       // 奢华金 — 导航、主按钮、选中 Tab、标签
$color-primary-dark: #B07D3A;  // 顶栏渐变
$color-primary-light: #FFF8EE; // 提示条、头部浅底
$color-text: #444444;
$color-text-secondary: #999999;
$color-danger: #D81E1E;        // 仅：发送、导出、删除、告警
$color-border: #E8E8E8;
$color-bg: #F5F5F5;
$radius-card: 16rpx;
$radius-button: 12rpx;
```

**禁止**：紫色渐变、默认 Inter 审美、满屏红色、C 端促销大红大绿。

## 协作 Skill

按任务组合使用：

| 任务 | Skill |
|------|-------|
| 整体精致、防 AI 味 | `ui-craft` + `ui-craft-dense-dashboard` |
| 表格/表单/列表组件 | `ui-design-brain` |
| 页面打磨 | `polish` |
| 新页面前线框 | `shape` |
| Token 体系 | `tokens` |
| 微信 rpx/胶囊/TabBar/审核 | `wechat-miniprogram-designUI` |

## Discovery 默认值（团效助手）

向 `ui-craft` Discovery 阶段提供以下默认，**用户未另行指定时采用**：

| 项 | 值 |
|----|-----|
| 风格 | B 端工作台、奢华克制、数据清晰 |
| 主色 | `#C58E4B`（不要用蓝色默认） |
| 字体 | 系统默认 + 数字等宽感；避免 Inter 作为刻意选择 |
| CRAFT_LEVEL | 7 |
| MOTION_INTENSITY | 3（小程序克制动效） |
| VISUAL_DENSITY | 7（统计表信息密度偏高） |

## 页面实现顺序建议

1. `styles/tokens.scss` + `uni.scss` 变量
2. Tab 四主页：`home` → `stats/query` → `subscription/list` → `mine`
3. 统计闭环：`orders` → `order-edit` → `export`
4. 消息闭环：`search` → `broadcast/compose` → `progress`

## 微信合规要点

实现前查阅 `wechat-miniprogram-designUI`：

- 自定义导航注意胶囊按钮避让
- TabBar 最多 5 项，本项目 4 项
- 列表左滑删除热区 ≥ 88rpx
- 统计表支持横向滚动，勿挤压到不可读

## 验收

页面完成后自检：

- [ ] 三色板仅金/灰/红（红仅 CTA）
- [ ] 中文简体文案
- [ ] 空态、加载态、断连态有设计（见 MINI_PAGES §六）
- [ ] 与 `MINI_PAGES.md` 路由、区块一致
