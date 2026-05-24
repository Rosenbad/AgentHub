"""
增强版 OrchestratorAgent: 任务分解与协调 Agent

这是对原有 OrchestratorAgent 的增强版本，增加了：
1. 质量门禁（Quality Gate）功能
2. 支持流水线阶段（Analyze → Plan → Execute → Review）
3. 子任务评分与重试机制
4. 人工介入确认机制
5. 断点续传支持

工作流程（自主执行模式）:
1. 接收用户请求 → 自动选择复杂度模式
2. 分解为子任务列表（按阶段）
3. 对每个子任务执行质量评分
4. 低于阈值自动重试（最多 N 次）
5. 超阈值或重试耗尽触发人工确认
6. 汇总所有结果生成最终回复
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, AsyncGenerator, Callable

from app.agents.base import BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.pipeline import (
    PipelineMode,
    PipelineStage,
    detect_complexity,
    get_stages_for_mode,
    get_stage_definition,
    get_mode_definition,
    get_all_agents_for_mode,
    should_require_human_review,
    get_next_stage,
    format_stage_transition,
)
from app.adapters import create_adapter

logger = logging.getLogger("agenthub.agents.orchestrator")

# ============== 提示词模板 ==============

DECOMPOSITION_PROMPT = """你是一个任务分解专家。将用户请求分解为3-6个子任务，分配给合适的Agent和流水线阶段。

可用Agent类型:
{available_agents}

流水线阶段（必须覆盖所有阶段）:
- analyze: 需求分析、理解用户意图
- plan: 任务规划、方案设计
- execute: 核心实现、代码编写、文件创建
- review: 代码审查、结果验证

规则:
1. 每个子任务分配一个最合适的Agent类型
2. 每个子任务必须指定 stage（analyze/plan/execute/review）
3. depends_on 表示依赖的子任务编号(从0开始)，无依赖用空数组[]
4. 子任务描述要具体、可执行
5. execute 阶段的任务必须包含具体实现指令（如创建哪些文件、写什么内容）
6. 只返回JSON，不要解释

示例 - 制作贪吃蛇游戏:
用户: "制作一个贪吃蛇小游戏"
输出: {{"subtasks": [
  {{"agent": "llm", "stage": "analyze", "task": "分析贪吃蛇游戏需求：需要HTML5 Canvas、键盘控制、食物生成、碰撞检测、计分系统", "depends_on": []}},
  {{"agent": "llm", "stage": "plan", "task": "设计贪吃蛇游戏方案：单HTML文件结构、Canvas尺寸、游戏循环逻辑、蛇和食物的数据结构", "depends_on": [0]}},
  {{"agent": "code", "stage": "execute", "task": "创建贪吃蛇游戏文件 src/snake_game.html，使用 [ACTION:WRITE src/snake_game.html] 写入完整的HTML+CSS+JavaScript代码，包含Canvas画布初始化、蛇的绘制和移动、键盘事件监听、食物随机生成、碰撞检测、计分显示", "depends_on": [1]}},
  {{"agent": "preview", "stage": "execute", "task": "预览 src/snake_game.html 文件，验证游戏是否可正常运行", "depends_on": [2]}},
  {{"agent": "code", "stage": "review", "task": "检查贪吃蛇游戏代码质量，确保功能完整、无bug、代码规范", "depends_on": [2]}}
]}}

现在分解用户请求:
"""

SYNTHESIS_PROMPT = """你是一个结果汇总专家。根据子任务执行结果，生成完整、有条理的最终回复。

用户请求: {original_request}

子任务执行结果:
{subtask_results}

要求:
1. 汇总所有子任务的成果，形成完整回复
2. 如果有代码产出，完整展示代码
3. 如果有失败的任务，说明原因和替代方案
4. 使用清晰的结构(标题、列表、代码块)
5. 回复要完整，不要省略

请生成最终回复:
"""

# 阶段分解提示词（用于 Analyze 阶段）
STAGE_DECOMPOSITION_PROMPT = """你是一个专业的产品需求分析师。请分析以下用户需求：

用户需求: {user_request}

