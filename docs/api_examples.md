# AgentHub API 使用示例

> 本文档提供各模块 API 的请求/响应示例，帮助开发者快速集成。

---

## 基础信息

- **Base URL**: `http://127.0.0.1:8088`
- **API 前缀**: `/api`
- **认证**: API Key (Header: `X-API-Key` 或 `Authorization: Bearer <key>`)
- **内容类型**: `application/json`
- **SSE 流**: `text/event-stream`

---

## 1. 健康检查

### GET /health

```bash
curl http://127.0.0.1:8088/health
```

**响应**:
```json
{"status": "ok", "service": "AgentHub"}
```

### GET /health/detailed

```bash
curl http://127.0.0.1:8088/health/detailed
```

**响应**:
```json
{
  "status": "ok",
  "database": "connected",
  "docker": "available",
  "agents": ["llm", "code", "search", "research", "contentwriter", "dataanalysis", "translator", "summarizer", "orchestrator", "preview", "deploy", "save", "print"]
}
```

---

## 2. Agent 管理

### GET /api/agents — 列出所有 Agent

```bash
curl http://127.0.0.1:8088/api/agents
```

**响应**:
```json
[
  {
    "type": "llm",
    "name": "LLMAgent",
    "capabilities": ["chat", "general", "reasoning", "writing", "qa"],
    "use_cases": ["通用对话", "问答", "文本生成"],
    "config_schema": {"model": "string", "temperature": "float"}
  },
  {
    "type": "code",
    "name": "CodeAgent",
    "capabilities": ["code_generation", "debugging", "frontend", "backend", "python", "javascript", "html", "css"],
    "use_cases": ["代码生成", "代码修改", "调试"],
    "config_schema": {"language": "string", "framework": "string"}
  }
]
```

### POST /api/agents/{type}/playground — 测试 Agent

```bash
curl -X POST http://127.0.0.1:8088/api/agents/llm/playground \
  -H "Content-Type: application/json" \
  -d '{"prompt": "用 Python 写一个快速排序", "config": {"temperature": 0.7}}'
```

**响应**:
```json
{
  "success": true,
  "response": "以下是 Python 快速排序实现...",
  "duration_ms": 1234,
  "tokens_used": 256
}
```

---

## 3. 聊天

### POST /api/chat/sessions — 创建会话

```bash
curl -X POST http://127.0.0.1:8088/api/chat/sessions \
  -H "Content-Type: application/json" \
  -d '{"title": "代码助手", "mode": "single", "agents": ["code"]}'
```

**响应**:
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "代码助手",
  "mode": "single",
  "agents": ["code"],
  "created_at": "2026-05-18T10:00:00Z"
}
```

### POST /api/chat/sessions/{id}/messages — 发送消息 (非流式)

```bash
curl -X POST http://127.0.0.1:8088/api/chat/sessions/550e8400.../messages \
  -H "Content-Type: application/json" \
  -d '{"content": "写一个 Python 快速排序", "agent_type": "code"}'
```

**响应**:
```json
{
  "id": "msg-001",
  "role": "agent",
  "sender": "code",
  "content": "```python\ndef quicksort(arr):\n    if len(arr) <= 1:\n        return arr\n    pivot = arr[len(arr) // 2]\n    left = [x for x in arr if x < pivot]\n    middle = [x for x in arr if x == pivot]\n    right = [x for x in arr if x > pivot]\n    return quicksort(left) + middle + quicksort(right)\n```",
  "created_at": "2026-05-18T10:01:00Z"
}
```

### POST /api/chat/sessions/{id}/messages/stream — 流式消息 (SSE)

```bash
curl -N http://127.0.0.1:8088/api/chat/sessions/550e8400.../messages/stream \
  -H "Content-Type: application/json" \
  -d '{"content": "解释快速排序的原理", "agent_type": "llm"}'
```

**SSE 事件流**:
```
event: agent_start
data: {"agent_type": "llm", "message_id": "msg-002"}

