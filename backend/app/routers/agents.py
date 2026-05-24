"""
Agent 类型查询路由 + Ollama 状态检测
"""
import os
import time
from typing import Dict, Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.database import get_db, async_session
from app.models.agent_stats import AgentStats
from app.stats import record_agent_call

agent_router = APIRouter()

AGENT_CAPABILITIES = {
    "llm": {
        "capabilities": ["通用对话", "问答", "代码生成", "文本分析", "创意写作"],
        "use_cases": ["智能客服", "内容生成", "代码辅助", "知识问答", "头脑风暴"],
        "config_schema": {
            "prompt": {"type": "string", "description": "用户提示词"},
            "system_prompt": {"type": "string", "description": "系统提示词"},
            "temperature": {"type": "float", "description": "温度参数 (0-2)", "default": 0.7},
            "max_tokens": {"type": "int", "description": "最大输出 token 数", "default": 1024},
        },
    },
    "search": {
        "capabilities": ["网络搜索", "信息检索", "实时资讯"],
        "use_cases": ["新闻搜索", "资料查询", "实时信息获取", "竞品调研"],
        "config_schema": {
            "query": {"type": "string", "description": "搜索关键词"},
            "max_results": {"type": "int", "description": "最大结果数", "default": 5},
        },
    },
    "print": {
        "capabilities": ["日志输出", "数据展示", "调试信息"],
        "use_cases": ["调试节点", "数据可视化", "流程日志"],
        "config_schema": {
            "message": {"type": "string", "description": "输出消息"},
        },
    },
    "save": {
        "capabilities": ["文件保存", "数据持久化", "结果导出"],
        "use_cases": ["保存分析结果", "导出报告", "数据归档"],
        "config_schema": {
            "filename": {"type": "string", "description": "保存文件名"},
            "format": {"type": "string", "description": "文件格式", "default": "txt"},
        },
    },
    "code": {
        "capabilities": ["代码生成", "代码审查", "代码优化", "Bug 修复"],
        "use_cases": ["自动编程", "代码重构", "单元测试生成", "API 开发"],
        "config_schema": {
            "prompt": {"type": "string", "description": "代码需求描述"},
            "language": {"type": "string", "description": "编程语言"},
            "framework": {"type": "string", "description": "框架"},
        },
    },
    "orchestrator": {
        "capabilities": ["流程编排", "任务调度", "多 Agent 协调"],
        "use_cases": ["复杂任务分解", "Agent 协作", "自动化工作流"],
        "config_schema": {
            "pipeline": {"type": "array", "description": "节点定义列表"},
            "mode": {"type": "string", "description": "执行模式", "default": "sequential"},
        },
    },
    "preview": {
        "capabilities": ["内容预览", "格式渲染", "可视化展示"],
        "use_cases": ["Markdown 预览", "HTML 渲染", "代码高亮展示"],
        "config_schema": {
            "content": {"type": "string", "description": "预览内容"},
            "format": {"type": "string", "description": "内容格式", "default": "markdown"},
        },
    },
    "deploy": {
        "capabilities": ["应用部署", "环境配置", "服务管理"],
        "use_cases": ["项目上线", "服务器部署", "CI/CD 集成"],
        "config_schema": {
            "target": {"type": "string", "description": "部署目标"},
            "platform": {"type": "string", "description": "部署平台"},
        },
    },
    "dataanalysis": {
        "capabilities": ["数据分析", "统计摘要", "趋势洞察", "可视化建议"],
        "use_cases": ["业务数据分析", "市场趋势分析", "用户行为分析", "财务报表分析"],
        "config_schema": {
            "data": {"type": "string", "description": "待分析数据"},
            "analysis_type": {"type": "string", "description": "分析类型 (general/statistical/trend)", "default": "general"},
        },
    },
    "contentwriter": {
        "capabilities": ["博客撰写", "社交媒体内容", "营销文案", "新闻稿"],
        "use_cases": ["企业博客", "产品文案", "社交媒体运营", "品牌故事"],
        "config_schema": {
            "topic": {"type": "string", "description": "内容主题"},
            "content_type": {"type": "string", "description": "内容类型 (blog_post/social_media/marketing/news)", "default": "blog_post"},
            "style": {"type": "string", "description": "写作风格 (professional/casual/creative)", "default": "professional"},
            "length": {"type": "string", "description": "篇幅 (short/medium/long)", "default": "medium"},
            "audience": {"type": "string", "description": "目标读者 (general/technical/business)", "default": "general"},
        },
    },
    "translator": {
        "capabilities": ["多语言翻译", "本地化", "术语管理"],
        "use_cases": ["文档翻译", "网站本地化", "跨语言沟通", "国际化支持"],
        "config_schema": {
            "text": {"type": "string", "description": "待翻译文本"},
            "source_lang": {"type": "string", "description": "源语言 (auto/zh/en/ja/ko/fr/de/es)", "default": "auto"},
            "target_lang": {"type": "string", "description": "目标语言", "default": "zh"},
            "style": {"type": "string", "description": "翻译风格 (neutral/formal/casual)", "default": "neutral"},
        },
    },
    "summarizer": {
        "capabilities": ["文档摘要", "要点提取", "长文本压缩"],
        "use_cases": ["会议纪要", "论文摘要", "新闻简报", "合同要点提取"],
        "config_schema": {
            "text": {"type": "string", "description": "待摘要文本"},
            "max_length": {"type": "int", "description": "最大摘要长度", "default": 500},
            "format": {"type": "string", "description": "摘要格式 (paragraph/bullet/structured)", "default": "paragraph"},
        },
    },
    "research": {
        "capabilities": ["深度研究", "多源信息综合", "趋势分析", "报告生成"],
        "use_cases": ["行业研究", "竞品分析", "技术调研", "市场研究报告"],
        "config_schema": {
            "topic": {"type": "string", "description": "研究主题"},
            "depth": {"type": "string", "description": "研究深度 (quick/medium/deep)", "default": "medium"},
            "sources": {"type": "array", "description": "参考来源列表"},
            "focus_areas": {"type": "array", "description": "重点关注领域"},
        },
    },
}


