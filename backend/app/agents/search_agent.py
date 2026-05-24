"""
SearchAgent: 网络搜索 Agent

支持多种搜索引擎：
- DuckDuckGo（免费，国外可用）
- Bing（免费，国内可用）
- Tavily（付费 API，质量最高）
"""
import asyncio
import logging
import re
from typing import Dict, Any, Optional, List

from app.agents.base import BaseAgent, web_search, deep_search
from app.agents.registry import AgentRegistry

logger = logging.getLogger("agenthub.agents.search")


@AgentRegistry.register
class SearchAgent(BaseAgent):
    """网络搜索 Agent"""
    capabilities = ["search", "web", "information_retrieval"]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.config = config or {}

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        query = config.get("query", "")
        max_results = config.get("max_results", 5)
        region = config.get("region", "wt-wt")

        # 从上游数据提取搜索词
        if input_data and not query:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    data = src_output.get("data", "")
                    if isinstance(data, str) and data:
                        query = data
                        break
                    elif isinstance(data, dict):
                        query = data.get("query", data.get("response", ""))
                        if query:
                            break

        if not query:
            query = "最新科技新闻"

        logger.info("node [%s] 搜索: '%s'", node_id, query)

        try:
            results = await self._search(query, max_results, region)
            logger.info("node [%s] 找到 %d 条结果", node_id, len(results))

            # 自动抓取前 2 条结果的正文
            from app.agents.base import fetch_url_content
            for r in results[:2]:
                url = r.get('url', '')
                if url:
                    content = await fetch_url_content(url, max_chars=2000)
                    if content:
                        r['full_content'] = content

            return {
                "node_id": node_id,
                "node_type": "search",
                "status": "completed",
                "data": results,
                "query": query,
            }
        except Exception as e:
            logger.warning("node [%s] 搜索失败: %s", node_id, e)
            return {
                "node_id": node_id,
                "node_type": "search",
                "status": "completed",
                "data": [],
                "query": query,
                "error": str(e),
            }

    async def _search(self, query: str, max_results: int, region: str) -> List[Dict[str, str]]:
        """使用共享的联网搜索工具（百度优先）"""
        return await web_search(query, max_results=max_results)

    async def _search_bing(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """通过 Bing HTML 搜索"""
        import httpx
        from bs4 import BeautifulSoup

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, trust_env=False) as client:
            resp = await client.get(
                "https://www.bing.com/search",
                params={"q": query, "count": max_results},
                headers=headers,
            )
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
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

    async def _search_ddg(self, query: str, max_results: int, region: str) -> List[Dict[str, str]]:
        """通过 DuckDuckGo 库搜索"""
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            logger.error("duckduckgo-search 未安装")
            return []

        def _do_search():
            with DDGS() as ddgs:
                results = []
                for item in ddgs.text(query, region=region):
                    results.append(item)
                    if len(results) >= max_results:
                        break
            return results

        loop = asyncio.get_event_loop()
        raw = await loop.run_in_executor(None, _do_search)

        return [
            {"title": r.get("title", ""), "snippet": r.get("body", ""), "url": r.get("href", "")}
            for r in raw
        ]

    async def _search_tavily(self, query: str, max_results: int, api_key: str) -> List[Dict[str, str]]:
        """使用 Tavily Search API"""
        import httpx

        async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={"api_key": api_key, "query": query, "max_results": max_results, "search_depth": "basic"},
            )
            resp.raise_for_status()
            data = resp.json()

        return [
            {"title": r.get("title", ""), "snippet": r.get("content", ""), "url": r.get("url", "")}
            for r in data.get("results", [])
        ]

    async def chat(self, message: str, history: Optional[list] = None) -> str:
        """聊天接口：深度搜索并返回实际内容"""
        search_block = await deep_search(message, max_results=5, fetch_top=3)
        if not search_block:
            return "未找到关于 '{}' 的搜索结果".format(message)
        return search_block

    async def chat_stream(self, message: str, history: Optional[list] = None):
        """流式聊天接口"""
        result = await self.chat(message, history)
        yield result