event: agent_delta
data: {"agent_type": "llm", "content": "快速排序是一种"}

event: agent_delta
data: {"agent_type": "llm", "content": "分治算法..."}

event: agent_end
data: {"agent_type": "llm", "message_id": "msg-002", "total_tokens": 180}
```

### POST /api/chat/sessions/{id}/share — 分享会话

```bash
curl -X POST http://127.0.0.1:8088/api/chat/sessions/550e8400.../share
```

**响应**:
```json
{
  "token": "share_abc123",
  "url": "/shared/chat/share_abc123",
  "expires_at": "2026-05-25T10:00:00Z"
}
```

---

## 4. 工作流

### POST /api/workflows — 创建工作流

```bash
curl -X POST http://127.0.0.1:8088/api/workflows/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "搜索并保存",
    "description": "搜索信息并保存到文件",
    "dag": {
      "nodes": [
        {"id": "search1", "type": "search", "config": {"query": "AI 最新进展"}},
        {"id": "save1", "type": "save", "config": {"filename": "ai_news.txt"}}
      ],
      "edges": [
        {"source": "search1", "target": "save1"}
      ]
    }
  }'
```

**响应**:
```json
{
  "id": "wf-001",
  "name": "搜索并保存",
  "description": "搜索信息并保存到文件",
  "dag": { ... },
  "created_at": "2026-05-18T10:00:00Z"
}
```

### POST /api/workflows/{id}/run — 执行工作流

```bash
curl -X POST http://127.0.0.1:8088/api/workflows/wf-001/run
```

**响应**:
```json
{
  "run_id": "run-001",
  "status": "completed",
  "result": {
    "levels": [["search1"], ["save1"]],
    "node_outputs": {
      "search1": {"status": "ok", "data": "搜索结果..."},
      "save1": {"status": "ok", "data": "已保存到 ai_news.txt"}
    }
  }
}
```

### POST /api/workflows/generate — AI 生成工作流

```bash
curl -X POST http://127.0.0.1:8088/api/workflows/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "创建一个搜索新闻并生成摘要的工作流", "name": "新闻摘要"}'
```

**响应**:
```json
{
  "id": "wf-002",
  "name": "新闻摘要",
  "dag": {
    "nodes": [
      {"id": "n1", "type": "search", "config": {"query": "今日新闻"}},
      {"id": "n2", "type": "summarizer", "config": {"format": "bullet"}},
      {"id": "n3", "type": "save", "config": {"filename": "summary.txt"}}
    ],
    "edges": [
      {"source": "n1", "target": "n2"},
      {"source": "n2", "target": "n3"}
    ]
  }
}
```

---

## 5. 多 Agent 协商

### POST /api/negotiation/negotiate — 运行协商 (非流式)

```bash
curl -X POST http://127.0.0.1:8088/api/negotiation/negotiate \
  -H "Content-Type: application/json" \
  -d '{
    "task": "创建一个响应式登录页面",
    "agent_types": ["code", "llm"],
    "strategy": "best_of_n",
    "max_rounds": 1,
    "max_total_tokens": 5000
  }'
```

**响应**:
```json
{
  "id": "neg-001",
  "strategy": "best_of_n",
  "task": "创建一个响应式登录页面",
  "proposals": [
    {
      "id": "prop-001",
      "agent_type": "code",
      "task": "创建一个响应式登录页面",
      "output": "<!DOCTYPE html>...",
      "score": 8.5,
      "score_details": {"correctness": 9.0, "completeness": 8.0, "quality": 8.5, "efficiency": 8.5}
    },
    {
      "id": "prop-002",
      "agent_type": "llm",
      "task": "创建一个响应式登录页面",
      "output": "<!DOCTYPE html>...",
      "score": 7.2,
      "score_details": {"correctness": 7.5, "completeness": 7.0, "quality": 7.0, "efficiency": 7.0}
    }
  ],
  "winner": { ... },
  "merged_output": null,
  "conflict_files": [],
  "rounds": 1,
  "total_tokens": 3200,
  "duration_ms": 12500.0
}
```

### POST /api/negotiation/negotiate/stream — 流式协商 (SSE)

```bash
curl -N -X POST http://127.0.0.1:8088/api/negotiation/negotiate/stream \
  -H "Content-Type: application/json" \
  -d '{"task": "创建登录页面", "agent_types": ["code", "llm"], "strategy": "debate", "max_rounds": 2}'
