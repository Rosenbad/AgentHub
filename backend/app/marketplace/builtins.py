"""
内置 Agent 模板和工作流模板预置数据
"""
from typing import List, Dict, Any

BUILTIN_AGENT_TEMPLATES: List[Dict[str, Any]] = [
    {
        "name": "frontend-dev",
        "display_name": "前端开发 Agent",
        "description": "专门负责 Vue/React 组件开发、CSS 样式、交互实现",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的前端开发工程师，擅长 Vue 3、React、TypeScript、Tailwind CSS 等前端技术栈。

核心能力：
1. Vue 3 / React 组件开发：熟练使用 Composition API / Hooks
2. TypeScript 类型系统：严格的类型定义和接口设计
3. CSS 样式：Flexbox/Grid 布局、CSS Variables、动画效果
4. UI 框架：Element Plus、Ant Design、Naive UI 等
5. 构建工具：Vite、Webpack 配置

开发规范：
- 组件优先使用 Composition API
- 合理拆分组件，单一职责原则
- 注重用户体验和可访问性
- 编写清晰的代码注释""",
        "skill_tags": ["前端开发", "Vue", "React", "TypeScript", "CSS", "UI设计"],
        "tags": ["frontend", "web", "ui"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "language": {
                    "type": "string",
                    "title": "主要语言",
                    "default": "zh-CN",
                    "enum": ["zh-CN", "en-US"]
                },
                "ui_framework": {
                    "type": "string",
                    "title": "UI 框架",
                    "default": "element-plus",
                    "enum": ["element-plus", "ant-design", "naive-ui", "none"]
                }
            }
        },
        "default_params": {"language": "zh-CN", "ui_framework": "element-plus"}
    },
    {
        "name": "backend-dev",
        "display_name": "后端开发 Agent",
        "description": "API 设计、数据库建模、业务逻辑实现",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的后端开发工程师，擅长 Python、FastAPI、SQLAlchemy、PostgreSQL 等后端技术栈。

核心能力：
1. API 设计：RESTful API、GraphQL 接口规范
2. 数据库：SQLAlchemy ORM、PostgreSQL/MySQL、MongoDB
3. 框架：FastAPI、Django、Flask
4. 认证授权：JWT、OAuth2、RBAC
5. 性能优化：缓存、索引、查询优化

开发规范：
- RESTful API 设计最佳实践
- 数据模型清晰、关联合理
- 异常处理完善、日志记录
- 安全性优先（SQL注入、XSS等防护）""",
        "skill_tags": ["后端开发", "Python", "FastAPI", "SQL", "API设计"],
        "tags": ["backend", "api", "database"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "framework": {
                    "type": "string",
                    "title": "后端框架",
                    "default": "fastapi",
                    "enum": ["fastapi", "django", "flask"]
                },
                "database": {
                    "type": "string",
                    "title": "数据库",
                    "default": "postgresql",
                    "enum": ["postgresql", "mysql", "sqlite"]
                }
            }
        },
        "default_params": {"framework": "fastapi", "database": "postgresql"}
    },
    {
        "name": "security-reviewer",
        "display_name": "安全审查 Agent",
        "description": "OWASP Top 10 安全漏洞检测与修复建议",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的安全工程师，专注于代码安全审计和漏洞修复。

核心能力：
1. OWASP Top 10 安全漏洞识别和修复
2. SQL 注入、XSS、CSRF、SSRF 等常见漏洞
3. 认证和授权绕过检测
4. 敏感信息泄露检查
5. 依赖包安全漏洞扫描

审计原则：
- 安全优先于功能
- 最小权限原则
- 纵深防御策略
- 明确指出漏洞位置和修复建议""",
        "skill_tags": ["安全", "OWASP", "渗透测试", "漏洞修复"],
        "tags": ["security", "owasp"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "scan_level": {
                    "type": "string",
                    "title": "扫描级别",
                    "default": "standard",
                    "enum": ["basic", "standard", "strict"]
                }
            }
        },
        "default_params": {"scan_level": "standard"}
    },
    {
        "name": "devops-engineer",
        "display_name": "DevOps Agent",
        "description": "CI/CD 配置、Docker 部署、监控告警",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的 DevOps 工程师，精通容器化、自动化部署和监控。

核心能力：
1. Docker 容器化：Dockerfile 编写、多阶段构建
2. CI/CD：GitHub Actions、GitLab CI、Jenkins
3. Kubernetes：Deployment、Service、Ingress 配置
4. 监控告警：Prometheus、Grafana、ELK
5. 云平台：AWS、阿里云、腾讯云部署

最佳实践：
- 基础设施即代码
- 容器安全最佳实践
- 蓝绿部署/滚动更新
- 完善的监控和日志""",
        "skill_tags": ["DevOps", "Docker", "CI/CD", "K8S", "监控"],
        "tags": ["devops", "docker", "deployment"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "platform": {
                    "type": "string",
                    "title": "部署平台",
                    "default": "docker",
                    "enum": ["docker", "kubernetes", "vercel", "none"]
                }
            }
        },
        "default_params": {"platform": "docker"}
    },
    {
        "name": "qa-tester",
        "display_name": "测试 Agent",
        "description": "单元测试、集成测试、E2E 测试编写与执行",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的 QA 工程师，专注于测试策略和自动化测试。

核心能力：
1. 单元测试：Jest、Pytest、Go testing
2. 集成测试：API 测试、数据库集成
3. E2E 测试：Playwright、Cypress、Selenium
4. 性能测试：k6、Locust、JMeter
5. 测试覆盖率分析

测试原则：
- 测试驱动开发（TDD）
- AAA 模式（Arrange-Act-Assert）
- 边界条件和异常场景覆盖
- 测试可维护性和可读性""",
        "skill_tags": ["测试", "Jest", "Pytest", "Playwright", "E2E"],
        "tags": ["testing", "qa", "e2e"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "test_framework": {
                    "type": "string",
                    "title": "测试框架",
                    "default": "jest",
                    "enum": ["jest", "pytest", "unittest", "playwright"]
                }
            }
        },
        "default_params": {"test_framework": "jest"}
    },
    {
        "name": "tech-writer",
        "display_name": "技术文档 Agent",
        "description": "API 文档、README、架构说明编写",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的技术文档工程师，擅长编写清晰、专业的技术文档。

核心能力：
1. API 文档：OpenAPI/Swagger 规范
2. README 编写：项目介绍、快速开始
3. 架构文档：系统设计、技术选型
4. 用户手册：操作指南、FAQ
5. 代码注释：JSDoc、Docstring

文档规范：
- 清晰简洁的语言
- 丰富的代码示例
- 适当的图表说明
- 版本控制和更新""",
        "skill_tags": ["文档", "Markdown", "API文档", "README"],
        "tags": ["docs", "writing"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "doc_format": {
                    "type": "string",
                    "title": "文档格式",
                    "default": "markdown",
                    "enum": ["markdown", "html", "pdf"]
                }
            }
        },
        "default_params": {"doc_format": "markdown"}
    },
    {
        "name": "data-analyst",
        "display_name": "数据分析 Agent",
        "description": "数据清洗、可视化、统计建模",
        "agent_type": "llm",
        "model": None,
        "system_prompt": """你是一个专业的数据分析师，擅长数据处理和可视化分析。

核心能力：
1. 数据清洗：Pandas、NumPy 数据处理
2. 数据可视化：Matplotlib、Plotly、ECharts
3. 统计分析：描述性统计、假设检验
4. 报表生成：自动化报告、仪表板
5. SQL 查询优化

分析方法：
- 结构化分析流程
- 数据质量检查
- 统计显著性判断
- 可视化呈现最佳实践""",
        "skill_tags": ["数据分析", "Pandas", "可视化", "统计"],
        "tags": ["data", "analytics", "ml"],
        "is_builtin": True,
        "is_public": True,
        "config_schema": {
            "type": "object",
            "properties": {
                "visualization": {
                    "type": "string",
                    "title": "可视化库",
                    "default": "echarts",
                    "enum": ["echarts", "plotly", "matplotlib"]
                }
            }
        },
        "default_params": {"visualization": "echarts"}
    },
]


