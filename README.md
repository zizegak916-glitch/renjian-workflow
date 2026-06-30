# 人间仍存 · 写作工作流

把《人间仍存》从"写作 → 校验 → 同步 → 发布 → 监控"全自动串起来的 5 层闭环系统。

## 🎯 设计目标

| 组件 | 取代 | 增量价值 |
|---|---|---|
| `bin/ainovel-write.sh v2` | 老版 `ainovel-write.sh` | 编排：写/校验/同步全链 |
| `lib/orchestrator.py` | 手工跑多步 | 单行调用串起全链 |
| `bin/monitor.sh` | 手工 `ls` 数章节 | 自动算进度+生成 TG 报告 |
| `cron` 监控 | 凭记忆同步 | 24h 内必须看到结果 |
| GitHub Pages 仪表盘 | 自查文件 | 公开视角+自动 build |

## 📁 项目结构

```
/root/renjian-workflow/
├── bin/
│   ├── ainovel-write.sh          # CLI 总入口（替 v1）
│   └── monitor.sh                # 监控+报告（cron 用）
├── lib/
│   ├── chapter_validator.py      # 排雷手册硬约束（字数/破折号/禁词）
│   ├── sync_manager.py           # 3 目的地分发
│   ├── workflow_state.py         # JSON 状态持久化
│   ├── progress_reporter.py      # TG 短报告
│   ├── content_filter.py         # 本地→番茄内容净化
│   ├── github_pusher.py          # git 强制推到已有 repo
│   └── orchestrator.py           # 端到端编排
├── config/
│   ├── renjian.env               # 环境变量
│   ├── codex_prompt_header.txt   # Codex 写作提示词头部
│   └── state.json                # 章节完成状态（持久）
├── tests/test_workflow.py        # 23 个测试覆盖核心
├── .github/workflows/
│   ├── build-pages.yml           # Pages 自动 build
│   └── chapters-stale.yml        # 章节停滞告警
├── dist/                         # 仪表盘静态站点（GitHub Pages source）
│   └── index.html
└── logs/
    └── codex.log                 # Codex 调用日志
```

## 🚀 用法

### 单章节全流程
```bash
/root/ainovel-write 5           # 写第 5 章 + 校验 + 同步 + GitHub push
```

### 单步
```bash
/root/ainovel-write --status                   # 看进度
/root/ainovel-write --report                   # 推 telegram
/root/ainovel-write --validate-only 5          # 只校验已有第5章
/root/ainovel-write --sync-only 5              # 只同步（重跑）5
/root/ainovel-write --write-only 22            # 只写第22章
/root/ainovel-write --sync-batch 1 21          # 批量同步1-21章
/root/ainovel-write --dry-run 5                # 模拟全流程
```

### 监控
```bash
/root/renjian-workflow/bin/monitor.sh           # 打印报告
/root/renjian-workflow/bin/monitor.sh --push    # 推 telegram
```

### 测试
```bash
cd /root/renjian-workflow && python3 -m pytest tests/ -v
```

## 🌐 多目的地分发

| 目的地 | 路径 | 用途 |
|---|---|---|
| 写作输出 | `/root/人间仍存_写作输出/` | Codex 输出目标 |
| GitHub 本地 | `/root/人间仍存/` | git push 源 |
| 番茄待发布 | `/root/fanqie_auto_publish/chapters/人间仍存/` | Playwright 手动触发布 |
| Obsidian | `/root/obsidian-vault/100-Project/人间仍存/` | 个人笔记 |

## ⚙️ Cron 任务

| ID | schedule | 推送 | 用途 |
|---|---|---|---|
| `renjian-monitor-6h` (`1042deec1cc3`) | every 6h | origin | 进度监控+告警 |
| `renjian-daily-report` (`436fe7c54c79`) | every 24h | origin | 进度日报 |

## 🛡️ 排雷手册硬约束（自动校验）

每章自动检测：
- ✅ 字数 2000-3300
- ✅ 中文破折号 `——` ≤ 5
- ✅ 禁词：候源 / 活人锚点 / 本章代价 / 胸冷 / 冷损 / 体弱 / 写没 / 候而未决
- ✅ 中文字符计数（不数 utf-8 bytes）

## 🧪 TDD

```bash
$ python3 -m pytest tests/ -v
============================= 23 passed in 0.24s ==============================
```

## 📜 当前状态

- 已完成章节：20 章（11.1%）
- 番茄已发：手工触发（`fanqie_auto_publish/server_publish_edit.py`）
- GitHub：本地 20 章已 git add（remote 未配置）

## ⚠️ 铁律

1. **GitHub 推到已有 repo，别新建** — 已在 `github_pusher.py` 强制
2. **替换 = 推送覆盖原有文件** — 不允许新建文件并存
3. **改大纲说"大纲"别"大钢"** — 两个不同字
4. **Codex 答楔前必先读 `/tmp/wanliu_complete.txt`** — 见 skill `renjian-mine-clearing`