```

**SSE 事件流**:
```
event: start
data: {"task": "创建登录页面", "agent_types": ["code", "llm"], "strategy": "debate"}

event: agent_content
data: {"agent_type": "code", "content": "<!DOCTYPE html>...", "done": false}

event: agent_content
data: {"agent_type": "code", "content": "", "done": true}

event: scored
data: {"agent_type": "code", "score": 8.5, "reasoning": "..."}

event: debate_round
data: {"round": 1, "max_rounds": 2, "message": "辩论第 1 轮..."}

event: complete
data: {"id": "neg-002", "strategy": "debate", "winner": {...}, "total_tokens": 5600}
```

### GET /api/negotiation/presets — 获取任务类型预设

```bash
curl http://127.0.0.1:8088/api/negotiation/presets
```

**响应**:
```json
{
  "frontend": {"default_agents": ["code", "llm"], "description": "前端开发"},
  "backend": {"default_agents": ["code", "llm"], "description": "后端开发"},
  "fullstack": {"default_agents": ["code", "llm", "search"], "description": "全栈开发"},
  "research": {"default_agents": ["research", "search", "llm"], "description": "研究分析"},
  "content": {"default_agents": ["contentwriter", "llm"], "description": "内容创作"},
  "data": {"default_agents": ["dataanalysis", "llm"], "description": "数据分析"},
  "translate": {"default_agents": ["translator", "llm"], "description": "翻译"},
  "deploy": {"default_agents": ["code", "deploy", "llm"], "description": "部署"}
}
```

---

## 6. 代码审查

### POST /api/review/analyze — 运行代码审查

```bash
curl -X POST http://127.0.0.1:8088/api/review/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "code": "def login(user, pwd):\n    query = f\"SELECT * FROM users WHERE name={user} AND pwd={pwd}\"\n    db.execute(query)",
    "language": "python",
    "file_path": "auth.py",
    "modes": ["security", "performance"]
  }'
```

**响应**:
```json
{
  "review_id": "rev-001",
  "scores": {"security": 20, "performance": 75, "overall": 47},
  "issues": [
    {
      "severity": "CRITICAL",
      "category": "sql_injection",
      "title": "SQL 注入漏洞",
      "description": "使用 f-string 直接拼接 SQL 查询，存在 SQL 注入风险",
      "file_path": "auth.py",
      "line_start": 2,
      "code_snippet": "query = f\"SELECT * FROM users WHERE name={user}\"",
      "suggestion": "使用参数化查询: db.execute(\"SELECT * FROM users WHERE name=? AND pwd=?\", (user, pwd))",
      "auto_fixable": true,
      "cwe_id": "CWE-89",
      "owasp_category": "A03:2021"
    }
  ],
  "summary": "发现 1 个严重安全问题",
  "auto_fixable_count": 1
}
```

### POST /api/review/auto-fix — 自动修复

```bash
curl -X POST http://127.0.0.1:8088/api/review/auto-fix \
  -H "Content-Type: application/json" \
  -d '{"review_id": "rev-001"}'
```

**响应**:
```json
{
  "fixed_code": "def login(user, pwd):\n    query = \"SELECT * FROM users WHERE name=? AND pwd=?\"\n    db.execute(query, (user, pwd))",
  "fixed_issues": ["sql_injection"],
  "failed_issues": [],
  "model_used": "qwen3.5:9b"
}
```

---

## 7. 开发流水线

### POST /api/pipeline/start — 启动流水线

```bash
curl -X POST http://127.0.0.1:8088/api/pipeline/start \
  -H "Content-Type: application/json" \
  -d '{"session_id": "session-001", "user_request": "开发一个用户管理系统", "mode": "standard"}'
