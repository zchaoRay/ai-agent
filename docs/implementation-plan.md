# Agent Loop Runtime（底座）实现计划

> 文档目录：`docs/`  
> 目标：实现一个可复用的 Python Agent 运行时底座（ReAct + tool-calling），先接 GLM。

---

## 1. 背景与目标

### 要做什么

做一个 **Agent Loop Runtime「底座」**，负责：

- 用 Prompt / 角色定义 Agent 身份与边界
- 管理上下文（context），避免无限膨胀
- 限制循环（步数 / 时间 / 工具次数）
- 调用 Tools，以及加载 / 使用 Skills
- 跑 **ReAct（tool-calling 变体）** 循环，对接 GLM API

### 不做什么（MVP 之外）

- 完整产品 UI / 多 Agent 协作
- 向量长期记忆
- 无限制 Shell / 浏览器自动化
- Claude 完整适配（预留接口即可）
- 精确 tokenizer 计费

### 已有基础

- 根目录 [`test_glm_api.py`](../test_glm_api.py) 已验证 GLM API Key 可用
- 模型调用可复用其中的 HTTP 请求模式，并升级为支持 `tools` / `tool_calls`

---

## 2. 循环范式：ReAct（结构化工具调用）

采用 **现代 tool-calling ReAct**，不采用经典文本 `Thought:/Action:/Observation:` 解析。

每一步对应：

1. **Reason**：调用 GLM，决定下一步（文本回答或 tool_calls）
2. **Act**：运行时执行 tool / 加载 skill
3. **Observe**：把工具结果追加进上下文
4. **Repeat**：直到无 tool_calls（最终回答）或 Budget 触发停止

```text
用户输入
  → 组装 system + 历史 + 可用 tools
  → 调用 GLM
  → 有 tool_calls？执行并写回上下文，再调 GLM
  → 没有？输出最终答案
  → 超步数/时间/工具次数？强制停止
```

---

## 3. 目标目录结构

```text
ai-agent/
  docs/
    implementation-plan.md   # 本文件
  pyproject.toml
  .env.example
  README.md
  src/agent_runtime/
    __init__.py
    types.py           # Message, ToolSpec, ToolResult, RunConfig, RunResult
    budget.py          # max_steps / max_wall_seconds / max_tool_calls
    context.py         # 历史窗口 + 溢出摘要
    prompt.py          # role + skill → system prompt
    provider_glm.py    # GLM chat.completions + tools
    tools.py           # ToolRegistry
    skills.py          # skills/*/SKILL.md 发现与加载
    loop.py            # AgentLoop（ReAct）
    runtime.py         # AgentRuntime 门面
  agents/
    researcher.yaml
  skills/
    echo/
      SKILL.md
  tools_builtin/
    filesystem.py      # list_dir, read_file（限定工作区）
  examples/
    cli_chat.py
  tests/
    test_budget.py
    test_context.py
    test_loop_mock.py
  test_glm_api.py      # 现有连通性脚本（可保留）
```

---

## 4. 关键设计决策（MVP 锁定）

| 项 | 决策 |
|----|------|
| 语言 | Python 3.11+，尽量 stdlib；HTTP 可用 `urllib` 或 `httpx` |
| 框架 | 不引入 LangChain / LlamaIndex，循环逻辑自己掌控 |
| 模型 | 先只接 GLM（`ZHIPUAI_API_KEY`） |
| 角色 | `agents/*.yaml`：`name` / `system_prompt` / `allowed_tools` / `allowed_skills` / `defaults` |
| Tools | 显式注册；角色白名单过滤；返回 `ToolResult(ok, content, error)` |
| Skills | Cursor 风格 `skills/<name>/SKILL.md`；提供 `list_skills` / `load_skill` |
| Context | 保留最近 N 条；超字符预算则摘要压缩 |
| Budget | `max_steps=8`，`max_wall_seconds=120`，`max_tool_calls=20` |
| 密钥 | 只走环境变量，禁止写入仓库 |

### 接口草图

```python
@dataclass
class RunConfig:
    model: str = "glm-4.5-flash"
    max_steps: int = 8
    max_wall_seconds: float = 120
    max_tool_calls: int = 20
    context_max_messages: int = 20
    context_max_chars: int = 60_000

class AgentRuntime:
    def run(self, user_input: str, config: RunConfig | None = None) -> RunResult: ...
```

---

## 5. 分阶段实现（Implementation Phases）

### Phase 0 — 工程脚手架（约 0.5 天）

- [x] 创建 `pyproject.toml`（包名 `agent_runtime`，src layout）
- [x] 创建 `.env.example`（`ZHIPUAI_API_KEY=`、`GLM_MODEL=`）
- [x] 创建根 `README.md`（如何安装、如何跑 CLI）
- [x] 保证 `python -m pytest` / `python examples/cli_chat.py` 路径可用

**完成标准：** 空包可安装（editable），导入 `agent_runtime` 不报错。

---

### Phase 1 — 纯逻辑底座（约 1 天）

**对应模块：** `types.py`、`budget.py`、`tools.py`

- [x] 定义 `Message` / `ToolSpec` / `ToolResult` / `RunConfig` / `RunResult` / `StepLog`
- [x] 实现 `BudgetGuard`：`start()` / `on_step()` / `on_tool_call()` / `should_stop()`
- [x] 实现 `ToolRegistry`：注册、按角色过滤、`to_openai_tools()`、`execute(name, args)`
- [x] 单测：预算在 `max_steps` / 超时后必须停止

