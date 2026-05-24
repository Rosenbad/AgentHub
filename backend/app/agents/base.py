"""
Agent 系统：可插拨的 Agent 抽象基类 + 共享工具
"""
import re
import logging
from datetime import datetime, timezone, timedelta
from abc import ABC, abstractmethod
from typing import Dict, Optional, Any, List, AsyncGenerator

logger = logging.getLogger("agenthub.agents.base")

# 中国标准时间 UTC+8
_CST = timezone(timedelta(hours=8))

# 需要联网搜索的关键词模式（更精确，避免误触发）
_SEARCH_NEEDED_PATTERNS = [
    r'今天.{0,5}(几号|日期|星期|天气)',
    r'(今天|今日|明天|昨天).{0,3}(天气|气温|温度)',
    r'(最近|近日|这几天|今日|今天).{0,3}(新闻|消息|热点)',
    r'(最新|最近).{0,5}(消息|新闻|动态|事件)',
    r'(股价|汇率|币价|行情)',
    r'what.{0,10}(date|day|time|weather)',
    r'(today|yesterday|tomorrow).{0,5}(weather|news)',
]


def get_current_datetime_str() -> str:
    """返回当前日期时间的格式化字符串（中国标准时间）"""
    now = datetime.now(_CST)
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    return "{}年{:02d}月{:02d}日 {} {:02d}:{:02d}".format(
        now.year, now.month, now.day, weekdays[now.weekday()], now.hour, now.minute
    )


def needs_web_search(query: str) -> bool:
    """
    检测用户查询是否需要联网搜索。
    匹配日期/时间/天气/新闻等实时性关键词。
    """
    query_lower = query.lower()
    for pattern in _SEARCH_NEEDED_PATTERNS:
        if re.search(pattern, query_lower):
            return True
    return False


async def web_search(query: str, max_results: int = 3) -> List[Dict[str, str]]:
    """
    共享的联网搜索工具。按优先级尝试 Bing → DuckDuckGo。

    Args:
        query: 搜索关键词
        max_results: 最大结果数

    Returns:
        搜索结果列表 [{"title": ..., "snippet": ..., "url": ...}]
    """
    try:
        from app.config import settings
    except Exception:
        settings = None

    engine = "auto"
    if settings:
        engine = getattr(settings, 'search_engine', 'auto') or 'auto'

    # 百度搜索（HTTP，国内最可靠）
    if engine in ("auto", "baidu"):
        try:
            results = await _search_baidu(query, max_results)
            if results:
                return results
        except Exception as e:
            logger.debug("百度搜索失败: %s", e)

    # 搜狗搜索（HTTP 备选）
    if engine in ("auto", "sogou"):
        try:
            results = await _search_sogou(query, max_results)
            if results:
                return results
        except Exception as e:
            logger.debug("搜狗搜索失败: %s", e)

    # Bing（HTTPS，可能被阻断）
    if engine in ("auto", "bing"):
        try:
            results = await _search_bing(query, max_results)
            if results:
                return results
        except Exception as e:
            logger.debug("Bing 搜索失败: %s", e)

    # DuckDuckGo（HTTPS，可能被阻断）
    if engine in ("auto", "duckduckgo"):
        try:
            return await _search_ddg(query, max_results)
        except Exception as e:
            logger.debug("DuckDuckGo 搜索失败: %s", e)

    return []


async def _search_baidu(query: str, max_results: int) -> List[Dict[str, str]]:
    """通过百度搜索（HTTP，国内可用）"""
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, trust_env=False) as client:
        resp = await client.get(
            "http://www.baidu.com/s",
            params={"wd": query, "rn": max_results},
            headers=headers,
        )
        resp.raise_for_status()

    text = resp.text
    results = []

    # 尝试用 BeautifulSoup 解析
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(text, "html.parser")
        for item in soup.select(".result, .c-container"):
            title_el = item.select_one("h3 a, .t a")
            snippet_el = item.select_one(".c-abstract, .c-span-last, .content-right_8Zs40")
            if title_el:
                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
                snippet = snippet_el.get_text(strip=True) if snippet_el else ""
                if title and href:
                    results.append({"title": title, "snippet": snippet[:200], "url": href})
            if len(results) >= max_results:
                break
    except ImportError:
        # 没有 BeautifulSoup，用正则提取
        for m in re.finditer(r'<h3[^>]*>.*?<a[^>]*href="(http[^"]+)"[^>]*>(.*?)</a>', text, re.DOTALL):
            if len(results) >= max_results:
                break
            url = m.group(1)
            title = re.sub(r'<[^>]+>', '', m.group(2)).strip()
            if title:
                results.append({"title": title, "snippet": "", "url": url})

    return results


