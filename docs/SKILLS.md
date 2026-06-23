# 已安装的 UI Skills

> 用于团效助手小程序 UI 设计与实现

## 全局（`~/.cursor/skills/`）

| Skill | 来源 | 用途 |
|-------|------|------|
| [ui-craft](https://github.com/educlopez/ui-craft) | GitHub | 整体设计工程、防 AI 丑 UI |
| ui-craft-dense-dashboard | ui-craft 子 skill | 数据密集型仪表盘/统计表 |
| polish | ui-craft 子 skill | 页面最终打磨 |
| shape | ui-craft 子 skill | 新页面前线框 |
| tokens | ui-craft 子 skill | Design Tokens 体系 |
| [ui-design-brain](https://github.com/carmahhawwari/ui-design-brain) | GitHub | 60+ 组件最佳实践 |
| [wechat-miniprogram-designUI](https://github.com/Billzhouheart/wechat-miniprogram-designUI) | GitHub | 微信小程序官方设计规范 |

源码克隆：`~/.cursor/skills/_vendor-ui-craft`（ui-craft 完整仓库）

## 项目级（`.cursor/skills/`）

| Skill | 说明 |
|-------|------|
| **tuanxiao-mini-ui** | 本项目奢华金 Tokens + 文档索引 + 与上述 skill 协作方式 |
| 其余 | 符号链接到全局同名 skill |

## 使用示例

在 Cursor 对话中说：

```
用 tuanxiao-mini-ui + ui-craft-dense-dashboard，
按 docs/MINI_PAGES.md 实现 stats/query 页面
```

或打磨现有页面：

```
用 polish + tuanxiao-mini-ui 优化订单明细列表
```

## 更新 Skill

```bash
# ui-craft
cd ~/.cursor/skills/_vendor-ui-craft && git pull

# ui-design-brain / wechat-miniprogram-designUI
cd ~/.cursor/skills/ui-design-brain && git pull
cd ~/.cursor/skills/wechat-miniprogram-designUI && git pull
```

安装后 **重启 Cursor** 以加载新 skill。