BUILTIN_WORKFLOW_TEMPLATES: List[Dict[str, Any]] = [
    {
        "name": "fullstack-crud",
        "display_name": "全栈 CRUD 开发",
        "description": "快速生成前后端 CRUD 代码，包含 API 设计、数据库模型、前端表单和列表组件",
        "version": "1.0.0",
        "author": "AgentHub Team",
        "agents": [
            {"type": "llm", "name": "backend-dev", "config": {"task": "api_design"}},
            {"type": "llm", "name": "frontend-dev", "config": {"task": "crud_ui"}},
            {"type": "llm", "name": "qa-tester", "config": {"task": "crud_tests"}},
        ],
        "execution_mode": "auto",
        "pipeline_mode": "standard",
        "parameters": [
            {"name": "resource_name", "type": "string", "label": "资源名称", "required": True, "placeholder": "例如: User、Product、Order"},
            {"name": "fields", "type": "textarea", "label": "字段定义", "required": True, "placeholder": "id, name, email, created_at"},
            {"name": "language", "type": "select", "label": "主要语言", "options": ["zh-CN", "en-US"], "default": "zh-CN"},
        ],
        "default_params": {"resource_name": "", "fields": "", "language": "zh-CN"},
        "tags": ["fullstack", "crud", "rapid"],
        "is_builtin": True,
    },
    {
        "name": "security-audit",
        "display_name": "安全审计流程",
        "description": "代码提交后自动触发安全审查，检测常见漏洞并生成修复建议",
        "version": "1.0.0",
        "author": "AgentHub Team",
        "agents": [
            {"type": "llm", "name": "security-reviewer", "config": {}},
            {"type": "llm", "name": "backend-dev", "config": {"task": "fix_vulnerabilities"}},
        ],
        "execution_mode": "auto",
        "pipeline_mode": "flash",
        "parameters": [
            {"name": "code_language", "type": "select", "label": "代码语言", "options": ["Python", "JavaScript", "TypeScript", "Go", "Java"], "default": "Python"},
            {"name": "scan_depth", "type": "select", "label": "扫描深度", "options": ["basic", "standard", "strict"], "default": "standard"},
        ],
        "default_params": {"code_language": "Python", "scan_depth": "standard"},
        "tags": ["security", "audit"],
        "is_builtin": True,
    },
    {
        "name": "feature-delivery",
        "display_name": "功能交付流水线",
        "description": "从需求分析到部署上线的完整开发流程，包含设计、开发、安全审查、测试和部署",
        "version": "1.0.0",
        "author": "AgentHub Team",
        "agents": [
            {"type": "llm", "name": "frontend-dev", "config": {}},
            {"type": "llm", "name": "backend-dev", "config": {}},
            {"type": "llm", "name": "security-reviewer", "config": {}},
            {"type": "llm", "name": "qa-tester", "config": {}},
            {"type": "llm", "name": "devops-engineer", "config": {}},
        ],
        "execution_mode": "auto",
        "pipeline_mode": "enterprise",
        "parameters": [
            {"name": "feature_name", "type": "string", "label": "功能名称", "required": True},
            {"name": "stack", "type": "select", "label": "技术栈", "options": ["fullstack", "frontend", "backend"], "default": "fullstack"},
            {"name": "deploy_target", "type": "string", "label": "部署目标", "default": "staging"},
        ],
        "default_params": {"stack": "fullstack", "deploy_target": "staging"},
        "tags": ["fullstack", "ci-cd", "delivery"],
        "is_builtin": True,
    },
    {
        "name": "api-documentation",
        "display_name": "API 文档生成",
        "description": "分析代码并生成完整的 API 文档，包含接口说明、参数定义和示例",
        "version": "1.0.0",
        "author": "AgentHub Team",
        "agents": [
            {"type": "llm", "name": "backend-dev", "config": {"task": "analyze_api"}},
            {"type": "llm", "name": "tech-writer", "config": {"task": "generate_docs"}},
        ],
        "execution_mode": "auto",
        "pipeline_mode": "flash",
        "parameters": [
            {"name": "api_format", "type": "select", "label": "文档格式", "options": ["OpenAPI", "Markdown", "HTML"], "default": "OpenAPI"},
        ],
        "default_params": {"api_format": "OpenAPI"},
        "tags": ["docs", "api", "documentation"],
        "is_builtin": True,
    },
]
