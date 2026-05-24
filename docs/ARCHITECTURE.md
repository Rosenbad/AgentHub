# AgentHub 架构与工作流全景文档

> 本文档全面描述 AgentHub 的系统架构、工作流程、数据流、模块交互与设计决策。

---

## 目录

1. [系统总览](#1-系统总览)
2. [后端架构](#2-后端架构)
3. [Agent 系统](#3-agent-系统)
4. [聊天工作流](#4-聊天工作流)
5. [DAG 工作流引擎](#5-dag-工作流引擎)
6. [多 Agent 协商系统](#6-多-agent-协商系统)
7. [开发流水线系统](#7-开发流水线系统)
8. [代码审查系统](#8-代码审查系统)
9. [沙箱与部署系统](#9-沙箱与部署系统)
10. [知识管理系统](#10-知识管理系统)
11. [分层记忆系统](#11-分层记忆系统)
12. [审计系统](#12-审计系统)
13. [Agent 市场](#13-agent-市场)
14. [LLM 适配器层](#14-llm-适配器层)
15. [配置与安全](#15-配置与安全)
16. [前端架构](#16-前端架构)
17. [数据库模型](#17-数据库模型)
18. [关键设计决策](#18-关键设计决策)

---

## 1. 系统总览

AgentHub 是一个 AI Agent 工作流引擎，核心能力是将多个 AI Agent 组合成可编排的工作流。

### 1.1 技术栈

| 层次 | 技术 |
|------|------|
| 后端框架 | Python 3.7+ / FastAPI |
| ORM | SQLAlchemy (Async) + aiosqlite |
| 数据库 | SQLite (可迁移 PostgreSQL) |
| LLM 调用 | httpx + OpenAI 兼容协议 |
| 前端框架 | Vue 3.5 + TypeScript 6.0 |
| 状态管理 | Pinia 3.0 |
| DAG 可视化 | Vue Flow 1.48 |
| UI 组件 | Element Plus 2.14 |
| 构建工具 | Vite 8.0 |

### 1.2 核心架构模式

```
┌─────────────────────────────────────────────────────────────┐
│                      前端 (Vue 3 + TS)                        │
│  ChatView / WorkflowEditor / DeployWorkbench / SettingsView   │
│              ↕ Axios + SSE                                    │
├─────────────────────────────────────────────────────────────┤
│                    后端 API 层 (FastAPI)                       │
│  14 个路由模块 · 70+ 端点 · 中间件 (认证/限流/CORS)             │
│              ↕                                                │
├─────────────────────────────────────────────────────────────┤
│                    业务逻辑层                                  │
│  Agent 系统 · DAG 调度器 · 协商协议 · 流水线 · 审查 · 审计       │
│              ↕                                                │
├─────────────────────────────────────────────────────────────┤
│                    基础设施层                                  │
│  LLM 适配器 · 数据库 · 知识库 · 记忆系统 · 沙箱 · 事件总线      │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 后端架构

### 2.1 应用入口 (`app/main.py`)

FastAPI 应用通过 `lifespan` 管理生命周期：

```
启动:
  1. 创建数据库表 (Base.metadata.create_all)
  2. 初始化 AgentStats 记录 (为每个 Agent 类型创建统计行)
  3. 注册中间件: RateLimitMiddleware → ApiKeyMiddleware → CORS
  4. 挂载 14 个路由模块

请求处理:
  CORS → RateLimit → ApiKeyAuth → Router → Agent/DB
```

### 2.2 路由模块总览

| 路由 | 前缀 | 端点数 | 职责 |
|------|------|--------|------|
| `workflows` | `/api/workflows` | 6 | 工作流 CRUD + AI 生成 |
| `runs` | `/api/workflows` | 5 | 工作流执行与状态查询 |
| `agents` | `/api/agents` | 5 | Agent 列表/详情/统计/测试 |
| `chat` | `/api/chat` | 10 | 多 Agent 聊天会话管理 |
| `review` | `/api/review` | 7 | 代码审查与自动修复 |
| `marketplace` | `/api/marketplace` | 12+ | Agent/工作流模板市场 |
| `sandbox` | `/api/sandbox` | 8 | 代码沙箱执行 |
| `knowledge` | `/api/knowledge` | 10 | 知识库管理与检索 |
| `memory` | `/api/memory` | 14 | 分层记忆与跨会话知识 |
| `pipeline` | `/api/pipeline` | 13 | 开发流水线控制 |
| `negotiation` | `/api/negotiation` | 7 | 多 Agent 协商 |
| `audit` | `/api/audit` | 15+ | 审计记录与报告 |
| `settings` | `/api/settings` | 10+ | 模型服务/绑定/外部 Agent |
| `preview` | `/api/preview` | 2 | 静态预览文件服务 |
| `health` | `/health` | 2 | 健康检查 |

### 2.3 中间件链

```
请求 → CORS Middleware
     → RateLimitMiddleware (滑动窗口, 按路径分级限流)
     → ApiKeyMiddleware (SHA-256 / 文件 / 明文三种认证)
     → Router Handler
```

**速率限制策略**:
- 全局: 100 次/60 秒
- 聊天: 30 次/60 秒
- 流式: 20 次/60 秒
- 客户端识别: API Key > IP 地址

**认证策略**:
- `API_KEY_HASH`: SHA-256 哈希比对 (最安全)
- `API_KEY_FILE`: 从文件读取密钥列表
- `API_KEY`: 明文密钥 (仅开发环境)
- 失败延迟 300ms 防暴力破解

### 2.4 事件系统 (`app/events.py`)

`RunEventManager` 提供基于 SSE 的实时事件推送：

```
subscribe(run_id) → 建立 EventSource 连接
publish(run_id, event) → 推送给所有订阅者
publish_node_start/done/error → 节点执行事件
publish_run_done → 工作流完成事件
cleanup(run_id) → 清理订阅
```

### 2.5 统计系统 (`app/stats.py`)

`record_agent_call()` 异步记录每次 Agent 调用:
- 调用次数、成功/失败数
- 总耗时、平均耗时
- Token 用量 (prompt + completion)
- 最后调用时间

---

## 3. Agent 系统

### 3.1 架构

```
AgentRegistry (注册表)
  ├── @register 装饰器自动注册
  ├── get(type) / list_types() / create(type)
  ├── find_by_capability(cap) / match_for_task(description)
  │
  ├── BaseAgent (抽象基类)
  │     ├── execute(node_id, config, input_data) → dict  [抽象]
  │     ├── chat(message, history) → str                 [可选]
  │     └── chat_stream(message, history) → AsyncGen     [可选]
  │
  └── 13 个具体 Agent 实现
```

### 3.2 Agent 类型清单

| Agent | 类型名 | 能力标签 | 用途 |
|-------|--------|----------|------|
| LLMAgent | `llm` | chat, general, reasoning, writing, qa | 通用 LLM 对话 |
| CodeAgent | `code` | code_generation, debugging, frontend, backend, python, javascript | 代码生成与修改 |
| SearchAgent | `search` | search, web, information_retrieval | 网络搜索 (Bing/DDG/Tavily) |
| ResearchAgent | `research` | research, analysis, report, synthesis | 深度研究与报告 |
| ContentWriterAgent | `contentwriter` | writing, content, blog, marketing | 内容创作 |
| DataAnalysisAgent | `dataanalysis` | data, analysis, visualization, statistics | 数据分析 |
| TranslatorAgent | `translator` | translate, localization, i18n | 翻译 |
| SummarizerAgent | `summarizer` | summary, extraction, condensation | 文本摘要 |
| OrchestratorAgent | `orchestrator` | (编排) | 任务分解与编排 |
| PreviewAgent | `preview` | (预览) | HTML 预览生成 |
| DeployAgent | `deploy` | (部署) | 静态/脚本部署 |
| SaveAgent | `save` | (存储) | 文件保存 |
| PrintAgent | `print` | (调试) | 控制台日志 |

### 3.3 能力匹配机制

```python
# 注册表支持三种查询方式
AgentRegistry.list_types()                    # 所有类型名
AgentRegistry.find_by_capability("code")      # 按能力标签查找
AgentRegistry.match_for_task("写一个登录页面")  # 按任务描述匹配
```

每个 Agent 定义 `capabilities` 类列表，`match_for_task()` 通过关键词匹配返回最佳 Agent。

### 3.4 扩展 Agent

```python
from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry

@AgentRegistry.register
class MyAgent(BaseAgent):
    capabilities = ["my_capability"]

    async def execute(self, node_id, config, input_data):
        return {"result": "..."}

    async def chat(self, message, history):
        return "response"

    async def chat_stream(self, message, history):
        yield "chunk1"
        yield "chunk2"
```

---

## 4. 聊天工作流

### 4.1 消息流

```
用户输入 → POST /api/chat/sessions/{id}/messages/stream
  │
  ├── 解析 @mention → 确定目标 Agent
  ├── 注入知识上下文 (Knowledge Retriever)
  ├── 解析 Agent 配置 (Config Resolver)
  │
  ├── 单 Agent 模式:
  │     Agent.chat_stream(message, history) → SSE events
  │
  └── 多 Agent 模式:
        对每个 Agent 并行调用 chat_stream
        每个 Agent 独立 SSE 流 → 前端合并显示
```

### 4.2 Agent 解析优先级

```
1. 显式指定 agent_type 参数
2. @mention 解析 (从消息中提取 @agent 标记)
3. 默认: 使用会话配置的所有 Agent
```

### 4.3 SSE 流式协议

```
event: agent_start
data: {"agent_type": "code", "message_id": "..."}

event: agent_delta
data: {"agent_type": "code", "content": "部分文本..."}

event: agent_end
data: {"agent_type": "code", "message_id": "...", "total_tokens": 150}

event: error
data: {"error": "Agent execution failed"}
```

### 4.4 会话共享

```
POST /api/chat/sessions/{id}/share → 生成 ShareToken (DB 存储)
GET  /api/chat/shared/{token}      → 只读访问会话内容
```

---

## 5. DAG 工作流引擎

### 5.1 DAG 定义

工作流以 JSON 格式定义:

```json
{
  "nodes": [
    {"id": "n1", "type": "search", "config": {"query": "..."}},
    {"id": "n2", "type": "code", "config": {}},
    {"id": "n3", "type": "save", "config": {"filename": "output.txt"}}
  ],
  "edges": [
    {"source": "n1", "target": "n2"},
    {"source": "n2", "target": "n3"}
  ]
}
```

### 5.2 验证流程

```
validate_dag(nodes, edges)
  ├── 边引用验证: 每条边的 source/target 必须存在于 nodes 中
  ├── 环检测: Kahn 拓扑排序算法, 剩余节点数 ≠ 总节点数 → CycleError
  ├── 孤立节点检测: 无边连接的非单节点图 → DisconnectedNodeError
  └── Agent 类型验证: 每个 node.type 必须在 AgentRegistry 中注册
```

### 5.3 执行流程

```
execute_workflow(workflow, run_id, db)
  │
  ├── 1. schedule(nodes, edges) → levels = [[n1], [n2, n3], [n4]]
  │     拓扑排序, 同层节点可并行
  │
  ├── 2. 逐层执行:
  │     for level in levels:
  │       results = await asyncio.gather(
  │         execute_node(node, upstream_outputs)
  │         for node in level
  │       )
  │
  ├── 3. 数据传递:
  │     upstream_outputs = {}
  │     for edge in edges:
  │       upstream_outputs[edge.target] = {
  │         edge.source: results[edge.source]
  │       }
  │
  ├── 4. 事件推送:
  │     RunEventManager.publish_node_start/done/error(run_id, ...)
  │
  └── 5. 状态更新:
        WorkflowRun.status = completed / failed
```

### 5.4 AI 辅助生成

```
POST /api/workflows/generate
  │
  ├── 构建 System Prompt (包含所有可用 Agent 类型)
  ├── 调用 LLM 生成 DAG JSON
  ├── _parse_llm_response() 提取 JSON
  ├── _normalize_dag() 标准化节点/边
  ├── _validate_dag_structure() 验证
  └── 返回 Workflow 对象
```

---

## 6. 多 Agent 协商系统

### 6.1 协商策略

| 策略 | 枚举值 | 流程 |
|------|--------|------|
| **Best of N** | `BEST_OF_N` | 所有 Agent 独立生成方案 → 评分 → 选最高分 |
| **Merge** | `MERGE` | 所有 Agent 生成方案 → 检测冲突 → LLM 合并最优部分 |
| **Debate** | `DEBATE` | 多轮辩论, 每轮 Agent 评审其他方案并改进自己的方案 |
| **Chain** | `CHAIN` | 链式处理, 每个 Agent 在前一个 Agent 的输出基础上改进 |

### 6.2 协商流程

```
POST /api/negotiation/negotiate/stream (SSE)
  │
  ├── 1. 解析请求 (task, agent_types, strategy, max_rounds)
  │
  ├── 2. _collect_proposals():
  │     ├── 电路熔断检查 (CircuitBreaker.is_available)
  │     ├── asyncio.gather 并行执行所有 Agent (300s 超时)
  │     ├── 每个 Agent 调用 _default_execute():
  │     │     ├── 创建 LLM 适配器
  │     │     ├── 构建任务 Prompt
  │     │     ├── 重试逻辑 (max_retries=2, 指数退避)
  │     │     └── 返回 AgentProposal
  │     └── 推送 agent_content SSE 事件 (实时输出)
  │
  ├── 3. 策略执行:
  │     ├── BEST_OF_N → _score_proposals() → 选最高分
  │     ├── MERGE → _detect_conflicts() → _merge_proposals()
  │     ├── DEBATE → 多轮 _debate() (带对话历史)
  │     └── CHAIN → _chain() (链式传递 + 执行)
  │
  ├── 4. _score_proposals():
  │     ├── 使用 PROPOSAL_SCORING_PROMPT
  │     ├── 评估维度: correctness, completeness, quality, efficiency
  │     ├── 解析评分 → 计算 overall 加权平均
  │     └── 失败时标记 _score_failed
  │
  └── 5. 返回 NegotiationResult:
        ├── proposals: List[AgentProposal] (含评分)
        ├── winner: AgentProposal (最高分)
        ├── strategy: NegotiationStrategy
        └── 推送 complete SSE 事件
```

### 6.3 电路熔断器

```
CircuitBreaker (全局单例)
  状态: CLOSED → OPEN → HALF_OPEN → CLOSED
  │
  ├── CLOSED (正常): 允许请求
  │     连续失败 ≥ 3 次 → 切换到 OPEN
  │
  ├── OPEN (熔断): 拒绝请求
  │     等待 60 秒 → 切换到 HALF_OPEN
  │
  └── HALF_OPEN (试探): 允许一个请求
        成功 → CLOSED
        失败 → OPEN
```

### 6.4 任务类型预设

```python
TASK_TYPE_PRESETS = {
    "frontend":  {"default_agents": ["code", "llm"], "description": "前端开发"},
    "backend":   {"default_agents": ["code", "llm"], "description": "后端开发"},
    "fullstack": {"default_agents": ["code", "llm", "search"], "description": "全栈开发"},
    "research":  {"default_agents": ["research", "search", "llm"], "description": "研究分析"},
    "content":   {"default_agents": ["contentwriter", "llm"], "description": "内容创作"},
    "data":      {"default_agents": ["dataanalysis", "llm"], "description": "数据分析"},
    "translate": {"default_agents": ["translator", "llm"], "description": "翻译"},
    "deploy":    {"default_agents": ["code", "deploy", "llm"], "description": "部署"},
}
```

### 6.5 配置解析优先级

```
resolve_agent_config(agent_type, db, override_cfg):
  1. override_cfg (显式覆盖)
  2. AgentModelBinding (DB 中的 Agent-模型绑定)
  3. ModelService (带 API Key 的模型服务)
  4. 第一个 ModelService
  5. 全局默认 (settings.llm_base_url/llm_model)
```

---

## 7. 开发流水线系统

### 7.1 流水线模式

| 模式 | 枚举值 | 阶段数 | 适用场景 |
|------|--------|--------|----------|
| **Flash** | `FLASH` | 3 | 快速原型 (Analyze → Execute → Deliver) |
| **Standard** | `STANDARD` | 5 | 常规开发 (Analyze → Plan → Execute → Test → Deliver) |
| **Enterprise** | `ENTERPRISE` | 7 | 企业级 (Analyze → Plan → Design → Execute → Test → Review → Deliver) |

### 7.2 阶段定义

```
PipelineStage:
  ANALYZE  → 需求分析, 关键词: 分析, 需求, 调研
  PLAN     → 方案规划, 关键词: 计划, 方案, 设计
  DESIGN   → 架构设计, 关键词: 架构, 数据库, API
  EXECUTE  → 代码实现, 关键词: 编码, 实现, 开发
  TEST     → 测试验证, 关键词: 测试, 用例, 覆盖
  REVIEW   → 代码审查, 关键词: 审查, review, 检查
  DELIVER  → 交付部署, 关键词: 部署, 交付, 上线
```

### 7.3 流水线执行流程

```
POST /api/pipeline/start
  │
  ├── detect_complexity(task) → PipelineMode (FLASH/STANDARD/ENTERPRISE)
  ├── get_stages_for_mode(mode) → [StageDefinition, ...]
  │
  ├── OrchestratorAgent.execute_pipeline():
  │     for stage in stages:
  │       ├── decompose_task() → SubTask[]
  │       ├── dispatch_subtask() → Agent 执行
  │       ├── score_output() → QualityGate 评分
  │       ├── retry_or_escalate() → 低于阈值则重试或升级
  │       ├── human_review (如需要) → 等待人工审核
  │       ├── save_checkpoint() → 保存检查点
  │       └── SSE 推送 stage_update 事件
  │
  └── synthesize_results() → 最终输出
```

### 7.4 质量门控

```
QualityGate:
  每个子任务完成后评分 (0-10)
  ├── score ≥ 8: 通过, 继续下一阶段
  ├── 5 ≤ score < 8: 重试 (最多 3 次)
  └── score < 5: 升级 (通知人工介入)
```

### 7.5 调试模式

```
POST /api/pipeline/{id}/debug/start → 进入调试模式
POST /api/pipeline/{id}/breakpoint  → 设置断点
POST /api/pipeline/{id}/step        → 单步执行
POST /api/pipeline/{id}/continue    → 继续执行到下一断点
GET  /api/pipeline/{id}/variables   → 查看当前变量
```

---

## 8. 代码审查系统

### 8.1 审查器架构

```
ReviewPipeline (编排器)
  ├── SecurityReviewer    → 安全漏洞 (SQL注入, XSS, CSRF, RCE, ...)
  ├── PerformanceReviewer → 性能问题 (N+1查询, 内存泄漏, 阻塞操作, ...)
  ├── StyleReviewer       → 代码风格 (命名规范, 函数长度, 复杂度, ...)
  └── TestCoverageReviewer → 测试覆盖 (缺失测试, 边界用例, Mock滥用, ...)
```

### 8.2 审查模式

| 模式 | 别名 | 包含审查器 |
|------|------|-----------|
| `security` | `quick` | SecurityReviewer |
| `performance` | - | PerformanceReviewer |
| `style` | - | StyleReviewer |
| `coverage` | - | TestCoverageReviewer |
| `critical` | - | Security + Performance |
| `full` | `all` | 全部 |

### 8.3 问题严重等级

```
SeverityLevel:
  CRITICAL (1) → -25分, 红色, 必须修复
  HIGH     (2) → -15分, 橙色, 强烈建议修复
  MEDIUM   (3) → -5分,  黄色, 建议修复
  LOW      (4) → -2分,  蓝色, 可选修复
  INFO     (5) → 0分,   灰色, 仅供参考
```

### 8.4 审查流程

```
POST /api/review/analyze
  │
  ├── 选择审查模式 → 确定审查器列表
  ├── 并行执行审查器 (asyncio.to_thread):
  │     for reviewer in reviewers:
  │       result = reviewer.review(code, language)
  │       # 内部: _scan() → 模式匹配 + LLM 分析
  │
  ├── 汇总 FullReviewResult:
  │     ├── 合并所有问题
  │     ├── calculate_scores() (扣分制, 满分 100)
  │     └── generate_summary()
  │
  └── 持久化: CodeReview + ReviewIssue 记录
```

### 8.5 自动修复

```
POST /api/review/auto-fix
  │
  ├── AutoFixer.fix_issues():
  │     ├── _build_fix_prompt() → 构建修复提示
  │     ├── 调用 LLM 生成修复代码
  │     ├── _simulate_fix() → Mock 模式 (无 LLM)
  │     └── 返回 FixResult
  │
  └── 持久化: ReviewFix 记录
```

### 8.6 安全审查详情

SecurityReviewer 检测的漏洞类型:
- SQL 注入 (CWE-89)
- XSS (CWE-79)
- CSRF (CWE-352)
- 认证绕过 (CWE-287)
- 敏感数据暴露 (CWE-200)
- IDOR (CWE-639)
- SSRF (CWE-918)
- RCE (CWE-78)
- 路径遍历 (CWE-22)
- 不安全反序列化 (CWE-502)
- 弱加密 (CWE-327)

每种漏洞有对应的正则模式集, 支持 Python/JavaScript/Java/PHP 语言。

---

## 9. 沙箱与部署系统

### 9.1 沙箱架构

```
SandboxConfig
  ├── PermissionLevel: READ_ONLY / PROJECT_WRITE / FULL_FS
  ├── RiskLevel: LOW / MEDIUM / HIGH / CRITICAL
  └── Agent 权限映射 (AGENT_PERMISSION_MAP)

OperationAnalyzer
  ├── 分析代码操作风险
  ├── 生成 OperationPreview (操作预览卡)
  └── 返回 AnalysisResult

DockerExecutor / LocalExecutor
  ├── Docker: 容器化隔离执行
  └── Local: 本地进程执行 (需 allow_local_execution=true)
```

### 9.2 执行流程

```
POST /api/sandbox/execute/stream (SSE)
  │
  ├── analyzeOperations(code, language) → 风险分析
  ├── generatePreviewCard(operations) → 预览卡
  ├── 用户确认操作
  │
  ├── create_executor():
  │     Docker 可用 → DockerExecutor
  │     Docker 不可用 → LocalExecutor (需权限)
  │
  ├── executor.execute(code, language, options):
  │     ├── Docker: 创建容器 → 挂载代码 → 执行 → 收集输出 → 销毁容器
  │     └── Local: asyncio.create_subprocess_exec → 收集 stdout/stderr
  │
  └── 返回 ExecutionResult (status, output, error, duration)
```

### 9.3 部署系统

DeployAgent 支持:
- **静态部署**: HTML 文件复制到 DEPLOY_ROOT
- **脚本部署**: 执行部署脚本

部署元数据 (`last_extra_meta`) 包含:
- deploy_url: 访问地址
- deploy_type: static/script
- file_count: 文件数量
- total_size: 总大小

---

## 10. 知识管理系统

### 10.1 知识获取

```
ProjectScanner.scan_project(path)
  ├── 扫描目录结构
  ├── 解析依赖文件 (package.json, requirements.txt, ...)
  ├── 识别代码模式 (框架, 架构类型)
  └── 返回 ProjectContext

POST /api/knowledge/upload
  ├── 读取文档内容
  ├── chunk_text() / chunk_code() → TextChunk[]
  └── 存储到 ProjectKnowledge 表
```

### 10.2 知识检索

```
KnowledgeRetriever (BM25 检索)
  ├── 建立 BM25 索引
  ├── 查询 → 返回 RetrievedChunk[] (含相关度分数)
  └── 支持按 category/tag 过滤

混合检索 (BM25 + Embedding)
  ├── BM25 文本匹配
  ├── Embedding 向量相似度 (cosine_similarity)
  └── 加权合并结果
```

### 10.3 知识注入

```
ContextInjector.inject(agent_type, task_description)
  ├── 检索相关知识
  ├── 按相关度排序
  ├── 构建注入上下文
  ├── 记录注入日志 (ContextInjectionLog)
  └── 返回 InjectionResult
```

### 10.4 Embedding 支持

```python
get_embedding(text) → List[float]        # 单条文本
get_embeddings_batch(texts) → List[Vec]  # 批量
cosine_similarity(a, b) → float          # 相似度
```

---

## 11. 分层记忆系统

### 11.1 三层架构

```
┌─────────────────────────────────────────┐
│  Layer 1: Identity Memory (身份记忆)      │
│  Agent 角色、系统提示、用户偏好             │
│  → MemoryIdentity 表                     │
├─────────────────────────────────────────┤
│  Layer 2: Key Facts (关键事实)            │
│  重要信息键值对, 带重要度评分               │
│  → MemoryKeyFact 表                      │
├─────────────────────────────────────────┤
│  Layer 3: History (对话历史)              │
│  完整对话 → 压缩摘要                      │
│  → MemorySummary 表                      │
└─────────────────────────────────────────┘
```

### 11.2 记忆服务

```
MemoryService
  ├── get_layered_context(session_id) → LayeredContext
  │     ├── identity: Agent 角色与偏好
  │     ├── facts: 关键事实列表
  │     └── history: 压缩后的对话历史
  │
  ├── extract_facts(session_id) → 从对话中自动提取关键事实
  ├── compress_history(session_id) → 压缩长对话为摘要
  └── add_fact(session_id, key, value, importance) → 添加事实
```

### 11.3 跨会话记忆

```
CrossSessionMemory
  ├── store(project_path, knowledge_type, content) → 存储知识
  ├── retrieve(project_path, query) → RetrievedKnowledge[] → 检索
  ├── feedback(id, relevance) → 反馈相关度
  └── stats(project_path) → 统计信息

特点:
  - 基于 feature_hash 去重
  - relevance_score 相关度评分
  - use_count 使用次数追踪
  - 支持跨项目知识共享
```

### 11.4 上下文压缩

```
ContextCompressor
  ├── 输入: 历史消息列表
  ├── 分块: MessageChunk[]
  ├── 压缩: 每块生成摘要
  ├── 合并: 生成最终 CompressedContext
  └── 输出: 压缩后的上下文 + token 用量
```

---

## 12. 审计系统

### 12.1 审计记录

```
DecisionRecord     → 决策记录 (类型, 触发输入, 推理过程, 选项, 置信度)
ExecutionArtifact  → 执行产物 (代码, 文档, 配置等)
DecisionEvent      → 决策事件 (时间线中的事件点)
AuditReport        → 审计报告 (汇总统计)
SessionReplay      → 会话回放 (完整对话录制)
```

### 12.2 审计流程

```
记录阶段:
  Agent 决策 → AuditService.record_decision()
  产物生成 → AuditService.record_artifact()
  事件发生 → AuditService.record_event()

查询阶段:
  GET /api/audit/session/{id}           → 审计概览
  GET /api/audit/session/{id}/timeline  → 执行时间线
  GET /api/audit/session/{id}/decisions → 决策列表

报告生成:
  POST /api/audit/session/{id}/generate-report
    → ReportGenerator.generate_report()
    → 包含: 目标, 结果, 决策, 产物, 时间线, 问题, 建议

会话回放:
  POST /api/audit/session/{id}/save-replay → 录制
  GET  /api/audit/session/{id}/replay      → 回放数据
  GET  /api/audit/replay/{id}/export       → 导出
```

---

## 13. Agent 市场

### 13.1 模板类型

```
AgentTemplate     → Agent 模板 (系统提示, 配置, 能力标签)
WorkflowTemplate  → 工作流模板 (Agent 组合, DAG 定义, 参数)
TemplateRating    → 模板评分 (1-5 星 + 评论)
```

### 13.2 功能

- CRUD 操作 (创建/读取/更新/删除)
- 导入/导出 (JSON 格式)
- 分享链接 (带过期时间)
- 使用统计 (use_count)
- 评分系统 (rating + rating_count)
- 内置模板 (is_builtin)
- 公开/私有 (is_public)

---

## 14. LLM 适配器层

### 14.1 适配器架构

```
BaseAdapter (ABC)
  ├── _get_client() → httpx.AsyncClient (SSL 容错)
  ├── _retry_request() → 指数退避 + 抖动
  ├── health_check() → 健康检查
  ├── chat() → 非流式调用       [抽象]
  └── chat_stream() → 流式调用   [抽象]
  │
  ├── OllamaAdapter      → /api/chat
  ├── OpenAICompatible   → /v1/chat/completions
  ├── AnthropicAdapter   → /v1/messages
  │
  └── CLIAdapter (子进程)
        ├── ClaudeCodeAdapter → claude -p "..."
        └── CodexAdapter      → codex --prompt "..."
```

### 14.2 工厂模式

```python
create_adapter(config):
  # 1. 显式 service_type
  if service_type == "ollama": return OllamaAdapter(...)
  if service_type == "openai_compatible": return OpenAICompatibleAdapter(...)
  if service_type == "anthropic": return AnthropicAdapter(...)

  # 2. 自动检测
  if "localhost:11434" in base_url: return OllamaAdapter(...)
  if "anthropic" in base_url: return AnthropicAdapter(...)
  return OpenAICompatibleAdapter(...)

create_adapter_from_db(agent_type, db):
  # 从 DB 加载 AgentModelBinding → 创建适配器
```

### 14.3 Token 追踪

每个适配器记录:
- `last_prompt_tokens`: 输入 Token 数
- `last_completion_tokens`: 输出 Token 数
- `last_total_tokens`: 总 Token 数

用于统计系统和成本追踪。

### 14.4 SSL 容错

```
_get_client() SSL 策略:
  1. 尝试 certifi 证书包
  2. 回退到系统 CA
  3. 最终跳过验证 (开发环境)
```

---

## 15. 配置与安全

### 15.1 配置系统 (`app/config.py`)

基于 `pydantic-settings`, 从环境变量 / `.env` 文件加载:

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `llm_base_url` | `http://localhost:11434` | LLM 服务地址 |
| `llm_model` | `qwen3.5:9b` | 默认模型 |
| `llm_api_key` | `""` | API Key |
| `search_engine` | `auto` | 搜索引擎 (auto/bing/ddg/tavily) |
| `api_key` / `api_key_hash` | - | API 认证 |
| `allow_origins` | `*` | CORS 源 |
| `rate_limit_enabled` | `True` | 速率限制 |
| `db_path` | `agenthub.db` | 数据库路径 |
| `server_host:port` | `127.0.0.1:8088` | 服务地址 |
| `log_level` | `INFO` | 日志级别 |

### 15.2 安全特性

| 特性 | 实现 |
|------|------|
| API Key 认证 | SHA-256 / 文件 / 明文 |
| 速率限制 | 滑动窗口, 按路径分级 |
| CORS | 可配置源 |
| 暴力破解防护 | 认证失败延迟 300ms |
| 沙箱隔离 | Docker 容器 |
| 代码风险分析 | OperationAnalyzer |
| CLI 路径验证 | `_validate_cli_path()` 安全检查 |

---

## 16. 前端架构

### 16.1 路由

| 路径 | 组件 | 功能 |
|------|------|------|
| `/` | → `/chat` | 重定向 |
| `/chat` | ChatView | 多 Agent 聊天 |
| `/agents` | AgentsView | Agent 管理 |
| `/workflows` | WorkflowList | 工作流列表 |
| `/workflows/new` | WorkflowEditor | 新建工作流 |
| `/workflows/:id/edit` | WorkflowEditor | 编辑工作流 |
| `/workflows/:id/runs` | WorkflowRuns | 执行历史 |
| `/runs/:runId` | RunDetail | 执行详情 |
| `/deploy` | DeployWorkbench | 部署工作台 |
| `/settings` | SettingsView | 系统设置 |
| `/shared/chat/:token` | SharedChatView | 分享的对话 |

### 16.2 状态管理 (Pinia Stores)

```
useChatStore
  ├── sessions, currentSession, messages
  ├── agents, loading, sending, streamingIds
  ├── currentPipeline, pipelineLoading
  └── Actions: sendMessageStream(), abortStreaming(), startPipelineExecution()

useWorkflowStore
  ├── workflows, currentWorkflow, runs, currentRun
  ├── agents, nodeStates, loading, running
  └── Actions: executeWorkflow(), loadRunDetail()

useWorkflowEditorStore
  ├── nodes, edges, selectedNodeId
  ├── undoStack, redoStack, debugMode
  └── Actions: addNode(), addEdge(), undo(), redo(), toDag()

useWorkPanelStore
  ├── active, visible, diffData, previewData
  ├── negotiationLive, negotiationDiff
  └── Actions: openDiff(), openNegotiation(), selectProposalWinner()

useSettingsStore
  ├── orchestrator, pipelineConfig, tools, sandbox
  ├── agentApiConfigs, managedAgents, globalSkillTags
  └── 持久化到 localStorage
```

### 16.3 关键组件

| 组件 | 功能 |
|------|------|
| `DagEditor` | Vue Flow DAG 可视化编辑器 |
| `DiffPanel` | 代码 Diff 查看 + 协商方案对比 |
| `NegotiationPanel` | 协商配置面板 (策略/Agent/轮次) |
| `NegotiationPreview` | 协商实时输出预览 |
| `PipelineProgress` | 流水线进度卡 |
| `ReviewPanel` | 代码审查面板 |
| `MonacoEditor` | Monaco 编辑器封装 |
| `MarketplacePanel` | 模板市场 |
| `KnowledgeBasePanel` | 知识库管理 |
| `MemoryPanel` | 记忆状态面板 |
| `Onboarding` | 新手引导 |

### 16.4 协商 Diff 面板流程

```
协商完成 → DeployWorkbench watcher 检测到 result
  → panel.openNegotiationDiff({ proposals, winner, task, strategy })
  → DiffPanel 显示方案对比:
      ├── 评分表 (正确性/完整性/质量/效率/总分)
      ├── 方案卡片 (可展开/折叠)
      ├── "选用此方案" 按钮
      └── "预览最优方案" 按钮
  → 用户选择方案 → panel.selectProposalWinner()
  → 切换到 Web Preview → iframe 渲染方案输出
```

---

## 17. 数据库模型

### 17.1 模型清单 (26 张表)

| 模块 | 模型 | 表名 |
|------|------|------|
| **工作流** | Workflow | `workflows` |
| | WorkflowRun | `workflow_runs` |
| **聊天** | ChatSession | `chat_sessions` |
| | ChatMessage | `chat_messages` |
| | ShareToken | `share_tokens` |
| **审查** | CodeReview | `code_reviews` |
| | ReviewIssueEntity | `review_issues` |
| | ReviewFix | `review_fixes` |
| **流水线** | Pipeline | `pipelines` |
| | PipelineCheckpoint | `pipeline_checkpoints` |
| **审计** | DecisionRecord | `decision_records` |
| | ExecutionArtifact | `execution_artifacts` |
| | AuditReport | `audit_reports` |
| | SessionReplay | `session_replays` |
| | DecisionEvent | `decision_events` |
| **记忆** | MemoryIdentity | `memory_identity` |
| | MemoryKeyFact | `memory_key_facts` |
| | MemorySummary | `memory_summaries` |
| | MemoryCrossSession | `memory_cross_session` |
| **市场** | AgentTemplate | `agent_templates` |
| | WorkflowTemplate | `workflow_templates` |
| | TemplateRating | `template_ratings` |
| **知识** | ProjectKnowledge | `project_knowledge` |
| | ProjectContextSnapshot | `project_context_snapshot` |
| | ContextInjectionLog | `context_injection_log` |
| **模型服务** | ModelService | `model_services` |
| | AgentModelBinding | `agent_model_bindings` |
| **统计** | AgentStats | `agent_stats` |
| **外部Agent** | ExternalAgent | `external_agents` |

### 17.2 关键关系

```
Workflow 1──N WorkflowRun
ChatSession 1──N ChatMessage
CodeReview 1──N ReviewIssueEntity
CodeReview 1──N ReviewFix
Pipeline 1──N PipelineCheckpoint
Session 1──N DecisionRecord
Session 1──N ExecutionArtifact
ModelService 1──N AgentModelBinding
```

---

## 18. 关键设计决策

### 18.1 异步优先

- 所有 Agent 执行使用 `async/await`
- SQLAlchemy 使用 AsyncSession
- httpx 使用 AsyncClient
- 并行执行使用 `asyncio.gather`

### 18.2 SSE 流式通信

- 聊天消息: 实时流式输出
- 工作流执行: 节点状态推送
- 协商过程: Agent 输出实时推送
- 沙箱执行: 执行输出流

### 18.3 可插拔架构

- Agent 系统: 装饰器注册 + 能力标签
- LLM 适配器: 工厂模式 + 自动检测
- 审查器: 管道模式 + 并行执行
- 搜索引擎: 多引擎自动切换

### 18.4 容错设计

- 电路熔断器: Agent 失败保护
- 重试逻辑: 指数退避 + 抖动
- SSL 容错: 三级回退策略
- Mock 回退: LLM 不可用时使用模拟数据

### 18.5 前后端类型对齐

- 后端 UUID string ↔ 前端 string
- DAG Edge source/target 统一命名
- SSE 事件格式统一
- Pydantic schema ↔ TypeScript interface

---

*文档版本: 2026-05-18*
*项目状态: 全功能可用, 26+ 数据库表, 70+ API 端点, 13 种 Agent*
