"""
多 Agent 自主协商协议

实现「多方案并行生成 → 评分择优 → 对话式辩论」协商模式：
1. 同一任务分发给多个 Agent **并行**执行
2. 收集各 Agent 的方案（proposal）
3. Agent 之间展开**对话式辩论**，互相评审、质疑、改进
4. Orchestrator 对所有方案评分比较
5. 选择最优方案，或将多个方案融合为更优结果

支持:
- 多方案**并行**生成（asyncio.gather）
- 方案评分与择优
- 方案融合（将多个方案的优点合并）
- **对话式多轮辩论**（Agent 之间真正的对话）
- 链式调用（A 的输出作为 B 的输入）
- 文件修改冲突检测
"""
import json
import logging
import uuid
import time
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Callable
from enum import Enum

logger = logging.getLogger("agenthub.negotiation")


class NegotiationStrategy(str, Enum):
    """协商策略"""
    BEST_OF_N = "best_of_n"           # N 选 1 最优
    MERGE = "merge"                    # 融合多个方案
    DEBATE = "debate"                  # 多轮辩论收敛
    CHAIN = "chain"                    # 链式调用


@dataclass
class AgentProposal:
    """Agent 方案"""
    id: str
    agent_type: str
    task: str
    output: str
    score: float = 0.0
    score_details: Dict[str, float] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'agent_type': self.agent_type,
            'task': self.task,
            'output': self.output,
            'score': self.score,
            'score_details': self.score_details,
            'created_at': self.created_at,
        }


@dataclass
class NegotiationResult:
    """协商结果"""
    id: str
    strategy: NegotiationStrategy
    task: str
    proposals: List[AgentProposal]
    winner: Optional[AgentProposal]
    merged_output: Optional[str]
    conflict_files: List[Dict[str, Any]]
    rounds: int
    total_tokens: int
    duration_ms: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'strategy': self.strategy.value,
            'task': self.task,
            'proposals': [p.to_dict() for p in self.proposals],
            'winner': self.winner.to_dict() if self.winner else None,
            'merged_output': self.merged_output,
            'conflict_files': self.conflict_files,
            'rounds': self.rounds,
            'total_tokens': self.total_tokens,
            'duration_ms': self.duration_ms,
        }


PROPOSAL_SCORING_PROMPT = """你是一个方案评审专家。请对以下多个 Agent 方案进行评分和比较。

任务描述: {task}

各方案:
{proposals_text}

评分维度（每项 1-10 分）:
1. correctness（正确性）: 方案是否正确解决了问题
2. completeness（完整性）: 方案是否覆盖了所有要求
3. quality（质量）: 代码/文档质量、可维护性
4. efficiency（效率）: 方案的简洁性和执行效率

请输出 JSON 格式（数组，每个元素对应一个方案）:
[
  {{"proposal_index": 0, "correctness": 8, "completeness": 7, "quality": 8, "efficiency": 7, "overall": 7.5, "reasoning": "评分理由"}},
  {{"proposal_index": 1, "correctness": 6, "completeness": 8, "quality": 6, "efficiency": 5, "overall": 6.25, "reasoning": "评分理由"}}
]

只返回 JSON。
"""

MERGE_PROMPT = """你是一个方案融合专家。请将以下多个方案的优点融合为一个更优的方案。

任务描述: {task}

各方案:
{proposals_text}

要求:
1. 取各方案之长，避各方案之短
2. 生成一个完整、高质量的最终方案
3. 如果方案涉及代码，请给出完整可运行的代码

请输出融合后的最终方案（直接输出内容，不要用 JSON 包裹）。
"""

CONFLICT_DETECTION_PROMPT = """请分析以下多个 Agent 的输出，检测是否存在文件修改冲突。

各 Agent 输出:
{outputs_text}

请输出 JSON 格式:
{{
  "has_conflicts": true/false,
  "conflicts": [
    {{
      "file_path": "冲突文件路径",
      "agents": ["agent1", "agent2"],
      "description": "冲突描述"
    }}
  ]
}}

只返回 JSON。
"""