async def _search_sogou(query: str, max_results: int) -> List[Dict[str, str]]:
    """通过搜狗搜索（HTTP 备选）"""
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, trust_env=False) as client:
        resp = await client.get(
            "http://www.sogou.com/web",
            params={"query": query},
            headers=headers,
        )
        resp.raise_for_status()

    text = resp.text
    results = []

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(text, "html.parser")
        for item in soup.select(".vrwrap, .rb"):
            title_el = item.select_one("h3 a, .vr-title a")
            snippet_el = item.select_one(".space-txt, .str_info, .ft")
            if title_el:
                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
                snippet = snippet_el.get_text(strip=True) if snippet_el else ""
                if title:
                    results.append({"title": title, "snippet": snippet[:200], "url": href})
            if len(results) >= max_results:
                break
    except ImportError:
        for m in re.finditer(r'<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, re.DOTALL):
            if len(results) >= max_results:
                break
            url = m.group(1)
            title = re.sub(r'<[^>]+>', '', m.group(2)).strip()
            if title:
                results.append({"title": title, "snippet": "", "url": url})

    return results


async def _search_bing(query: str, max_results: int) -> List[Dict[str, str]]:
    """通过 Bing 搜索（HTTPS）"""
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, trust_env=False) as client:
        resp = await client.get(
            "https://www.bing.com/search",
            params={"q": query, "count": max_results},
            headers=headers,
        )
        resp.raise_for_status()

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")
        results = []
        for item in soup.select("li.b_algo"):
            title_el = item.select_one("h2 a")
            snippet_el = item.select_one(".b_caption p")
            if title_el:
                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
                snippet = snippet_el.get_text(strip=True) if snippet_el else ""
                if href.startswith("http"):
                    results.append({"title": title, "snippet": snippet, "url": href})
            if len(results) >= max_results:
                break
        return results
    except ImportError:
        text = resp.text
        results = []
        for m in re.finditer(r'<h2><a[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', text):
            if len(results) >= max_results:
                break
            url = m.group(1)
            title = re.sub(r'<[^>]+>', '', m.group(2))
            results.append({"title": title, "snippet": "", "url": url})
        return results


async def _search_ddg(query: str, max_results: int) -> List[Dict[str, str]]:
    """通过 DuckDuckGo 库搜索"""
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        logger.debug("duckduckgo-search 未安装")
        return []

    import asyncio

    def _do_search():
        with DDGS() as ddgs:
            return [r for i, r in enumerate(ddgs.text(query)) if i < max_results]

    loop = asyncio.get_event_loop()
    raw = await loop.run_in_executor(None, _do_search)
    return [
        {"title": r.get("title", ""), "snippet": r.get("body", ""), "url": r.get("href", "")}
        for r in raw
    ]


def build_datetime_context_block() -> str:
    """构建日期时间上下文块，用于注入到 agent system prompt"""
    now_str = get_current_datetime_str()
    return (
        f"\n## 当前时间\n"
        f"当前北京时间：{now_str}\n"
        f"如果用户询问与日期、时间、近期事件相关的问题，请使用上述日期作为参考。\n"
        f"如果需要查询最新信息（天气、新闻、股价等），请先使用搜索工具获取实时数据。\n"
    )