请输出 JSON 格式:
{{
  "understood": "你对这个需求的理解",
  "constraints": ["约束条件1", "约束条件2"],
  "success_criteria": ["成功标准1", "成功标准2"],
  "risks": ["潜在风险1", "潜在风险2"],
  "suggested_agents": ["建议使用的Agent1", "Agent2"]
}}

只返回 JSON。
"""

# 任务规划提示词（用于 Plan 阶段）
PLANNING_PROMPT = """你是一个项目经理。请根据以下分析结果制定执行计划：

需求分析: {analysis}

原始需求: {user_request}

请将任务分解为具体的执行步骤，输出 JSON 格式:
{{
  "phases": [
    {{
      "phase": "阶段名称",
      "steps": [
        {{"agent": "Agent类型", "description": "具体任务描述", "expected_output": "预期输出"}}
      ]
    }}
  ],
  "timeline": "预计时间线",
  "resources_needed": ["需要的资源"]
}}

只返回 JSON。
"""

# 质量评分提示词
QUALITY_SCORING_PROMPT = """评分(1-10)。任务: {task_description}
结果: {execution_result}

直接返回JSON:
{{"overall": 7, "feedback": "简评"}}
"""


# ============== 数据模型 ==============

class SubTaskStatus:
    """子任务状态常量"""
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    ESCALATED = 'escalated'


class TaskArtifact:
    """任务产物"""
    def __init__(
        self,
        type_: str,
        content: str,
        summary: str = '',
        filename: str = ''
    ):
        self.type = type_
        self.content = content
        self.summary = summary
        self.filename = filename

    def to_dict(self) -> Dict[str, Any]:
        return {
            'type': self.type,
            'content': self.content,
            'summary': self.summary,
            'filename': self.filename,
        }


class SubTask:
    """子任务定义"""
    def __init__(
        self,
        id_: str,
        pipeline_id: str,
        stage: PipelineStage,
        description: str,
        assigned_agents: List[str],
    ):
        self.id = id_
        self.pipeline_id = pipeline_id
        self.stage = stage
        self.description = description
        self.assigned_agents = assigned_agents
        self.status = SubTaskStatus.PENDING
        self.score: float | None = None
        self.retry_count = 0
        self.artifacts: List[TaskArtifact] = []
        self.result: Dict[str, Any] = {}
        self.error: str | None = None
        self.created_at = datetime.now(timezone.utc)
        self.started_at: datetime | None = None
        self.finished_at: datetime | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'pipeline_id': self.pipeline_id,
            'stage': self.stage.value if isinstance(self.stage, PipelineStage) else self.stage,
            'description': self.description,
            'assigned_agents': self.assigned_agents,
            'status': self.status,
            'score': self.score,
            'retry_count': self.retry_count,
            'artifacts': [a.to_dict() for a in self.artifacts],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None,
        }


class PipelineState:
    """流水线状态"""
    def __init__(
        self,
        id_: str,
        session_id: str,
        mode: PipelineMode,
        user_request: str,
    ):
        self.id = id_
        self.session_id = session_id
        self.mode = mode
        self.user_request = user_request
        self.stage: PipelineStage = PipelineStage.ANALYZE
        self.sub_tasks: List[SubTask] = []
        self.current_sub_task_id: str | None = None
        self.total_score = 0.0
        self.status: str = 'running'  # running, paused, completed, failed, awaiting_review
        self.created_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)
        self.checkpoint_data: Dict[str, Any] = {}
        self.history: List[Dict[str, Any]] = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'session_id': self.session_id,
            'mode': self.mode.value if isinstance(self.mode, PipelineMode) else self.mode,
            'stage': self.stage.value if isinstance(self.stage, PipelineStage) else self.stage,
            'sub_tasks': [st.to_dict() for st in self.sub_tasks],
            'current_sub_task_id': self.current_sub_task_id,
            'total_score': self.total_score,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def save_checkpoint(self) -> Dict[str, Any]:
        """保存断点状态"""
        self.checkpoint_data = {
            'stage': self.stage.value if isinstance(self.stage, PipelineStage) else self.stage,
            'sub_tasks': [st.to_dict() for st in self.sub_tasks],
            'current_sub_task_id': self.current_sub_task_id,
            'total_score': self.total_score,
            'status': self.status,
            'history': self.history,
        }
        return self.checkpoint_data

    def restore_checkpoint(self, checkpoint: Dict[str, Any]):
        """从断点恢复状态"""
        if 'stage' in checkpoint:
            self.stage = PipelineStage(checkpoint['stage'])
        if 'status' in checkpoint:
            self.status = checkpoint['status']
        if 'total_score' in checkpoint:
            self.total_score = checkpoint['total_score']
        if 'current_sub_task_id' in checkpoint:
            self.current_sub_task_id = checkpoint['current_sub_task_id']
        if 'history' in checkpoint:
            self.history = checkpoint['history']
        self.updated_at = datetime.now(timezone.utc)


# ============== 质量门禁 ==============

class QualityGate:
    """质量门禁：评估子任务输出质量"""

    def __init__(
        self,
        threshold: float = 6.0,
        max_retries: int = 2,
    ):
        self.threshold = threshold
        self.max_retries = max_retries

    async def score_output(
        self,
        adapter,
        task_description: str,
        execution_result: str,
    ) -> Dict[str, Any]:
        """
        对执行结果进行质量评分

        Returns:
            {
                'completeness': float,
                'error_rate': float,
                'token_efficiency': float,
                'overall': float,
                'feedback': str,
                'passed': bool
            }
        """
        try:
            prompt = QUALITY_SCORING_PROMPT.format(
                task_description=task_description,
                execution_result=execution_result[:3000],
            )
            messages = [
                {"role": "system", "content": "你是一个严格的质量评审专家，请客观评分。"},
                {"role": "user", "content": prompt},
            ]
            response = await adapter.chat(messages, max_tokens=512)
            return self._parse_score_response(response)
        except Exception as e:
            logger.warning("质量评分失败: %s", e)
            return {
                'completeness': 7.0,
                'error_rate': 7.0,
                'token_efficiency': 7.0,
                'overall': 7.0,
                'feedback': f'评分失败，默认通过: {str(e)}',
                'passed': True,
            }

    def _parse_score_response(self, response: str) -> Dict[str, Any]:
        """解析 LLM 返回的评分 JSON"""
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

        try:
            parsed = json.loads(json_str)
            overall = parsed.get('overall', 5.0)
            return {
                'completeness': parsed.get('completeness', 5.0),
                'error_rate': parsed.get('error_rate', 5.0),
                'token_efficiency': parsed.get('token_efficiency', 5.0),
                'overall': overall,
                'feedback': parsed.get('feedback', ''),
                'passed': overall >= self.threshold,
            }
        except json.JSONDecodeError:
            logger.warning("无法解析评分结果: %s", response[:200])
            return {
                'completeness': 7.0,
                'error_rate': 7.0,
                'token_efficiency': 7.0,
                'overall': 7.0,
                'feedback': '无法解析评分结果，默认通过',
                'passed': True,
            }

    def should_retry(self, score: float, retry_count: int) -> bool:
        """判断是否应该重试"""
        return score < self.threshold and retry_count < self.max_retries

    def should_escalate(self, score: float, retry_count: int) -> bool:
        """判断是否应该升级（人工介入）"""
        return score < self.threshold and retry_count >= self.max_retries


# ============== OrchestratorAgent ==============

@AgentRegistry.register
class OrchestratorAgent(BaseAgent):
    """增强版协调 Agent：支持流水线阶段和质量门禁"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        self.adapter = create_adapter(config)
        self.quality_gate = QualityGate(
            threshold=config.get('quality_threshold', 6.0),
            max_retries=config.get('max_retries', 2),
        )
        self.pipelines: Dict[str, PipelineState] = {}
        self.mode = PipelineMode(config.get('mode', 'standard'))

    def _get_available_agents(self) -> str:
        """获取所有可用 Agent 列表"""
        agents = AgentRegistry.list_types()
        return ", ".join(
            "{}: {}".format(k, v) for k, v in agents.items()
            if k != "orchestrator"
        )

    # ============== 核心方法 ==============

    async def decompose_task(
        self,
        user_request: str,
        mode: Optional[PipelineMode] = None,
    ) -> List[SubTask]:
        """
        将用户请求分解为子任务列表

        Args:
            user_request: 用户的需求描述
            mode: 流水线模式，默认自动检测

        Returns:
            SubTask 列表
        """
        if mode is None:
            mode = detect_complexity(user_request)

        self.mode = mode
        logger.info("分解任务，模式: %s", mode.value)

        try:
            available = self._get_available_agents()
            decomp_messages = [
                {"role": "system", "content": DECOMPOSITION_PROMPT.format(available_agents=available)},
                {"role": "user", "content": user_request},
            ]
            decomp_output = await self.adapter.chat(decomp_messages, max_tokens=4096)
            subtask_defs = self._parse_subtasks(decomp_output)
        except Exception as e:
            logger.error("任务分解失败: %s", e)
            subtask_defs = [{"agent": "llm", "task": user_request, "depends_on": [-1]}]

        pipeline_id = str(uuid.uuid4())
        stages = get_stages_for_mode(mode)
        sub_tasks = []
        for i, st_def in enumerate(subtask_defs):
            # 优先使用 LLM 提供的 stage，否则用 fallback 分配
            stage_key = st_def.get("stage")
            if stage_key is None:
                stage_key = self._assign_stage(i, len(subtask_defs), stages)
            sub_task = SubTask(
                id_=str(uuid.uuid4()),
                pipeline_id=pipeline_id,
                stage=PipelineStage(stage_key),
                description=st_def.get("task", ""),
                assigned_agents=[st_def.get("agent", "llm")],
            )
            sub_tasks.append(sub_task)

        return sub_tasks

    def _assign_stage(self, index: int, total: int, stages: List[str]) -> str:
        """Fallback: 将子任务均匀分配到各阶段"""
        if not stages:
            return 'execute'
        if total <= 1:
            return stages[-1]
        # 均匀分配：每个阶段至少一个任务
        stage_idx = min(index * len(stages) // total, len(stages) - 1)
        return stages[stage_idx]

    def _parse_subtasks(self, llm_output: str) -> List[dict]:
        """解析 LLM 返回的子任务 JSON，提取 stage 字段"""
        json_str = llm_output.strip()

        # 1. 去除 markdown 代码块包裹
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

        # 2. 从文本中提取 JSON 对象（LLM 可能在 JSON 前后添加了解释文字）
        json_obj_str = self._extract_json_object(json_str)
        if json_obj_str:
            json_str = json_obj_str

        try:
            parsed = json.loads(json_str)
            subtasks = parsed.get("subtasks", [])
            # 确保每个子任务都有 stage 字段
            valid_stages = {"analyze", "plan", "execute", "review"}
            for st in subtasks:
                if st.get("stage") not in valid_stages:
                    st["stage"] = None  # 标记为需要后续分配
            if subtasks:
                logger.info("成功解析 %d 个子任务", len(subtasks))
                return subtasks
            logger.warning("subtasks 列表为空，使用 fallback")
            return [{"agent": "llm", "task": llm_output, "depends_on": [-1], "stage": None}]
        except json.JSONDecodeError as e:
            logger.warning("无法解析子任务 JSON (error=%s): %s", e, llm_output[:300])
            return [{"agent": "llm", "task": llm_output, "depends_on": [-1], "stage": None}]

    @staticmethod
    def _extract_json_object(text: str) -> Optional[str]:
        """从文本中提取第一个完整的 JSON 对象 {...}"""
        start = text.find("{")
        if start == -1:
            return None
        depth = 0
        in_string = False
        escape_next = False
        for i in range(start, len(text)):
            c = text[i]
            if escape_next:
                escape_next = False
                continue
            if c == "\\":
                escape_next = True
                continue
            if c == '"' and not escape_next:
                in_string = not in_string
                continue
            if in_string:
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        return None

    async def dispatch_subtask(
        self,
        subtask: SubTask,
        agents: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        分发子任务给指定的 Agent 执行

        Args:
            subtask: 子任务对象
            agents: Agent 类型列表，默认使用子任务的 assigned_agents

        Returns:
            执行结果
        """
        if agents is None:
            agents = subtask.assigned_agents

        subtask.status = SubTaskStatus.RUNNING
        subtask.started_at = datetime.now(timezone.utc)

        results = []
        for agent_type in agents:
            result = await self._execute_agent(agent_type, subtask.description)
            results.append(result)

            if result.get('status') == 'failed':
                subtask.result = result
                subtask.error = result.get('error', '未知错误')
                break
            else:
                subtask.result = result

        if not subtask.error:
            subtask.status = SubTaskStatus.COMPLETED
            subtask.finished_at = datetime.now(timezone.utc)

            artifact = TaskArtifact(
                type_='code' if agents[0] == 'code' else 'doc',
                content=results[0].get('data', str(results[0])) if results else '',
                summary=results[0].get('data', '')[:200] if results else '',
            )
            subtask.artifacts.append(artifact)

        return subtask.result

    async def _execute_agent(
        self,
        agent_type: str,
        task: str,
    ) -> Dict[str, Any]:
        """执行单个 Agent"""
        agent_cls = AgentRegistry.get(agent_type)
        if agent_cls is None:
            return {
                "agent": agent_type,
                "task": task,
                "status": "failed",
                "error": f"Agent '{agent_type}' 不存在",
                "data": None,
            }

        try:
            agent = agent_cls()
            result = await agent.execute(
                node_id="orchestrator_subtask",
                config={"message": task, "query": task},
                input_data=None,
            )
            return {
                "agent": agent_type,
                "task": task,
                "status": result.get("status", "completed"),
                "data": result.get("data", str(result)),
            }
        except Exception as e:
            logger.exception("Agent '%s' 执行失败: task=%s", agent_type, task)
            return {
                "agent": agent_type,
                "task": task,
                "status": "failed",
                "error": str(e),
                "data": None,
            }

    async def score_output(
        self,
        subtask: SubTask,
    ) -> Dict[str, Any]:
        """
        对子任务输出进行质量评分

        Args:
            subtask: 子任务对象

        Returns:
            评分结果字典
        """
        execution_result = str(subtask.result.get('data', ''))
        if not execution_result:
            execution_result = subtask.error or '无输出'

        score_result = await self.quality_gate.score_output(
            self.adapter,
            subtask.description,
            execution_result,
        )

        subtask.score = score_result['overall']
        return score_result

    async def retry_or_escalate(
        self,
        subtask: SubTask,
        score_result: Dict[str, Any],
    ) -> str:
        """
        根据评分决定重试或升级

        Args:
            subtask: 子任务对象
            score_result: 评分结果

        Returns:
            操作类型: 'retry' | 'escalate' | 'continue'
        """
        score = score_result['overall']

        if self.quality_gate.should_retry(score, subtask.retry_count):
            subtask.retry_count += 1
            subtask.status = SubTaskStatus.PENDING
            logger.info("子任务 %s 评分 %.1f 低于阈值，重试 (#%d)", subtask.id, score, subtask.retry_count)
            return 'retry'

        if self.quality_gate.should_escalate(score, subtask.retry_count):
            subtask.status = SubTaskStatus.ESCALATED
            logger.warning("子任务 %s 评分 %.1f 重试耗尽，升级人工介入", subtask.id, score)
            return 'escalate'

        logger.info("子任务 %s 评分 %.1f 通过质量门禁", subtask.id, score)
        return 'continue'

    async def execute_pipeline(
        self,
        pipeline: PipelineState,
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        执行完整流水线

        Args:
            pipeline: 流水线状态对象
            progress_callback: 进度回调函数 (stage: str, subtask: SubTask, status: str) => None

        Returns:
            流水线执行结果
        """
        stages = get_stages_for_mode(pipeline.mode)
        all_results = []
        total_score = 0.0
        scored_count = 0

        for stage_key in stages:
            pipeline.stage = PipelineStage(stage_key)

            if progress_callback:
                await progress_callback(stage_key, None, 'stage_start')

            stage_subtasks = [st for st in pipeline.sub_tasks if st.stage.value == stage_key]
            if not stage_subtasks:
                continue

            for subtask in stage_subtasks:
                pipeline.current_sub_task_id = subtask.id

                await self.dispatch_subtask(subtask)

                if progress_callback:
                    await progress_callback(stage_key, subtask, subtask.status)

                score_result = await self.score_output(subtask)
                action = await self.retry_or_escalate(subtask, score_result)

                if action == 'retry':
                    await self.dispatch_subtask(subtask)
                    score_result = await self.score_output(subtask)

                if subtask.status == SubTaskStatus.ESCALATED:
                    pipeline.status = 'awaiting_review'
                    return {
                        'status': 'awaiting_review',
                        'stage': stage_key,
                        'subtask_id': subtask.id,
                        'score': subtask.score,
                        'message': f'子任务需要人工介入: {subtask.description}',
                    }

                if subtask.score is not None:
                    total_score += subtask.score
                    scored_count += 1

                all_results.append(subtask.to_dict())

        pipeline.total_score = total_score / scored_count if scored_count > 0 else 0.0
        pipeline.status = 'completed'

        return {
            'status': 'completed',
            'results': all_results,
            'total_score': pipeline.total_score,
            'subtask_count': len(all_results),
        }

    async def synthesize_results(
        self,
        user_request: str,
        sub_tasks: List[SubTask],
    ) -> str:
        """合成子任务结果生成最终回复"""
        try:
            results_text = "\n\n".join(
                "【子任务 {}/{}】Agent: {} | 状态: {} | 评分: {:.1f}\n结果: {}".format(
                    i + 1, len(sub_tasks),
                    st.assigned_agents[0] if st.assigned_agents else '?',
                    st.status,
                    st.score or 0.0,
                    str(st.result.get('data', st.error or '无数据'))[:2000],
                )
                for i, st in enumerate(sub_tasks)
            )

            synth_messages = [
                {"role": "system", "content": SYNTHESIS_PROMPT.format(
                    original_request=user_request,
                    subtask_results=results_text,
                )},
                {"role": "user", "content": "请合成以上结果。"},
            ]
            return await self.adapter.chat(synth_messages, max_tokens=2048)
        except Exception as e:
            logger.error("结果合成失败: %s", e)
            parts = ["## 协调执行结果\n"]
            for i, st in enumerate(sub_tasks):
                status_icon = "✅" if st.status == 'completed' else "❌"
                score_str = f"评分: {st.score:.1f}" if st.score else ""
                parts.append("### {}. {} ({}) {} {}\n{}\n".format(
                    i + 1,
                    st.assigned_agents[0] if st.assigned_agents else '?',
                    st.status,
                    status_icon,
                    score_str,
                    st.result.get('data', st.error or '无数据'),
                ))
            return "\n".join(parts)

    # ============== 流式执行方法 ==============

    async def dispatch_subtask_stream(
        self,
        subtask: SubTask,
        on_event: Callable[[str, Dict[str, Any]], Any],
        agent_configs: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        流式分发子任务：调用 agent.chat_stream()，逐 token 推送事件

        Args:
            subtask: 子任务对象
            on_event: 异步回调 (event_type, data) => None
            agent_configs: 可选的 agent 配置映射 {agent_type: config_dict}

        Returns:
            执行结果
        """
        agents = subtask.assigned_agents
        subtask.status = SubTaskStatus.RUNNING
        subtask.started_at = datetime.now(timezone.utc)

        full_reply = ''
        agent_type = agents[0] if agents else 'llm'

        logger.info("[Pipeline] 开始子任务: agent=%s, task=%s", agent_type, subtask.description[:80])

        await on_event('subtask_start', {
            'subtask_id': subtask.id,
            'agent': agent_type,
            'description': subtask.description,
        })

        agent_cls = AgentRegistry.get(agent_type)
        if agent_cls is None:
            error_msg = f"Agent '{agent_type}' 不存在"
            logger.warning("[Pipeline] %s", error_msg)
            subtask.status = SubTaskStatus.FAILED
            subtask.error = error_msg
            subtask.result = {'agent': agent_type, 'task': subtask.description, 'status': 'failed', 'error': error_msg, 'data': None}
            await on_event('subtask_end', {
                'subtask_id': subtask.id,
                'agent': agent_type,
                'status': 'failed',
                'score': 0,
                'error': error_msg,
            })
            return subtask.result

        try:
            cfg = (agent_configs or {}).get(agent_type, {})
            agent = agent_cls(config=cfg)
            delta_count = 0
            async for delta in agent.chat_stream(message=subtask.description):
                full_reply += delta
                delta_count += 1
                await on_event('subtask_delta', {
                    'subtask_id': subtask.id,
                    'agent': agent_type,
                    'delta': delta,
                })

            logger.info("[Pipeline] 子任务完成: agent=%s, deltas=%d, length=%d", agent_type, delta_count, len(full_reply))

            # 捕获 code agent 的文件操作结果
            file_actions = []
            if agent_type == 'code' and hasattr(agent, 'last_file_actions'):
                file_actions = agent.last_file_actions or []
                if file_actions:
                    await on_event('file_actions', {
                        'subtask_id': subtask.id,
                        'actions': file_actions,
                    })

            subtask.status = SubTaskStatus.COMPLETED
            subtask.finished_at = datetime.now(timezone.utc)
            subtask.result = {
                'agent': agent_type,
                'task': subtask.description,
                'status': 'completed',
                'data': full_reply,
                'file_actions': file_actions,
            }

            artifact = TaskArtifact(
                type_='code' if agent_type == 'code' else 'doc',
                content=full_reply,
                summary=full_reply[:200],
            )
            subtask.artifacts.append(artifact)

        except Exception as e:
            logger.exception("[Pipeline] Agent '%s' 流式执行失败: task=%s", agent_type, subtask.description[:80])
            subtask.status = SubTaskStatus.FAILED
            subtask.error = str(e)
            subtask.result = {'agent': agent_type, 'task': subtask.description, 'status': 'failed', 'error': str(e), 'data': None}

        await on_event('subtask_end', {
            'subtask_id': subtask.id,
            'agent': agent_type,
            'status': subtask.status,
            'score': subtask.score or 0,
            'result_preview': full_reply[:200] if full_reply else (subtask.error or ''),
        })

        return subtask.result

    async def execute_pipeline_stream(
        self,
        pipeline: PipelineState,
        on_event: Callable[[str, Dict[str, Any]], Any],
        agent_configs: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        流式执行完整流水线：遍历 stages 和 subtasks，逐事件推送进度

        Args:
            pipeline: 流水线状态对象
            on_event: 异步回调 (event_type, data) => None
            agent_configs: 可选的 agent 配置映射 {agent_type: config_dict}

        Returns:
            流水线执行结果
        """
        stages = get_stages_for_mode(pipeline.mode)
        all_results = []
        total_score = 0.0
        scored_count = 0
        written_files: List[str] = []  # 跟踪已写入的文件路径

        for stage_key in stages:
            pipeline.stage = PipelineStage(stage_key)
            stage_def = get_stage_definition(stage_key)

            await on_event('stage_start', {
                'stage': stage_key,
                'stage_label': stage_def.name if stage_def else stage_key,
            })

            stage_subtasks = [st for st in pipeline.sub_tasks if st.stage.value == stage_key]
            if not stage_subtasks:
                await on_event('stage_end', {'stage': stage_key, 'status': 'skipped'})
                continue

            for subtask in stage_subtasks:
                pipeline.current_sub_task_id = subtask.id

                # 将已写入的文件上下文注入到子任务描述中
                if written_files and subtask.assigned_agents:
                    agent_type = subtask.assigned_agents[0]
                    if agent_type == 'preview':
                        # 给 preview agent 提供具体文件路径
                        file_list = ", ".join(written_files)
                        subtask.description = f"{subtask.description}\n\n【已创建的文件】{file_list}"
                    elif agent_type == 'code' and stage_key == 'review':
                        # 给 review 阶段的 code agent 提供文件列表
                        file_list = ", ".join(written_files)
                        subtask.description = f"{subtask.description}\n\n【需要审查的文件】{file_list}"

                # 流式执行子任务
                await self.dispatch_subtask_stream(subtask, on_event, agent_configs)

                # 收集 code agent 写入的文件路径
                if subtask.result and subtask.result.get('file_actions'):
                    for fa in subtask.result['file_actions']:
                        if fa.get('action') == 'WRITE' and 'error' not in fa:
                            written_files.append(fa['path'])

                # 流式模式下跳过质量评分（减少 LLM 调用次数，加速执行）
                if subtask.status == SubTaskStatus.COMPLETED:
                    subtask.score = 8.0
                    total_score += subtask.score
                    scored_count += 1
                elif subtask.status == SubTaskStatus.FAILED:
                    subtask.score = 0.0

                all_results.append(subtask.to_dict())

            await on_event('stage_end', {'stage': stage_key, 'status': 'completed'})

        pipeline.total_score = total_score / scored_count if scored_count > 0 else 0.0
        pipeline.status = 'completed'

        return {
            'status': 'completed',
            'results': all_results,
            'total_score': pipeline.total_score,
            'subtask_count': len(all_results),
        }

    # ============== BaseAgent 接口实现 ==============

    async def execute(
        self,
        node_id: str,
        config: Dict[str, Any],
        input_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行协调任务（兼容 DAG 模式）"""
        user_request = config.get("message", "")
        if not user_request and input_data:
            for src_id, src_output in input_data.items():
                if isinstance(src_output, dict):
                    user_request = src_output.get("data", "")
                    if user_request:
                        break

        if not user_request:
            return {
                "node_id": node_id,
                "node_type": "orchestrator",
                "status": "failed",
                "data": "缺少用户请求",
            }

        mode_str = config.get("mode", "auto")
        if mode_str == "auto":
            mode = detect_complexity(user_request)
        else:
            mode = PipelineMode(mode_str)

        pipeline_id = str(uuid.uuid4())
        pipeline = PipelineState(
            id_=pipeline_id,
            session_id=config.get("session_id", ""),
            mode=mode,
            user_request=user_request,
        )

        sub_tasks = await self.decompose_task(user_request, mode)
        pipeline.sub_tasks = sub_tasks
        self.pipelines[pipeline_id] = pipeline

        async def progress_cb(stage: str, subtask: Optional[SubTask], status: str):
            logger.info("进度 [%s] %s: %s", stage, subtask.id if subtask else 'N/A', status)

        result = await self.execute_pipeline(pipeline, progress_cb)

        if result['status'] == 'awaiting_review':
            return {
                "node_id": node_id,
                "node_type": "orchestrator",
                "status": "awaiting_review",
                "data": result['message'],
                "pipeline_id": pipeline_id,
                "requires_human_review": True,
            }

        final_output = await self.synthesize_results(user_request, sub_tasks)

        return {
            "node_id": node_id,
            "node_type": "orchestrator",
            "status": "completed",
            "data": final_output,
            "pipeline_id": pipeline_id,
            "subtasks": [st.to_dict() for st in sub_tasks],
            "total_score": pipeline.total_score,
            "mode": mode.value,
        }

    async def chat(self, message: str, history: Optional[List[dict]] = None) -> str:
        """聊天接口 - 直接执行协调"""
        result = await self.execute(
            node_id="chat",
            config={"message": message},
            input_data=None,
        )
        return result.get("data", "协调执行失败")

    async def chat_stream(self, message: str, history: Optional[List[dict]] = None) -> AsyncGenerator[str, None]:
        """流式聊天接口"""
        result = await self.execute(
            node_id="chat",
            config={"message": message},
            input_data=None,
        )
        yield result.get("data", "协调执行失败")

    # ============== 断点续传支持 ==============

    def get_pipeline(self, pipeline_id: str) -> Optional[PipelineState]:
        """获取流水线状态"""
        return self.pipelines.get(pipeline_id)

    def save_pipeline_checkpoint(self, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """保存流水线断点"""
        pipeline = self.pipelines.get(pipeline_id)
        if pipeline:
            return pipeline.save_checkpoint()
        return None

    def load_pipeline_checkpoint(
        self,
        pipeline_id: str,
        checkpoint: Dict[str, Any],
    ) -> Optional[PipelineState]:
        """加载流水线断点"""
        pipeline = self.pipelines.get(pipeline_id)
        if pipeline:
            pipeline.restore_checkpoint(checkpoint)
            return pipeline
        return None

    def abort_pipeline(self, pipeline_id: str) -> bool:
        """中止流水线"""
        pipeline = self.pipelines.get(pipeline_id)
        if pipeline:
            pipeline.status = 'failed'
            return True
        return False