@agent_router.get("/", response_model=Dict[str, str])
async def list_agents():
    """获取所有已注册的 Agent 类型及描述"""
    return AgentRegistry.list_types()


@agent_router.get("/stats")
async def get_agent_stats(db: AsyncSession = Depends(get_db)):
    """获取所有 Agent 的统计信息"""
    result = await db.execute(select(AgentStats))
    all_stats = result.scalars().all()

    agents_stats = {}
    total_calls = 0
    total_tokens = 0

    for s in all_stats:
        total = s.call_count
        avg_duration = (s.total_duration_ms / total) if total > 0 else 0
        success_rate = (s.success_count / total) if total > 0 else 1.0

        agents_stats[s.agent_type] = {
            "call_count": s.call_count,
            "avg_duration_ms": round(avg_duration, 1),
            "success_rate": round(success_rate, 4),
            "token_usage": s.token_usage,
        }
        total_calls += s.call_count
        total_tokens += s.token_usage

    return {
        "agents": agents_stats,
        "total_calls": total_calls,
        "total_tokens": total_tokens,
    }


@agent_router.get("/ollama/status")
async def ollama_status():
    """
    检测 Ollama 服务连通性及已安装模型列表。
    
    返回:
    - connected: bool — Ollama 是否可达
    - models: list — 已安装的模型名称列表
    - default_model: str — 当前配置的默认模型
    - base_url: str — 当前 Ollama 服务地址
    """
    base_url = os.environ.get("LLM_BASE_URL", "http://localhost:11434").rstrip("/")
    default_model = os.environ.get("LLM_MODEL", "qwen3.5:9b")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get("{}/api/tags".format(base_url))
            resp.raise_for_status()
            data = resp.json()

            models = []
            for m in data.get("models", []):
                models.append({
                    "name": m.get("name", ""),
                    "size": m.get("size", 0),
                    "modified": m.get("modified_at", ""),
                })

            return {
                "connected": True,
                "models": models,
                "default_model": default_model,
                "base_url": base_url,
            }

    except (httpx.ConnectError, httpx.TimeoutException):
        return {
            "connected": False,
            "models": [],
            "default_model": default_model,
            "base_url": base_url,
            "error": "无法连接到 Ollama，请确认服务已启动 (ollama serve)",
        }

    except Exception as e:
        return {
            "connected": False,
            "models": [],
            "default_model": default_model,
            "base_url": base_url,
            "error": str(e),
        }