def build_search_results_block(results: List[Dict[str, str]]) -> str:
    """将搜索结果格式化为可注入 prompt 的文本块"""
    if not results:
        return ""
    lines = ["\n【联网搜索结果】"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        if r.get('snippet'):
            lines.append(f"   {r['snippet']}")
        if r.get('url'):
            lines.append(f"   来源: {r['url']}")
    return "\n".join(lines)


async def fetch_url_content(url: str, max_chars: int = 3000) -> str:
    """
    抓取 URL 的正文内容，提取纯文本。

    Args:
        url: 要抓取的 URL
        max_chars: 最大返回字符数

    Returns:
        str: 页面正文文本，失败时返回空字符串
    """
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }

    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, trust_env=False) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()

        text = resp.text

        # 提取正文：去 HTML 标签
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(text, "html.parser")

            # 移除无用标签
            for tag in soup(["script", "style", "nav", "header", "footer", "aside", "iframe", "noscript"]):
                tag.decompose()

            # 尝试找 article/main 正文区
            main = soup.find("article") or soup.find("main") or soup.find(class_=re.compile(r"(content|article|post|body|text)", re.I))
            if main:
                content = main.get_text(separator="\n", strip=True)
            else:
                content = soup.get_text(separator="\n", strip=True)

        except ImportError:
            # 没有 BeautifulSoup，用正则粗略去标签
            content = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)
            content = re.sub(r'<style[^>]*>.*?</style>', '', content, flags=re.DOTALL | re.IGNORECASE)
            content = re.sub(r'<[^>]+>', ' ', content)
            content = re.sub(r'\s+', ' ', content).strip()

        # 去多余空行
        lines = [l.strip() for l in content.split('\n') if l.strip()]
        content = '\n'.join(lines)

        return content[:max_chars] if content else ""

    except Exception as e:
        logger.debug("抓取 URL 失败 %s: %s", url[:80], e)
        return ""