# 对话式辩论 prompt - 更自然的对话风格
DEBATE_REVIEW_PROMPT = """你是 {reviewer_agent}，正在参与一场关于以下任务的多 Agent 协商讨论。

任务: {task}

你的初始方案:
{my_output}

其他 Agent 的方案:
{others_output}

{history_text}

请你以对话方式回应：
1. 先简短评价其他方案（2-3句话）
2. 指出你认为的关键差异点
3. 吸收好的想法，指出问题所在
4. 给出你改进后的完整方案

要求：
- 用自然的对话口吻，像是在会议室讨论
- 先思考再回答，展示你的分析过程
- 改进方案要完整，不要只说"参考了X的方案"
"""


# 任务类型 → Agent 组合预设
TASK_TYPE_PRESETS = {
    "frontend": ["code", "llm"],
    "backend": ["code", "llm"],
    "fullstack": ["code", "llm", "research"],
    "research": ["research", "llm", "summarizer"],
    "content": ["contentwriter", "llm", "translator"],
    "data": ["dataanalysis", "llm"],
    "translate": ["translator", "llm"],
    "deploy": ["deploy", "code"],
}


def auto_select_agents(task_description: str, min_agents: int = 2) -> List[str]:
    """根据任务描述自动选择合适的 Agent 组合（基于能力标签匹配）"""
    from app.agents.registry import AgentRegistry

    # 提取任务关键词
    keywords = task_description.lower()
    task_keywords = []
    keyword_map = {
        "代码": ["code_generation", "frontend", "backend"],
        "前端": ["frontend", "html", "css", "javascript"],
        "后端": ["backend", "python"],
        "页面": ["frontend", "html", "css"],
        "网站": ["frontend", "html", "css", "javascript"],
        "分析": ["analysis", "data", "research"],
        "翻译": ["translate", "multilingual"],
        "写": ["writing", "content"],
        "搜索": ["search", "web"],
        "研究": ["research", "analysis"],
        "部署": ["deploy"],
        "数据": ["data", "analysis", "statistics"],
        "摘要": ["summary"],
        "code": ["code_generation"],
        "frontend": ["frontend", "html", "css"],
        "backend": ["backend"],
        "research": ["research"],
        "translate": ["translate"],
        "deploy": ["deploy"],
    }
    for trigger, caps in keyword_map.items():
        if trigger in keywords:
            task_keywords.extend(caps)

    if not task_keywords:
        task_keywords = ["general", "chat"]

    # 匹配 Agent
    matched = AgentRegistry.match_for_task(task_keywords)

    # 确保至少有 min_agents 个
    if len(matched) < min_agents:
        for fallback in ["llm", "code", "research"]:
            if fallback not in matched:
                matched.append(fallback)
            if len(matched) >= min_agents:
                break

    return matched[:4]  # 最多 4 个


