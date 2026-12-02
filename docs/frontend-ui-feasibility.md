# Devin-style Frontend Feasibility（可行性分析）

> 参考截图风格：左侧 Bots / Sessions，右侧聊天气泡 + 可折叠 Activity steps + 底部输入框。  
> 目标：评估能否在当前 `agent_runtime` 底座上做独立前端工程，以及怎么分期。

---

## 1. 截图 UI 拆解（我们要对齐什么）

| UI 模块 | 截图里的含义 | 当前仓库有没有 | 难度 |
|---------|--------------|----------------|------|
| 窄图标栏 | 应用级导航 | 无 | 低（纯前端） |
| Bots 列表 | 多角色 Agent（Security / Design…） | 有雏形：`agents/*.yaml` | 中 |
| Sessions 列表 | 多会话 / 多任务线程 | 无持久会话 | 中 |
| Needs you | 等人确认的 PR / 审批 | 无 HITL / PR 集成 | 高 |
| 聊天气泡 | User / Agent 消息 | CLI 有单轮结果 | 低–中 |
| Activity 折叠条 | 探索仓库、改文件、+13/-1 | 有 `StepLog`（tool/text） | 中 |
| PR / Commit 卡片 | 链到 GitHub PR | 无 git/PR 工具 | 高 |
| 底部 Composer | 多行输入 + 附件 + 模型档位 | 无 | 低 |

一句话：截图是 **「多 Bot × 多 Session × 富媒体 Agent 工作台」**；我们现在是 **「单进程 ReAct 底座 + CLI」**。

---

## 2. 总体可行性结论

| 层级 | 结论 |
|------|------|
| **做同风格聊天壳（布局 + 气泡 + steps）** | **可行，推荐先做** |
| **多 Bot（映射多个 role YAML）** | **可行** |
| **多 Session（会话列表 + 历史）** | **可行**（需加 session 存储） |
| **流式逐步展示 tool 过程** | **可行但需改底座**（现只有整轮结束后的 `steps`） |
| **真实 GitHub PR 卡片 / Needs you** | **后期才可行**（要 git + GitHub API + 审批流） |
| **一比一复刻 Devin 产品** | **不可作为短期目标**（对方是完整 IDE/云执行平台） |

**推荐策略：** 视觉与信息架构对齐截图；能力按 MVP → V1 → V2 递进，不要一上来做 PR/多仓执行。

---

## 3. 和现有底座的缺口

当前可用：

```text
AgentRuntime.run(user_input) -> RunResult(answer, stop_reason, steps[], messages[])
StepLog: step / elapsed_ms / kind(tool|text|stop) / detail / tokens_est
agents/*.yaml  = Bot 人设
```

缺口：

1. **没有 HTTP API** — 前端无法直接 import Python 包（浏览器侧）
2. **没有 Session 模型** — 每次 `run()` 基本是新上下文（需会话 ID + 历史）
3. **没有逐步事件流** — UI 想边跑边展开 Activity，需要 callback / SSE / WebSocket
4. **没有附件、模型档位、PR 卡片领域对象**
5. **前端工程不存在** — 需独立 `web/` 或 monorepo 子项目

---

## 4. 推荐架构（可行路径）

```text
web/  (React + Vite)          api/  (FastAPI)
┌─────────────────────┐       ┌──────────────────────────┐
│ Sidebar: Bots       │       │ GET  /bots               │
│ Sidebar: Sessions   │◄─────►│ GET/POST /sessions       │
│ Chat + Activity     │  HTTP │ POST /sessions/:id/chat  │
│ Composer            │  SSE  │ GET  /sessions/:id/events│
└─────────────────────┘       └────────────┬─────────────┘
                                           │
                                           ▼
                                  agent_runtime (现有底座)
                                  agents/*.yaml = Bots
```

### 前端技术建议（锁定）

- **React + Vite + TypeScript**
- 样式：轻量 CSS Modules / Tailwind（避免过重设计系统）
- 状态：React Query + 本地 store（sessions）
- 不选 Streamlit/Gradio：很难做出截图这种三栏工作台