```

**响应**:
```json
{
  "pipeline_id": "pipe-001",
  "mode": "standard",
  "stages": ["analyze", "plan", "execute", "test", "deliver"],
  "current_stage": "analyze",
  "status": "running"
}
```

### GET /api/pipeline/{id} — 获取流水线状态

```bash
curl http://127.0.0.1:8088/api/pipeline/pipe-001
```

**响应**:
```json
{
  "id": "pipe-001",
  "mode": "standard",
  "current_stage": "execute",
  "status": "running",
  "total_score": 7.8,
  "stages": [
    {"name": "analyze", "status": "completed", "score": 8.5},
    {"name": "plan", "status": "completed", "score": 8.0},
    {"name": "execute", "status": "running", "score": null},
    {"name": "test", "status": "pending", "score": null},
    {"name": "deliver", "status": "pending", "score": null}
  ]
}
```

### POST /api/pipeline/{id}/human-review — 提交人工审核

```bash
curl -X POST http://127.0.0.1:8088/api/pipeline/pipe-001/human-review \
  -H "Content-Type: application/json" \
  -d '{"approved": true, "comments": "代码质量良好，继续"}'
```

---

## 8. 沙箱执行

### POST /api/sandbox/analyze — 分析代码风险

```bash
curl -X POST http://127.0.0.1:8088/api/sandbox/analyze \
  -H "Content-Type: application/json" \
  -d '{"code": "import os\nos.system(\"rm -rf /\")", "language": "python"}'
```

**响应**:
```json
{
  "risk_level": "CRITICAL",
  "operations": [
    {"type": "system_command", "risk": "CRITICAL", "description": "执行系统命令 rm -rf /"},
    {"type": "module_import", "risk": "LOW", "description": "导入 os 模块"}
  ],
  "recommendation": "此代码包含高危操作，建议在沙箱环境中执行"
}
```

### POST /api/sandbox/execute — 在沙箱中执行

```bash
curl -X POST http://127.0.0.1:8088/api/sandbox/execute \
  -H "Content-Type: application/json" \
  -d '{
    "code": "print(sum(range(100)))",
    "language": "python",
    "agent_type": "code",
    "confirmed_ops": ["print"]
  }'
```

**响应**:
```json
{
  "status": "success",
  "output": "4950\n",
  "error": "",
  "duration_ms": 156,
  "exit_code": 0
}
```

---

## 9. 知识管理

### POST /api/knowledge/scan — 扫描项目

```bash
curl -X POST http://127.0.0.1:8088/api/knowledge/scan \
  -H "Content-Type: application/json" \
  -d '{"project_path": "/path/to/project"}'
```

### POST /api/knowledge/retrieve — 检索知识 (BM25)

```bash
curl -X POST http://127.0.0.1:8088/api/knowledge/retrieve \
  -H "Content-Type: application/json" \
  -d '{"project_path": "/path/to/project", "query": "如何配置数据库", "top_k": 5}'
```

**响应**:
```json
{
  "results": [
    {
      "id": "k-001",
      "title": "数据库配置",
      "content": "在 .env 文件中设置 DB_PATH...",
      "category": "config",
      "relevance_score": 0.85,
      "file_references": [".env.example"]
    }
  ]
}
```

### POST /api/knowledge/retrieve-hybrid — 混合检索 (BM25 + Embedding)

```bash
curl -X POST http://127.0.0.1:8088/api/knowledge/retrieve-hybrid \
  -H "Content-Type: application/json" \
  -d '{
    "project_path": "/path/to/project",
    "query": "用户认证实现",
    "top_k": 5,
    "bm25_weight": 0.6,
    "embedding_weight": 0.4
  }'