@agent_router.get("/{agent_type}")
async def get_agent_detail(agent_type: str, db: AsyncSession = Depends(get_db)):
    """获取单个 Agent 类型的详情"""
    agent_cls = AgentRegistry.get(agent_type)
    if agent_cls is None:
        raise HTTPException(status_code=404, detail="Agent 类型 '{}' 不存在，可用类型: {}".format(
            agent_type, list(AgentRegistry._agents.keys())
        ))

    capabilities_info = AGENT_CAPABILITIES.get(agent_type, {
        "capabilities": [],
        "use_cases": [],
        "config_schema": {},
    })

    result = await db.execute(select(AgentStats).where(AgentStats.agent_type == agent_type))
    stats_row = result.scalar_one_or_none()
    if stats_row:
        total = stats_row.call_count
        avg_duration = (stats_row.total_duration_ms / total) if total > 0 else 0
        success_rate = (stats_row.success_count / total) if total > 0 else 1.0
        agent_stats = {
            "call_count": stats_row.call_count,
            "avg_duration_ms": round(avg_duration, 1),
            "success_rate": round(success_rate, 4),
            "token_usage": stats_row.token_usage,
        }
    else:
        agent_stats = {
            "call_count": 0,
            "avg_duration_ms": 0,
            "success_rate": 1.0,
            "token_usage": 0,
        }

    return {
        "type": agent_type,
        "class": agent_cls.__name__,
        "doc": (agent_cls.execute.__doc__ or "").strip() if agent_cls.execute.__doc__ else agent_cls.__name__,
        "capabilities": capabilities_info["capabilities"],
        "use_cases": capabilities_info["use_cases"],
        "stats": agent_stats,
        "config_schema": capabilities_info["config_schema"],
    }


@agent_router.post("/{agent_type}/playground")
async def agent_playground(agent_type: str, body: Dict[str, Any]):
    """Agent Playground：发送 prompt 到指定 Agent 并获取响应"""
    agent_cls = AgentRegistry.get(agent_type)
    if agent_cls is None:
        raise HTTPException(status_code=404, detail="Agent 类型 '{}' 不存在，可用类型: {}".format(
            agent_type, list(AgentRegistry._agents.keys())
        ))

    prompt = body.get("prompt", "")
    config = body.get("config", {})

    if not prompt:
        raise HTTPException(status_code=400, detail="prompt 不能为空")

    config["prompt"] = prompt

    start_time = time.time()
    try:
        agent_instance = agent_cls()
        if hasattr(agent_instance, "chat"):
            response = await agent_instance.chat(prompt)
        else:
            result = await agent_instance.execute(
                node_id="playground",
                config=config,
                input_data=None,
            )
            response = result.get("data", str(result))
    except Exception as e:
        response = "[Agent 执行失败] {}".format(str(e))
    end_time = time.time()

    execution_time_ms = round((end_time - start_time) * 1000, 1)

    # Record real stats to DB
    token_usage = 0
    if hasattr(agent_instance, 'adapter') and hasattr(agent_instance.adapter, 'last_total_tokens'):
        token_usage = agent_instance.adapter.last_total_tokens
    success = not response.startswith("[Agent 执行失败]")
    try:
        async with async_session() as stats_db:
            await record_agent_call(stats_db, agent_type, execution_time_ms, success, token_usage)
    except Exception:
        pass  # don't let stats recording break the response

    return {
        "type": agent_type,
        "prompt": prompt,
        "response": response,
        "execution_time_ms": execution_time_ms,
    }