class NegotiationProtocol:
    """多 Agent 协商协议"""

    def __init__(self, adapter=None, quality_threshold: float = 6.0):
        self.adapter = adapter  # 如果为 None，评分/融合时会延迟创建
        self.quality_threshold = quality_threshold
        self._adapter_resolved = adapter is not None

    async def _get_adapter(self):
        """延迟解析 adapter，从 DB 获取 LLM 配置"""
        if self.adapter is not None:
            return self.adapter
        from app.adapters import create_adapter
        config = await self._resolve_default_llm_config()
        self.adapter = create_adapter(config)
        self._adapter_resolved = True
        return self.adapter

    async def _resolve_default_llm_config(self) -> dict:
        """从 DB 解析默认 LLM 配置"""
        from app.database import async_session
        from app.utils.config_resolve import resolve_default_llm_config

        async with async_session() as db:
            return await resolve_default_llm_config(db)

    async def _resolve_agent_config(self, agent_type: str) -> dict:
        """从 DB 解析指定 agent 的 LLM 配置"""
        from app.database import async_session
        from app.utils.config_resolve import resolve_agent_config

        async with async_session() as db:
            return await resolve_agent_config(agent_type, db)

    async def negotiate(
        self,
        task: str,
        agent_types: List[str],
        strategy: NegotiationStrategy = NegotiationStrategy.BEST_OF_N,
        execute_fn: Optional[Callable] = None,
        max_rounds: int = 3,
        max_total_tokens: int = 0,
        on_progress: Optional[Callable] = None,
    ) -> NegotiationResult:
        """
        执行多 Agent 协商。

        Args:
            task: 任务描述
            agent_types: 参与协商的 Agent 类型列表
            strategy: 协商策略
            execute_fn: Agent 执行函数 async (agent_type, task) -> dict
            max_rounds: 最大轮次（debate 模式用）
            max_total_tokens: 总 token 预算上限（0=不限制），超出时提前终止
            on_progress: 进度回调 async (event_type, data) -> None

        Returns:
            NegotiationResult
        """
        start_time = time.time()

        if execute_fn is None:
            execute_fn = self._default_execute

        # Token 预算追踪
        total_tokens_used = 0
        budget_exceeded = False

        async def emit(event_type: str, data: dict):
            if on_progress:
                await on_progress(event_type, data)

        async def check_budget():
            nonlocal budget_exceeded
            if max_total_tokens > 0 and total_tokens_used >= max_total_tokens:
                budget_exceeded = True
                await emit('budget_exceeded', {
                    'max_tokens': max_total_tokens,
                    'used_tokens': total_tokens_used,
                    'message': f'Token 预算已用尽 ({total_tokens_used}/{max_total_tokens})，提前终止协商',
                })
                return True
            return False

        await emit('start', {'task': task, 'agent_types': agent_types, 'strategy': strategy.value})

        # Phase 1: 并行收集所有 Agent 方案
        proposals = await self._collect_proposals(task, agent_types, execute_fn, emit)
        # 累计 token
        for p in proposals:
            total_tokens_used += p.score_details.get('tokens_used', 0)
        if await check_budget():
            winner = proposals[0] if proposals else None
            return self._build_result(strategy, task, proposals, winner, None, [], max_rounds, total_tokens_used, start_time, emit)

        # Phase 2: 应用策略
        await emit('phase', {'phase': 'scoring', 'message': '正在评分择优...'})
        if strategy == NegotiationStrategy.BEST_OF_N:
            winner, merged = await self._best_of_n(task, proposals, emit)
        elif strategy == NegotiationStrategy.MERGE:
            winner = None
            merged = await self._merge_proposals(task, proposals, emit)
        elif strategy == NegotiationStrategy.DEBATE:
            winner, merged = await self._debate(task, proposals, execute_fn, max_rounds, emit, check_budget_fn=check_budget)
        elif strategy == NegotiationStrategy.CHAIN:
            winner, merged = await self._chain(task, proposals, execute_fn, emit)
        else:
            winner = proposals[0] if proposals else None
            merged = None

        # Phase 3: 检测冲突
        if not budget_exceeded:
            await emit('phase', {'phase': 'conflict_check', 'message': '正在检测冲突...'})
            conflict_files = await self._detect_conflicts(proposals)
            if conflict_files:
                await emit('conflicts', {'count': len(conflict_files), 'files': [c.get('file_path', '') for c in conflict_files]})
        else:
            conflict_files = []

        return await self._build_result(strategy, task, proposals, winner, merged, conflict_files, max_rounds, total_tokens_used, start_time, emit)

    async def _build_result(self, strategy, task, proposals, winner, merged, conflict_files, max_rounds, total_tokens, start_time, emit):
        """构建并发送协商结果。"""
        duration_ms = (time.time() - start_time) * 1000
        result = NegotiationResult(
            id=str(uuid.uuid4()),
            strategy=strategy,
            task=task,
            proposals=proposals,
            winner=winner,
            merged_output=merged,
            conflict_files=conflict_files,
            rounds=max_rounds,
            total_tokens=total_tokens,
            duration_ms=duration_ms,
        )
        await emit('complete', result.to_dict())
        return result

    async def _collect_proposals(
        self,
        task: str,
        agent_types: List[str],
        execute_fn: Callable,
        emit: Callable = None,
    ) -> List[AgentProposal]:
        """**并行**收集各 Agent 方案"""
        total = len(agent_types)

        # 通知所有 agent 开始
        for idx, agent_type in enumerate(agent_types):
            if emit:
                await emit('agent_start', {
                    'agent_type': agent_type, 'index': idx, 'total': total,
                    'message': f'Agent {agent_type} 正在生成方案...',
                })

        async def run_one(idx: int, agent_type: str):
            from app.utils.circuit_breaker import agent_circuit_breaker

            # 熔断检查
            if not agent_circuit_breaker.is_available(agent_type):
                logger.warning("Agent %s 已熔断，跳过", agent_type)
                if emit:
                    await emit('agent_error', {
                        'agent_type': agent_type, 'index': idx,
                        'error': 'circuit_open', 'message': f'Agent {agent_type} 连续失败过多，暂时跳过',
                    })
                return None

            try:
                result = await execute_fn(agent_type, task, emit=emit, history=None)
                output = result.get('data', '') if isinstance(result, dict) else str(result)
                proposal = AgentProposal(
                    id=str(uuid.uuid4()),
                    agent_type=agent_type,
                    task=task,
                    output=output,
                )
                agent_circuit_breaker.record_success(agent_type)
                if emit:
                    await emit('agent_done', {
                        'agent_type': agent_type, 'index': idx, 'total': total,
                        'output_length': len(output),
                        'message': f'Agent {agent_type} 方案完成 ({len(output)} 字符)',
                    })
                return proposal
            except Exception as e:
                agent_circuit_breaker.record_failure(agent_type)
                logger.warning("Agent %s 提案失败: %s", agent_type, e)
                if emit:
                    await emit('agent_error', {
                        'agent_type': agent_type, 'index': idx,
                        'error': str(e), 'message': f'Agent {agent_type} 失败: {e}',
                    })
                return None

        # 并行执行所有 agent（单个 agent 最多 5 分钟）
        try:
            results = await asyncio.wait_for(
                asyncio.gather(
                    *[run_one(idx, at) for idx, at in enumerate(agent_types)],
                    return_exceptions=True,
                ),
                timeout=300,
            )
        except asyncio.TimeoutError:
            logger.warning("方案收集整体超时 (300s)")
            results = [None] * len(agent_types)

        proposals = [r for r in results if isinstance(r, AgentProposal)]
        return proposals

    async def _best_of_n(
        self,
        task: str,
        proposals: List[AgentProposal],
        emit: Callable = None,
    ) -> tuple:
        """N 选 1 最优"""
        if not proposals:
            return None, None

        if len(proposals) == 1:
            proposals[0].score = 7.0
            return proposals[0], None

        scores = await self._score_proposals(task, proposals)
        score_failed = scores and scores[0].get('_score_failed', False)
        for i, score in enumerate(scores):
            if i < len(proposals):
                proposals[i].score = score.get('overall', 5.0)
                proposals[i].score_details = score
                if emit:
                    await emit('scored', {
                        'agent_type': proposals[i].agent_type,
                        'score': proposals[i].score,
                        'reasoning': score.get('reasoning', ''),
                        'score_failed': score_failed,
                        'failure_reason': score.get('_failure_reason', ''),
                    })

        winner = max(proposals, key=lambda p: p.score)
        if emit:
            await emit('winner', {'agent_type': winner.agent_type, 'score': winner.score, 'message': f'最优方案: {winner.agent_type} (得分 {winner.score:.1f})'})
        return winner, None

    async def _merge_proposals(
        self,
        task: str,
        proposals: List[AgentProposal],
        emit: Callable = None,
    ) -> Optional[str]:
        """融合多个方案"""
        if not proposals:
            return None

        if len(proposals) == 1:
            return proposals[0].output

        if emit:
            await emit('phase', {'phase': 'merging', 'message': f'正在融合 {len(proposals)} 个方案...'})

        proposals_text = "\n\n".join(
            f"【方案 {i + 1}】Agent: {p.agent_type}\n{p.output}"
            for i, p in enumerate(proposals)
        )

        try:
            messages = [
                {"role": "system", "content": MERGE_PROMPT.format(
                    task=task,
                    proposals_text=proposals_text,
                )},
                {"role": "user", "content": "请融合以上方案。"},
            ]
            adapter = await self._get_adapter()
            merged = ""
            async for delta in adapter.chat_stream(messages, max_tokens=4096):
                merged += delta
            if emit:
                await emit('merged', {'length': len(merged), 'message': '方案融合完成'})
            return merged
        except Exception as e:
            logger.error("方案融合失败: %s", e)
            if emit:
                await emit('merge_error', {'error': str(e), 'message': f'融合失败: {e}'})
            best = max(proposals, key=lambda p: p.score)
            return best.output

    async def _debate(
        self,
        task: str,
        proposals: List[AgentProposal],
        execute_fn: Callable,
        max_rounds: int,
        emit: Callable = None,
        check_budget_fn: Callable = None,
    ) -> tuple:
        """对话式多轮辩论：Agent 之间真正的对话交流。

        Args:
            check_budget_fn: 可选的预算检查函数，返回 True 表示预算已用尽应提前终止
        """
        if not proposals:
            return None, None

        if emit:
            await emit('phase', {'phase': 'debate', 'message': f'开始对话式辩论 (最多 {max_rounds} 轮)...'})

        # Round 1: 初始评分
        scores = await self._score_proposals(task, proposals)
        for i, score in enumerate(scores):
            if i < len(proposals):
                proposals[i].score = score.get('overall', 5.0)

        if emit:
            for p in proposals:
                await emit('scored', {
                    'agent_type': p.agent_type, 'score': p.score,
                    'reasoning': p.score_details.get('reasoning', ''),
                })

        # 对话历史：每个 agent 的对话记录
        debate_history: Dict[str, List[dict]] = {p.agent_type: [] for p in proposals}

        # 多轮辩论
        for round_num in range(max(1, max_rounds)):
            # 预算检查：每轮开始前检查
            if check_budget_fn and await check_budget_fn():
                if emit:
                    await emit('debate_early_stop', {'round': round_num, 'reason': 'token_budget_exceeded'})
                break

            if emit:
                await emit('debate_round', {
                    'round': round_num + 1, 'max_rounds': max_rounds,
                    'message': f'辩论第 {round_num + 1} 轮 — Agent 之间正在对话...',
                })

            # 每个 agent 看到其他 agent 的方案后进行回应
            async def debate_one(proposal: AgentProposal, idx: int):
                # 截断其他方案输出，避免 prompt 过长（增加到 4000 字符）
                others_output = "\n\n".join(
                    f"【{p.agent_type} 的方案】(评分 {p.score:.1f})\n{p.output[:4000]}"
                    for j, p in enumerate(proposals) if j != idx
                )

                # 构建历史文本（增加到 500 字符）
                history_text = ""
                history = debate_history.get(proposal.agent_type, [])
                if history:
                    history_text = "\n\n## 之前的讨论记录:\n"
                    for msg in history[-6:]:  # 只保留最近 3 轮对话
                        role = "你" if msg['role'] == 'assistant' else "其他 Agent"
                        history_text += f"\n{role}: {msg['content'][:500]}...\n"

                review_prompt = DEBATE_REVIEW_PROMPT.format(
                    reviewer_agent=proposal.agent_type,
                    task=task,
                    my_output=proposal.output[:4000],
                    others_output=others_output,
                    history_text=history_text,
                )

                logger.info("[debate] 发送 debate_agent 事件: round=%d, agent=%s, emit=%s",
                            round_num + 1, proposal.agent_type, emit is not None)
                if emit:
                    await emit('debate_agent', {
                        'round': round_num + 1,
                        'agent_type': proposal.agent_type,
                        'message': f'{proposal.agent_type} 正在审阅其他方案并回应...',
                    })

                try:
                    # 传递历史消息和 emit 给 agent（真正的对话 + 流式输出）
                    # 使用 asyncio.wait_for 防止某个 agent 卡住整个辩论
                    result = await asyncio.wait_for(
                        execute_fn(
                            proposal.agent_type,
                            review_prompt,
                            emit=emit,
                            history=history if history else None,
                        ),
                        timeout=300,  # 单个 agent 最多 5 分钟
                    )
                    improved = result.get('data', '') if isinstance(result, dict) else str(result)
                    if not improved:
                        improved = f"[{proposal.agent_type} 未能生成回应]"
                    # 记录对话历史
                    debate_history[proposal.agent_type].append({
                        'role': 'user', 'content': review_prompt,
                    })
                    debate_history[proposal.agent_type].append({
                        'role': 'assistant', 'content': improved,
                    })
                    proposal.output = improved
                    logger.info("[debate] 发送 debate_response 事件: round=%d, agent=%s, content_len=%d",
                                round_num + 1, proposal.agent_type, len(improved))
                    if emit:
                        await emit('debate_response', {
                            'round': round_num + 1,
                            'agent_type': proposal.agent_type,
                            'content': improved,
                            'message': f'{proposal.agent_type} 回应完成',
                        })
                except asyncio.TimeoutError:
                    logger.warning("辩论轮次 %s Agent %s 超时", round_num, proposal.agent_type)
                    if emit:
                        await emit('debate_response', {
                            'round': round_num + 1,
                            'agent_type': proposal.agent_type,
                            'content': f"[{proposal.agent_type} 回应超时]",
                            'message': f'{proposal.agent_type} 超时',
                        })
                except Exception as e:
                    logger.warning("辩论轮次 %s Agent %s 失败: %s", round_num, proposal.agent_type, e)
                    if emit:
                        await emit('debate_response', {
                            'round': round_num + 1,
                            'agent_type': proposal.agent_type,
                            'content': f"[{proposal.agent_type} 执行失败: {e}]",
                            'message': f'{proposal.agent_type} 失败: {e}',
                        })

            # 并行执行辩论
            await asyncio.gather(
                *[debate_one(p, i) for i, p in enumerate(proposals)],
                return_exceptions=True,
            )

        # 最终评分
        if emit:
            await emit('phase', {'phase': 'final_scoring', 'message': '最终评分中...'})

        scores = await self._score_proposals(task, proposals)
        for i, score in enumerate(scores):
            if i < len(proposals):
                proposals[i].score = score.get('overall', 5.0)
                proposals[i].score_details = score
                if emit:
                    await emit('scored', {
                        'agent_type': proposals[i].agent_type,
                        'score': proposals[i].score,
                        'reasoning': score.get('reasoning', ''),
                    })

        winner = max(proposals, key=lambda p: p.score)
        if emit:
            await emit('winner', {
                'agent_type': winner.agent_type, 'score': winner.score,
                'message': f'辩论结束，最优方案: {winner.agent_type} (得分 {winner.score:.1f})',
            })
        return winner, None

    async def _chain(
        self,
        task: str,
        proposals: List[AgentProposal],
        execute_fn: Callable = None,
        emit: Callable = None,
    ) -> tuple:
        """链式调用：A 的输出作为 B 的输入"""
        if not proposals:
            return None, None

        if execute_fn is None:
            execute_fn = self._default_execute

        if emit:
            await emit('phase', {'phase': 'chain', 'message': f'开始链式调用 ({len(proposals)} 步)...'})

        current_output = proposals[0].output
        for i in range(1, len(proposals)):
            if emit:
                await emit('chain_step', {'step': i + 1, 'total': len(proposals), 'agent_type': proposals[i].agent_type, 'message': f'步骤 {i + 1}: {proposals[i].agent_type} 处理中...'})
            chain_prompt = (
                f"原始任务: {task}\n\n"
                f"前一步骤的输出:\n{current_output}\n\n"
                f"请基于以上输出继续完善。直接输出结果。"
            )
            try:
                result = await asyncio.wait_for(
                    execute_fn(proposals[i].agent_type, chain_prompt, emit=emit, history=None),
                    timeout=300,
                )
                output = result.get('data', '') if isinstance(result, dict) else str(result)
                if output:
                    current_output = output
                    proposals[i].output = output
                    proposals[i].task = chain_prompt
                else:
                    logger.warning("[Chain] Agent %s 返回空输出，保留前一步结果", proposals[i].agent_type)
            except asyncio.TimeoutError:
                logger.warning("[Chain] Agent %s 超时 (300s)，保留前一步结果", proposals[i].agent_type)
                if emit:
                    await emit('agent_error', {
                        'agent_type': proposals[i].agent_type,
                        'error': 'timeout',
                        'message': f'Agent {proposals[i].agent_type} 链式执行超时',
                    })
            except Exception as e:
                logger.warning("[Chain] Agent %s 执行失败: %s，保留前一步结果", proposals[i].agent_type, e)
                if emit:
                    await emit('agent_error', {
                        'agent_type': proposals[i].agent_type,
                        'error': str(e),
                        'message': f'Agent {proposals[i].agent_type} 链式执行失败: {e}',
                    })

        winner = proposals[-1]
        if emit:
            await emit('winner', {'agent_type': winner.agent_type, 'score': winner.score, 'message': f'链式调用完成，最终方案: {winner.agent_type}'})
        return winner, current_output

    async def _score_proposals(
        self,
        task: str,
        proposals: List[AgentProposal],
    ) -> List[Dict[str, Any]]:
        """对所有方案进行评分"""
        if not proposals:
            return []

        proposals_text = "\n\n".join(
            f"【方案 {i}】Agent: {p.agent_type}\n{p.output}"
            for i, p in enumerate(proposals)
        )

        try:
            messages = [
                {"role": "system", "content": PROPOSAL_SCORING_PROMPT.format(
                    task=task,
                    proposals_text=proposals_text,
                )},
                {"role": "user", "content": "请评分。"},
            ]
            adapter = await self._get_adapter()
            response = await adapter.chat(messages, max_tokens=2048)
            return self._parse_scores(response, len(proposals))
        except Exception as e:
            logger.warning("方案评分失败: %s，使用降级分数", e)
            return [{'overall': 5.0, '_score_failed': True, '_failure_reason': str(e)} for _ in proposals]

    def _parse_scores(self, response: str, expected_count: int) -> List[Dict[str, Any]]:
        """解析评分结果"""
        import re
        json_str = response.strip()

        # 移除 markdown 代码块
        if json_str.startswith("```"):
            lines = json_str.split("\n")
            start = 0
            for i, line in enumerate(lines):
                if line.strip().startswith("```"):
                    start = i + 1
                    break
            json_str = "\n".join(lines[start:])
            if json_str.endswith("```"):
                json_str = json_str[:-3].strip()

        # 尝试直接解析
        try:
            parsed = json.loads(json_str)
            if isinstance(parsed, list) and len(parsed) == expected_count:
                return parsed
        except json.JSONDecodeError:
            pass

        # 尝试从文本中提取 JSON 数组
        try:
            # 查找第一个 [ 和最后一个 ]
            start = json_str.find('[')
            end = json_str.rfind(']')
            if start != -1 and end != -1 and end > start:
                extracted = json_str[start:end + 1]
                parsed = json.loads(extracted)
                if isinstance(parsed, list) and len(parsed) == expected_count:
                    return parsed
        except json.JSONDecodeError:
            pass

        # 尝试逐行解析 JSON 对象
        try:
            objects = []
            for line in json_str.split('\n'):
                line = line.strip()
                if line.startswith('{') and line.endswith('}'):
                    objects.append(json.loads(line))
            if len(objects) == expected_count:
                return objects
        except json.JSONDecodeError:
            pass

        logger.warning("评分结果解析失败，使用降级分数")
        return [{'overall': 5.0, '_score_failed': True, '_failure_reason': 'json_parse_error'} for _ in range(expected_count)]

    async def _detect_conflicts(
        self,
        proposals: List[AgentProposal],
    ) -> List[Dict[str, Any]]:
        """检测文件修改冲突"""
        if len(proposals) < 2:
            return []

        outputs_text = "\n\n".join(
            f"【{p.agent_type} 的输出】\n{p.output}"
            for p in proposals
        )

        try:
            messages = [
                {"role": "system", "content": CONFLICT_DETECTION_PROMPT.format(
                    outputs_text=outputs_text,
                )},
                {"role": "user", "content": "请检测冲突。"},
            ]
            adapter = await self._get_adapter()
            response = await adapter.chat(messages, max_tokens=1024)

            json_str = response.strip()
            if json_str.startswith("```"):
                lines = json_str.split("\n")
                start = 0
                for i, line in enumerate(lines):
                    if line.strip().startswith("```"):
                        start = i + 1
                        break
                json_str = "\n".join(lines[start:])
                if json_str.endswith("```"):
                    json_str = json_str[:-3].strip()

            parsed = json.loads(json_str)
            return parsed.get('conflicts', [])
        except Exception:
            return []

    async def _default_execute(
        self,
        agent_type: str,
        task: str,
        emit: Callable = None,
        history: List[dict] = None,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """默认的 Agent 执行函数，支持流式输出、历史消息和重试"""
        import random as _random
        from app.agents.registry import AgentRegistry

        agent_cls = AgentRegistry.get(agent_type)
        if agent_cls is None:
            return {'status': 'failed', 'error': f'Agent {agent_type} not found', 'data': ''}

        config = await self._resolve_agent_config(agent_type)
        config['max_tokens'] = max(config.get('max_tokens', 0), 16384)
        config['timeout'] = max(config.get('timeout', 0), 600)
        logger.info("[_default_execute] Agent %s config: max_tokens=%s, timeout=%s, base_url=%s",
                    agent_type, config.get('max_tokens'), config.get('timeout'), config.get('base_url', 'default'))

        last_error = None
        for attempt in range(max_retries + 1):
            agent = agent_cls(config=config)
            full_reply = ""
            chunk_count = 0
            last_emit_len = 0
            stream_error = None

            try:
                async for delta in agent.chat_stream(task, history=history):
                    full_reply += delta
                    chunk_count += 1
                    if emit and (len(full_reply) - last_emit_len >= 20 or delta in ('。', '\n', '！', '？', '.', '!', '?')):
                        await emit('agent_content', {
                            'agent_type': agent_type,
                            'content': full_reply,
                            'delta': delta,
                            'done': False,
                        })
                        last_emit_len = len(full_reply)
            except Exception as e:
                stream_error = e
                logger.warning("[Stream] Agent %s 流式输出中断 (尝试 %d/%d, 已接收 %d chunks, %d chars): %s",
                               agent_type, attempt + 1, max_retries + 1, chunk_count, len(full_reply), e)

            # 成功或有足够内容 → 不重试
            if not stream_error or len(full_reply) > 100:
                break

            # 可重试的错误：连接/超时/5xx
            last_error = stream_error
            if attempt < max_retries:
                wait = (2 ** attempt) + _random.uniform(0, 1)
                logger.info("[_default_execute] Agent %s 重试 %d/%d，等待 %.1fs", agent_type, attempt + 1, max_retries, wait)
                if emit:
                    await emit('agent_content', {
                        'agent_type': agent_type,
                        'content': f'[重试中... 第{attempt+1}次]',
                        'delta': '',
                        'done': False,
                    })
                await asyncio.sleep(wait)

        # 无论成功还是失败，都发送最终内容（确保前端收到 done 信号）
        if emit:
            error_suffix = f"\n\n[流式输出中断: {stream_error}]" if stream_error else ""
            await emit('agent_content', {
                'agent_type': agent_type,
                'content': full_reply + error_suffix,
                'delta': '',
                'done': True,
            })

        if stream_error and not full_reply:
            logger.warning("Agent %s 执行完全失败 (重试 %d 次后): %s", agent_type, max_retries, stream_error)
            return {'status': 'failed', 'error': str(stream_error), 'data': ''}

        logger.info("[Stream] Agent %s done, total_chunks=%d, content_len=%d, retries=%d, error=%s",
                    agent_type, chunk_count, len(full_reply), attempt, stream_error)
        return {'status': 'success', 'data': full_reply}