### 后端技术建议（锁定）

- **FastAPI** 包一层现有 `AgentRuntime`
- 先 **整轮返回**（answer + steps）；再加 **SSE 逐步推送**
- Session 先 **SQLite / JSON 文件**；不必一上来 Postgres

---

## 5. 分期实现（Implementation Plan）

### Phase A — UI Shell（纯前端，可假数据）【1–3 天】

目标：看起来像截图，不一定接真 Agent。

- [x] 三栏布局：icon rail + left panel + main chat
- [x] Bots / Sessions 列表（Sessions 用 localStorage；Bots 接 API）
- [x] 聊天气泡 + 可折叠 Activity rows
- [x] 底部 Composer
- [x] 响应式：窄屏可折叠左侧栏

**验收：** 浏览器打开即有 Devin-like 布局；点击 Session 切换假对话。

### Phase B — 接真 Agent（最小闭环）【2–4 天】

- [x] FastAPI：`POST /api/chat` → `AgentRuntime.run`
- [x] Bots ← 扫描 `agents/*.yaml`
- [x] 返回 `answer` + `steps` 渲染到 Activity
- [x] 前端经 Vite proxy 访问 API；密钥仍只在后端 `.env`

**验收：** 页面里提问，能看到 `list_dir` 等 step，再出最终回答（与 CLI 同能力）。

### Phase C — Sessions + 多轮【2–3 天】

- [ ] Session CRUD + 消息持久化
- [ ] 同一 Session 多轮对话（把历史喂回 runtime/context）
- [ ] 左侧 Sessions 与真实数据同步

### Phase D — 体验增强【可选】

- [ ] SSE：每执行一个 tool 就推一条 Activity
- [ ] 模型档位（映射 `RunConfig.model`）
- [ ] 简单附件（上传文本/文件进 workspace）

### Phase E — 截图里的「高级能力」（明确后置）

- [ ] Git diff / +13 -1 卡片
- [ ] GitHub PR 链接与 “View PR”
- [ ] Needs you / 人机审批
- [ ] 多仓探索

这些不是前端皮就能做的，依赖新 tools + 权限模型。

---

## 6. 建议的仓库结构

```text
ai-agent/
  src/agent_runtime/     # 现有底座（保持）
  api/                   # FastAPI 网关（新建）
  web/                   # React 前端（新建）
  agents/                # = Bots 定义
  docs/
    frontend-ui-feasibility.md
```

`develop` 分支上开发；稳定后再合 `main`。

---

## 7. 风险

| 风险 | 缓解 |
|------|------|
| 把 Devin 全能平台当 MVP | 严格 Phase A/B；PR/Git 进 Phase E |
| 前端直连 GLM Key | 禁止；Key 只放后端 |
| 无流式导致「卡住感」 | Phase B 先转圈；Phase D 再 SSE |
| 多 Bot 共享不安全工具 | 沿用 role `allowed_tools` 白名单 |
| UI 过度设计 | 先信息架构与交互，少做装饰动效 |

---

## 8. 工作量粗估

| 范围 | 人天（单人） |
|------|----------------|
| Phase A UI shell | 1–3 |
| Phase B 接 Agent | 2–4 |
| Phase C Sessions | 2–3 |
| Phase D SSE 等 | 2–4 |
| Phase E PR/Git | 1–2 周+ |

---

## 9. Go / No-Go

- **Go（现在就该做）：** Phase A + B —— Devin 风格壳 + 打通现有 GLM Agent  
- **Later：** Sessions 持久化、流式 steps  
- **No-Go（短期不做）：** 完整 Devin（云 IDE、多仓、自动 PR 工作流）

---

## 10. 下一步（待你确认）

请选一个启动方式：

1. **只写前端 shell（Phase A，mock 数据）**
2. **前端 shell + FastAPI 真聊天（Phase A+B）** ← 推荐
3. **先只做 FastAPI，前端稍后**

确认后在 `develop` 分支落地对应工程脚手架与首屏布局。