async def deep_search(query: str, max_results: int = 3, fetch_top: int = 2) -> str:
    """
    深度搜索：搜索 + 自动抓取前 N 条结果的网页正文。
    返回格式化的完整搜索结果块，包含实际内容。

    Args:
        query: 搜索关键词
        max_results: 搜索结果数
        fetch_top: 抓取前几条的正文内容

    Returns:
        str: 格式化的搜索结果 + 正文内容，可直接注入 prompt
    """
    results = await web_search(query, max_results=max_results)
    if not results:
        return ""

    lines = ["\n【联网搜索结果】"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        if r.get('snippet'):
            lines.append(f"   摘要: {r['snippet']}")

    # 并发抓取前 N 条的正文
    import asyncio
    urls_to_fetch = [(i, r) for i, r in enumerate(results[:fetch_top]) if r.get('url')]

    async def _fetch_one(idx, r):
        url = r['url']
        logger.info("抓取搜索结果正文: %s", url[:80])
        content = await fetch_url_content(url, max_chars=2000)
        return idx, r, content

    if urls_to_fetch:
        fetched = await asyncio.gather(*[_fetch_one(i, r) for i, r in urls_to_fetch], return_exceptions=True)
        for item in fetched:
            if isinstance(item, Exception):
                continue
            idx, r, content = item
            if content:
                lines.append(f"\n--- [{r['title']}] 正文内容 ---")
                lines.append(content)
                lines.append("--- 正文结束 ---")

    return "\n".join(lines)


async def assess_output_quality(adapter, task: str, output: str) -> float:
    """
    共享的输出质量评估工具。使用 LLM 对输出进行 0-10 评分。

    Args:
        adapter: LLM adapter 实例（需有 chat 方法）
        task: 原始任务描述
        output: Agent 输出内容

    Returns:
        float: 0-10 的质量评分，评估失败返回 7.0（默认及格分）
    """
    if len(output) < 100:
        return 7.0

    try:
        messages = [
            {"role": "system", "content": "你是质量评估器。评估以下回答的质量，只输出一个数字分数（0-10）。\n评分标准：准确性(3分)、完整性(3分)、条理性(2分)、实用性(2分)。"},
            {"role": "user", "content": f"任务：{task[:500]}\n\n回答：{output[:1000]}\n\n请只输出分数（如 7.5）："},
        ]
        score_text = await adapter.chat(messages, temperature=0.1, max_tokens=10)
        match = re.search(r'(\d+\.?\d*)', score_text)
        if match:
            return min(10.0, max(0.0, float(match.group(1))))
    except Exception as e:
        logger.debug("质量评估跳过: %s", e)
    return 7.0


async def quality_retry(adapter, task: str, messages: list, reply: str,
                        threshold: float = 6.0, max_tokens: int = 2048,
                        **chat_kwargs) -> str:
    """
    质量自评 + 重试工具。评分低于阈值时自动重试一次。

    Args:
        adapter: LLM adapter 实例
        task: 原始任务描述
        messages: 当前消息列表
        reply: 首次生成的回复
        threshold: 质量阈值（低于此分数重试）
        max_tokens: 重试时的 max_tokens
        **chat_kwargs: 传递给 adapter.chat 的其他参数

    Returns:
        str: 最终回复（可能是重试后的改进版本）
    """
    score = await assess_output_quality(adapter, task, reply)
    if score < threshold:
        logger.info("质量评分 %.1f < %.1f，重试一次", score, threshold)
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": f"上次回答质量不足（评分 {score}/10），请改进：更准确、更完整、更有条理。"})
        reply = await adapter.chat(messages, max_tokens=max_tokens, **chat_kwargs)
    return reply


class BaseAgent(ABC):
    """所有 Agent 的抽象基类"""

    # 能力标签子类，子类应覆盖
    capabilities: list = []

    async def on_start(self, node_id: str, config: Dict[str, Any]) -> None:
        """生命周期钩子：节点执行开始前调用。子类可覆盖以注入监控、日志等。"""
        pass

    async def on_end(self, node_id: str, result: Dict[str, Any]) -> None:
        """生命周期钩子：节点执行完成后调用。子类可覆盖以注入监控、清理等。"""
        pass

    @abstractmethod
    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        执行 Agent 节点。
        
        Args:
            node_id: 节点 ID
            config: 节点配置（来自 DAG 定义）
            input_data: 上游节点传入的数据 {source_id: output}
            
        Returns:
            执行结果字典，至少包含 node_id, node_type, status, data
        """
        ...

    async def chat(self, message: str, history: Optional[List[dict]] = None, skills: Optional[List[dict]] = None) -> str:
        """
        聊天模式：支持多轮对话历史。

        默认实现返回 execute() 结果的 data 字段。
        子类可覆盖以支持多轮对话。

        Args:
            message: 用户当前消息
            history: 对话历史 [{"role": "user/agent", "content": "..."}, ...]
            skills: 匹配到的技能列表（用于 Tool Calling 模式）

        Returns:
            Agent 回复文本
        """
        # 合并 self.config（含 max_tokens/timeout 等）和 prompt
        exec_config = dict(getattr(self, 'config', {}) or {})
        exec_config["prompt"] = message
        result = await self.execute(
            node_id="chat",
            config=exec_config,
            input_data=None,
        )
        if result.get("status") == "failed":
            return result.get("error", "执行失败")
        return result.get("data", str(result))

    async def chat_stream(self, message: str, history: Optional[List[dict]] = None, skills: Optional[List[dict]] = None) -> AsyncGenerator[str, None]:
        """
        流式聊天模式：逐 token 生成回复。

        默认实现回退到 chat()，一次性返回完整文本。
        子类可覆盖以实现真正的流式输出。

        Args:
            message: 用户当前消息
            history: 对话历史
            skills: 匹配到的技能列表（用于 Tool Calling 模式）

        Yields:
            增量文本片段（delta）
        """
        # 默认回退：调用 chat() 然后一次性 yield
        reply = await self.chat(message=message, history=history, skills=skills)
        yield reply

    @classmethod
    def agent_type(cls) -> str:
        """返回 Agent 类型标识符，用于匹配 DAG 节点的 type 字段"""
        name = cls.__name__
        if name.endswith("Agent"):
            return name[:-5].lower()
        return name.lower()