**完成标准：** 不依赖网络的单测全部通过。

---

### Phase 2 — Prompt / Context / Skills（约 1 天）

**对应模块：** `prompt.py`、`context.py`、`skills.py` + `agents/`、`skills/`

- [x] 加载 `agents/*.yaml` 角色定义
- [x] `PromptBuilder`：拼 system（角色 + 约束 + 已加载 skill 摘要）
- [x] `SkillLoader`：扫描 `skills/*/SKILL.md`，解析名称与说明
- [x] `ContextManager`：追加消息、按 `max_messages` / `max_chars` 裁剪
- [x] 溢出策略（MVP）：对旧消息做一次摘要（可先 stub，再用 GLM 真摘要）
- [x] 示例：`agents/researcher.yaml`、`skills/echo/SKILL.md`

**完成标准：** 给定角色 + skill，能产出稳定 system prompt；上下文超限会被压缩/截断。

---

### Phase 3 — GLM Provider + ReAct Loop（约 1–1.5 天）

**对应模块：** `provider_glm.py`、`loop.py`、`runtime.py`

- [x] `GLMProvider.chat(messages, tools, model)` → 统一解析 `content` / `tool_calls`
- [x] `AgentLoop.run()`：
  - 检查 Budget
  - 调模型
  - 有 `tool_calls` → 执行 → append tool 消息 → continue
  - 无 `tool_calls` → 返回最终答案
  - Budget 触发 → 带 `stop_reason` 返回
- [x] `AgentRuntime` 组装 role / tools / skills / provider，对外暴露 `run()`
- [x] 步骤日志：`step` / `elapsed_ms` / `tool_or_text` / `tokens_est`

**完成标准：** Mock provider 下整条 ReAct 环可跑通；真 Key 下能完成一次带工具的对话。

---

### Phase 4 — 内置工具 + CLI（约 0.5–1 天）

**对应模块：** `tools_builtin/filesystem.py`、`examples/cli_chat.py`

- [x] `list_dir` / `read_file`（限制在 workspace 根目录内，防路径穿越）
- [x] `list_skills` / `load_skill`（把 skill 正文注入上下文）
- [x] CLI：读环境变量 → 加载角色 → REPL 输入 → 打印最终答案与 step 日志

**完成标准：** 本地命令行可让 Agent 列目录、读文件、加载 skill。

---

### Phase 5 — 测试与文档收尾（约 0.5 天）

- [x] `tests/test_budget.py`
- [x] `tests/test_context.py`
- [x] `tests/test_loop_mock.py`（无网络）
- [x] README：安装、配置 Key、运行 CLI、目录说明
- [x] （可选）把本实现计划链接进 README

**完成标准：** CI/本地 `pytest` 绿；新人按 README 能跑通。

---

## 6. 建议实现顺序（严格按依赖）

```text
1. types + budget + tools
2. skills + prompt + context
3. provider_glm
4. loop + runtime
5. builtin tools + example agent/skill + CLI
6. tests + README
```

---

## 7. 验证计划

| 类型 | 场景 | 期望 |
|------|------|------|
| 单元 | Budget `max_steps=2` | 第 3 步前停止，`stop_reason=max_steps` |
| 单元 | Context 超 `max_chars` | 旧消息被截断或摘要 |
| 单元 | Mock 连续 tool_calls | Loop 正确追加 observation 并结束 |
| 集成 | 真 GLM Key + CLI | Agent 能 `load_skill` 并 `read_file` |
| 安全 | 密钥 | 仅环境变量；仓库无明文 Key |

---

## 8. 风险与缓解

| 风险 | 缓解 |
|------|------|
| GLM tool_calls 格式不稳定 | Provider 层做容错解析；失败时把原始内容回灌给模型重试 1 次 |
| Token 估算不准 | MVP 用 `chars/4`；后续再接官方 tokenizer |
| Skill 执行不安全 | MVP 只加载 Markdown 说明，不执行任意脚本 |
| 循环空转烧钱 | BudgetGuard 强制上限 + CLI 打印每步耗时/调用 |

---

## 9. 里程碑验收清单（Definition of Done）

MVP 完成需同时满足：

1. 可通过角色 YAML 定义 Agent
2. ReAct 循环可调工具并写回上下文
3. 可发现并 `load_skill`
4. Budget 能按步数/时间停
5. Context 超限可压缩/截断
6. CLI 示例可跑
7. Mock 单测通过；真 Key 手工验证通过一次

---

## 10. 后续 Phase 2+（本计划不实施，仅占位）

- `finish` 显式结束工具
- 计划器（plan-then-act）可选模式
- Claude / OpenAI 多 Provider
- 人机审批（敏感工具确认）
- 并行 tool 调用
- JSONL run 持久化与回放

---

## 11. 文档索引约定

本仓库设计/实现文档统一放在 **`docs/`**：

| 文件 | 用途 |
|------|------|
| `docs/implementation-plan.md` | 实现计划（本文件） |

后续可按需追加，例如：

- `docs/architecture.md` — 架构细节
- `docs/api.md` — 运行时 API 说明
- `docs/skills-spec.md` — Skill 编写规范
