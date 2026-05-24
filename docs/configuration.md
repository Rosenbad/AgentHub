# AgentHub 配置指南

> 本文档覆盖所有配置选项、外部 Agent 安装、环境变量说明。

---

## 目录

1. [环境变量](#1-环境变量)
2. [LLM 配置](#2-llm-配置)
3. [模型服务管理](#3-模型服务管理)
4. [Agent-模型绑定](#4-agent-模型绑定)
5. [外部 Agent 配置](#5-外部-agent-配置)
6. [沙箱配置](#6-沙箱配置)
7. [安全配置](#7-安全配置)
8. [数据库配置](#8-数据库配置)
9. [日志配置](#9-日志配置)

---

## 1. 环境变量

所有配置通过 `backend/.env` 文件或系统环境变量设置。复制 `backend/.env.example` 作为起点:

```bash
cp backend/.env.example backend/.env
```

### 完整环境变量列表

| 变量 | 默认值 | 说明 |
|------|--------|------|
| **LLM** | | |
| `LLM_BASE_URL` | `http://localhost:11434` | LLM 服务地址 |
| `LLM_MODEL` | `qwen3.5:9b` | 默认模型名称 |
| `LLM_API_KEY` | `""` | API Key (本地 Ollama 不需要) |
| **搜索** | | |
| `SEARCH_ENGINE` | `auto` | 搜索引擎: auto / bing / duckduckgo / tavily |
| `TAVILY_API_KEY` | `""` | Tavily API Key |
| **认证** | | |
| `API_KEY` | `""` | 明文密钥 (仅开发环境) |
| `API_KEY_FILE` | `""` | 密钥文件路径 (每行一个) |
| `API_KEY_HASH` | `""` | SHA-256 哈希值 (最安全) |
| **CORS** | | |
| `ALLOW_ORIGINS` | `""` | 允许的源 (逗号分隔)，空=仅 localhost |
| **沙箱** | | |
| `ALLOW_LOCAL_EXECUTION` | `false` | 是否允许本地代码执行 |
| `DEPLOY_DIR` | `""` | 部署目录 (空=默认路径) |
| **速率限制** | | |
| `RATE_LIMIT_ENABLED` | `true` | 启用速率限制 |
| `RATE_LIMIT_REQUESTS` | `60` | 全局请求数/窗口 |
| `RATE_LIMIT_WINDOW_SECS` | `60` | 窗口秒数 |
| `RATE_LIMIT_CHAT_REQUESTS` | `10` | 聊天请求数/窗口 |
| `RATE_LIMIT_STREAM_REQUESTS` | `5` | 流式请求数/窗口 |
| **日志** | | |
| `LOG_LEVEL` | `INFO` | 日志级别: DEBUG/INFO/WARNING/ERROR |
| `LOG_FILE` | `""` | 日志文件路径 (空=仅控制台) |
| `LOG_MAX_BYTES` | `10485760` | 日志文件最大字节 (10MB) |
| `LOG_BACKUP_COUNT` | `5` | 日志备份数量 |
| **数据库** | | |
| `DB_PATH` | `""` | SQLite 路径 (空=backend/agenthub.db) |
| **服务器** | | |
| `SERVER_HOST` | `127.0.0.1` | 监听地址 |
| `SERVER_PORT` | `8088` | 监听端口 |
| **文件** | | |
| `SAVE_DIR` | `outputs` | SaveAgent 输出目录 |

---

## 2. LLM 配置

### 2.1 本地 Ollama (默认)

安装 Ollama 后无需额外配置:

```bash
# 安装 Ollama
# https://ollama.com

# 拉取模型
ollama pull qwen3.5:9b

# 启动 AgentHub (自动连接 localhost:11434)
cd backend && python run.py
```

### 2.2 远程 API

#### DeepSeek

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
LLM_API_KEY=sk-xxx
```

#### OpenAI

```env
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-xxx
```

#### 通义千问

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus
LLM_API_KEY=sk-xxx
```

#### Anthropic (Claude)

```env
LLM_BASE_URL=https://api.anthropic.com
LLM_MODEL=claude-sonnet-4-20250514
LLM_API_KEY=sk-ant-xxx
```

### 2.3 适配器自动检测

`create_adapter()` 根据 `base_url` 自动选择适配器:

| URL 包含 | 适配器 |
|----------|--------|
| `localhost:11434` | OllamaAdapter |
| `anthropic` | AnthropicAdapter |
| 其他 | OpenAICompatibleAdapter |

---

## 3. 模型服务管理

通过 Web UI 或 API 管理多个 LLM 服务:

### 添加模型服务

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

### 服务类型

| 类型 | 说明 |
|------|------|
| `ollama` | Ollama 本地服务 |
| `openai_compatible` | OpenAI 兼容 API (DeepSeek/通义千问等) |
| `anthropic` | Anthropic Claude API |

### 获取服务可用模型

```bash
curl http://127.0.0.1:8088/api/settings/model-services/ms-001/models
```

---

## 4. Agent-模型绑定

为不同 Agent 指定不同的 LLM 服务/模型:

### 设置绑定

```bash
# code Agent 使用 DeepSeek Coder
curl -X PUT http://127.0.0.1:8088/api/settings/agent-bindings/code \
  -H "Content-Type: application/json" \
  -d '{
    "model_service_id": "ms-002",
    "override_model": "deepseek-coder",
    "override_temperature": 0.3,
    "override_max_tokens": 4096
  }'

# llm Agent 使用 GPT-4o
curl -X PUT http://127.0.0.1:8088/api/settings/agent-bindings/llm \
  -H "Content-Type: application/json" \
  -d '{
    "model_service_id": "ms-003",
    "override_model": "gpt-4o-mini"
  }'
```

### 配置解析优先级

```
1. 显式覆盖 (override_cfg 参数)
2. AgentModelBinding (DB 中的绑定记录)
3. ModelService (带 API Key 的模型服务)
4. 第一个 ModelService
5. 全局默认 (settings.llm_base_url / llm_model)
```

---

## 5. 外部 Agent 配置

### 5.1 Claude Code

**安装**:
```bash
# 安装 Claude Code CLI
npm install -g @anthropic-ai/claude-code

# 验证安装
claude --version
```

**配置**:
```bash
curl -X POST http://127.0.0.1:8088/api/settings/external-agents \
  -H "Content-Type: application/json" \
  -d '{
    "name": "claude-code",
    "adapter_type": "claude_code",
    "cli_path": "claude",
    "working_dir": "/path/to/project",
    "api_key": "sk-ant-xxx",
    "description": "Claude Code CLI Agent",
    "skill_tags": ["code", "review", "refactor"]
  }'
```

**环境变量**:
- `ANTHROPIC_API_KEY`: Anthropic API Key (也可通过 api_key 字段设置)

### 5.2 OpenAI Codex

**安装**:
```bash
# 安装 Codex CLI
npm install -g @openai/codex

# 验证安装
codex --version
```

**配置**:
```bash
curl -X POST http://127.0.0.1:8088/api/settings/external-agents \
  -H "Content-Type: application/json" \
  -d '{
    "name": "codex",
    "adapter_type": "codex",
    "cli_path": "codex",
    "working_dir": "/path/to/project",
    "api_key": "sk-xxx",
    "description": "OpenAI Codex CLI Agent",
    "skill_tags": ["code", "generate", "explain"]
  }'
```

**环境变量**:
- `OPENAI_API_KEY`: OpenAI API Key (也可通过 api_key 字段设置)

### 5.3 自定义 CLI Agent

**配置**:
```bash
curl -X POST http://127.0.0.1:8088/api/settings/external-agents \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my-cli-agent",
    "adapter_type": "custom",
    "cli_path": "/usr/local/bin/my-agent",
    "working_dir": "/path/to/project",
    "env_vars": {"MY_VAR": "value"},
    "description": "自定义 CLI Agent",
    "skill_tags": ["custom"]
  }'
```

### 5.4 测试外部 Agent

```bash
curl -X POST http://127.0.0.1:8088/api/settings/external-agents/ext-001/test
```

**响应**:
```json
{
  "status": "online",
  "cli_version": "claude 1.0.0",
  "response_time_ms": 1200
}
```

---

## 6. 沙箱配置

### 6.1 Docker 沙箱 (推荐)

确保 Docker 已安装并运行:

```bash
# 检查 Docker 状态
curl http://127.0.0.1:8088/api/sandbox/status
```

**响应**:
```json
{
  "docker_available": true,
  "docker_version": "24.0.0",
  "available_images": ["python:3.11-slim", "node:20-alpine"]
}
```

### 6.2 沙箱参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `docker_image` | `python:3.11-slim` | 执行镜像 |
| `docker_network` | `none` | 网络隔离 (none=禁用) |
| `memory_limit` | `512m` | 内存限制 |
| `cpu_limit` | `1.0` | CPU 核心限制 |
| `timeout_seconds` | `60` | 执行超时 |

### 6.3 权限级别

| 级别 | 说明 | 适用 Agent |
|------|------|-----------|
| `READ_ONLY` | 只读 | search, print, review |
| `PROJECT_WRITE` | 项目可写 | llm, code, deploy |
| `FULL_FS` | 全文件系统 | devops |

### 6.4 更新沙箱配置

```bash
curl -X POST http://127.0.0.1:8088/api/sandbox/config \
  -H "Content-Type: application/json" \
  -d '{
    "memory_limit": "1g",
    "cpu_limit": 2.0,
    "timeout_seconds": 120
  }'
```

---

## 7. 安全配置

### 7.1 API Key 认证

**方式 1: SHA-256 哈希 (最安全)**

```bash
# 生成哈希
echo -n "your-secret-key" | sha256sum

# 设置环境变量
API_KEY_HASH=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

**方式 2: 密钥文件**

```bash
# 创建密钥文件 (每行一个密钥)
echo "key1" > /path/to/keys.txt
echo "key2" >> /path/to/keys.txt

API_KEY_FILE=/path/to/keys.txt
```

**方式 3: 明文 (仅开发)**

```bash
API_KEY=dev-secret-key
```

### 7.2 CORS 配置

```env
# 仅允许特定源
ALLOW_ORIGINS=http://localhost:5173,http://localhost:3000,https://myapp.com

# 允许所有源 (不推荐生产)
ALLOW_ORIGINS=*
```

### 7.3 速率限制

```env
RATE_LIMIT_ENABLED=true
RATE_LIMIT_REQUESTS=100       # 全局: 100 次/60 秒
RATE_LIMIT_CHAT_REQUESTS=30   # 聊天: 30 次/60 秒
RATE_LIMIT_STREAM_REQUESTS=20 # 流式: 20 次/60 秒
```

---

## 8. 数据库配置

### 8.1 SQLite (默认)

```env
# 默认路径: backend/agenthub.db
DB_PATH=

# 自定义路径
DB_PATH=/path/to/agenthub.db
```

### 8.2 迁移到 PostgreSQL (规划中)

```env
# 未来支持
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/agenthub
```

### 8.3 Alembic 迁移 (已配置)

```bash
cd backend

# 安装 Alembic
pip install alembic

# 生成迁移
alembic revision --autogenerate -m "description"

# 执行迁移
alembic upgrade head
```

---

## 9. 日志配置

### 9.1 日志级别

```env
LOG_LEVEL=INFO  # DEBUG / INFO / WARNING / ERROR
```

### 9.2 日志文件

```env
LOG_FILE=logs/agenthub.log    # 日志文件路径
LOG_MAX_BYTES=10485760        # 10MB
LOG_BACKUP_COUNT=5            # 保留 5 个备份
```

### 9.3 日志格式

- **控制台**: `2026-05-18 10:00:00 [agenthub] INFO: message`
- **文件**: JSON 结构化格式
  ```json
  {"ts": "2026-05-18T10:00:00", "level": "INFO", "logger": "agenthub", "msg": "message"}
  ```

---

## 快速配置模板

### 开发环境

```env
LLM_BASE_URL=http://localhost:11434
LLM_MODEL=qwen3.5:9b
LOG_LEVEL=DEBUG
ALLOW_LOCAL_EXECUTION=true
```

### 生产环境

```env
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
LLM_API_KEY=sk-xxx
API_KEY_HASH=<sha256-hash>
ALLOW_ORIGINS=https://myapp.com
RATE_LIMIT_ENABLED=true
LOG_LEVEL=WARNING
LOG_FILE=logs/agenthub.log
ALLOW_LOCAL_EXECUTION=false
```

---

*文档版本: 2026-05-18*