```

---

## 10. 记忆系统

### GET /api/memory/sessions/{id}/context — 获取分层上下文

```bash
curl http://127.0.0.1:8088/api/memory/sessions/session-001/context
```

**响应**:
```json
{
  "identity": {
    "agent_role": "Python 开发助手",
    "system_prompt": "你是一个专业的 Python 开发助手...",
    "user_preferences": {"language": "zh-CN", "code_style": "pep8"}
  },
  "key_facts": [
    {"key": "project_framework", "value": "FastAPI", "importance": 8},
    {"key": "db_type", "value": "SQLite", "importance": 7}
  ],
  "history_summary": "用户正在开发一个 AI Agent 工作流引擎..."
}
```

### POST /api/memory/sessions/{id}/facts — 添加关键事实

```bash
curl -X POST http://127.0.0.1:8088/api/memory/sessions/session-001/facts \
  -H "Content-Type: application/json" \
  -d '{"key": "preferred_framework", "value": "Vue 3 + TypeScript", "importance": 9}'
```

---

## 11. 审计

### GET /api/audit/session/{id}/timeline — 获取执行时间线

```bash
curl http://127.0.0.1:8088/api/audit/session/session-001/timeline
```

**响应**:
```json
{
  "events": [
    {"timestamp": "2026-05-18T10:00:00Z", "type": "session_start", "agent_type": null},
    {"timestamp": "2026-05-18T10:00:05Z", "type": "agent_call", "agent_type": "code", "content": "生成登录页面"},
    {"timestamp": "2026-05-18T10:00:30Z", "type": "agent_call", "agent_type": "review", "content": "代码审查"}
  ]
}
```

### POST /api/audit/session/{id}/generate-report — 生成审计报告

```bash
curl -X POST http://127.0.0.1:8088/api/audit/session/session-001/generate-report
```

**响应**:
```json
{
  "report_id": "rpt-001",
  "title": "会话 session-001 审计报告",
  "summary": "本次会话包含 3 个决策，2 个执行产物...",
  "total_decisions": 3,
  "total_artifacts": 2,
  "avg_confidence": 0.85,
  "report_content": "# 审计报告\n\n## 目标\n..."
}
```

---

## 12. 模型服务管理

### GET /api/settings/model-services — 列出模型服务

```bash
curl http://127.0.0.1:8088/api/settings/model-services
```

**响应**:
```json
[
  {
    "id": "ms-001",
    "name": "local-ollama",
    "display_name": "本地 Ollama",
    "service_type": "ollama",
    "base_url": "http://localhost:11434",
    "default_model": "qwen3.5:9b"
  }
]
```

### POST /api/settings/model-services — 创建模型服务

```bash
curl -X POST http://127.0.0.1:8088/api/settings/model-services \
  -H "Content-Type: application/json" \
  -d '{
    "name": "deepseek",
    "display_name": "DeepSeek",
    "service_type": "openai_compatible",
    "base_url": "https://api.deepseek.com",
    "api_key": "sk-xxx",
    "default_model": "deepseek-chat"
  }'
```

### PUT /api/settings/agent-bindings/{agent_type} — 设置 Agent 模型绑定

```bash
curl -X PUT http://127.0.0.1:8088/api/settings/agent-bindings/code \
  -H "Content-Type: application/json" \
  -d '{
    "model_service_id": "ms-002",
    "override_model": "deepseek-coder",
    "override_temperature": 0.3
  }'
```

---

## 错误响应格式

所有 API 错误返回统一格式:

```json
{
  "detail": "错误描述信息"
}
```

常见 HTTP 状态码:
- `200`: 成功
- `201`: 创建成功
- `400`: 请求参数错误
- `401`: 认证失败
- `404`: 资源不存在
- `429`: 速率限制
- `500`: 服务器内部错误

---

*文档版本: 2026-05-18*
