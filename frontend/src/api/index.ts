import axios from 'axios'
import { parseSSEChunk } from '@/utils/sse'
import type {
  Workflow,
  CreateWorkflowRequest,
  UpdateWorkflowRequest,
  WorkflowRun,
  RunResult,
  AgentType,
  ChatSession,
  CreateChatSessionRequest,
  UpdateChatSessionRequest,
  ChatMessage,
  PipelineState,
  SubTask,
  PipelineMode,
  AgentTemplate,
  WorkflowTemplate,
  WorkflowTemplateAgent,
  TemplateParameter,
  TemplateRating,
  TemplateExport,
  ImportResult,
  ShareLink,
  UseTemplateResult,
  PlaygroundResult,
  AgentStatsResponse,
  AgentDetailEnhanced,
  GeneratedWorkflow,
  ModelService,
  CreateModelServiceRequest,
  UpdateModelServiceRequest,
  AgentModelBinding,
  ExternalAgent,
  CreateExternalAgentRequest,
  UpdateExternalAgentRequest,
  NegotiationResult,
} from '@/types'

const http = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：自动附加 API Key
http.interceptors.request.use((config) => {
  const apiKey = localStorage.getItem('agentHub_api_key')
  if (apiKey) {
    config.headers.Authorization = `Bearer ${apiKey}`
  }
  return config
})

// 响应拦截器：处理 401
http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // 标记需要认证
      localStorage.setItem('agentHub_auth_configured', 'true')
    }
    return Promise.reject(error)
  },
)

export default http

// ========== Agent ==========

/** 获取所有 Agent 类型 */
export async function fetchAgents(): Promise<AgentType> {
  const res = await http.get<AgentType>('/agents/')
  return res.data
}

/** 获取单个 Agent 类型详情 */
export async function fetchAgentDetail(type: string): Promise<AgentDetailEnhanced> {
  const res = await http.get<AgentDetailEnhanced>(`/agents/${type}`)
  return res.data
}

/** Agent Playground 测试 */
export async function testAgentInPlayground(agentType: string, prompt: string, config?: Record<string, any>): Promise<PlaygroundResult> {
  const res = await http.post<PlaygroundResult>(`/agents/${agentType}/playground`, { prompt, config })
  return res.data
}

/** 获取 Agent 统计信息 */
export async function fetchAgentStats(): Promise<AgentStatsResponse> {
  const res = await http.get<AgentStatsResponse>('/agents/stats')
  return res.data
}

/** Ollama 状态 */
export interface OllamaModel { name: string; size: number; modified: string }
export interface OllamaStatus {
  connected: boolean
  models: OllamaModel[]
  default_model: string
  base_url: string
  error?: string
}

/** 检测 Ollama 连通性及已安装模型 */
export async function fetchOllamaStatus(): Promise<OllamaStatus> {
  const res = await http.get<OllamaStatus>('/agents/ollama/status')
  return res.data
}

// ========== Workflow CRUD ==========

/** 获取工作流列表 */
export async function fetchWorkflows(): Promise<Workflow[]> {
  const res = await http.get<Workflow[]>('/workflows/')
  return res.data
}

/** 获取单个工作流 */
export async function fetchWorkflow(id: string): Promise<Workflow> {
  const res = await http.get<Workflow>(`/workflows/${id}`)
  return res.data
}

/** 创建工作流 */
export async function createWorkflow(data: CreateWorkflowRequest): Promise<Workflow> {
  const res = await http.post<Workflow>('/workflows/', data)
  return res.data
}

/** 更新工作流 */
export async function updateWorkflow(id: string, data: UpdateWorkflowRequest): Promise<Workflow> {
  const res = await http.put<Workflow>(`/workflows/${id}`, data)
  return res.data
}

/** 删除工作流 */
export async function deleteWorkflow(id: string): Promise<void> {
  await http.delete(`/workflows/${id}`)
}

/** AI 智能生成工作流 */
export async function generateWorkflow(prompt: string, name?: string, modelServiceId?: string): Promise<GeneratedWorkflow> {
  const res = await http.post<GeneratedWorkflow>('/workflows/generate', { prompt, name, model_service_id: modelServiceId }, { timeout: 180000 })
  return res.data
}

// ========== 执行 ==========

/** 同步执行工作流 */
export async function runWorkflow(id: string): Promise<RunResult> {
  const res = await http.post<RunResult>(`/workflows/${id}/run`)
  return res.data
}

/** 异步执行工作流 */
export async function runWorkflowAsync(id: string): Promise<{ run_id: string }> {
  const res = await http.post<{ run_id: string }>(`/workflows/${id}/run-async`)
  return res.data
}

/** 获取某工作流的所有执行记录 */
export async function fetchRuns(workflowId: string): Promise<WorkflowRun[]> {
  const res = await http.get<WorkflowRun[]>(`/workflows/${workflowId}/runs`)
  return res.data
}

/** 获取单次执行详情 */
export async function fetchRunDetail(runId: string): Promise<WorkflowRun> {
  const res = await http.get<WorkflowRun>(`/workflows/runs/${runId}`)
  return res.data
}

/** SSE：订阅工作流执行事件流 */
export function subscribeRunStream(
  runId: string,
  callbacks: {
    onNodeStart?: (data: { node_id: string; node_type: string }) => void
    onNodeDone?: (data: { node_id: string; node_type: string; status: string; summary: string }) => void
    onNodeError?: (data: { node_id: string; node_type: string; error: string }) => void
    onRunDone?: (data: { status: string }) => void
    onError?: (detail: string) => void
    onDone?: () => void
  },
): AbortController {
  const controller = new AbortController()

  ;(async () => {
    try {
      const apiKey = localStorage.getItem('agentHub_api_key')
      const resp = await fetch(`/api/workflows/runs/${runId}/stream`, {
        signal: controller.signal,
        headers: apiKey ? { Authorization: `Bearer ${apiKey}` } : {},
      })
      if (!resp.ok) {
        callbacks.onError?.(`HTTP ${resp.status}`)
        return
      }

      const reader = resp.body?.getReader()
      if (!reader) {
        callbacks.onError?.('No response body')
        return
      }

      const decoder = new TextDecoder()
      let buffer = ''
      let doneCalled = false

      const safeOnDone = () => {
        if (!doneCalled) {
          doneCalled = true
          callbacks.onDone?.()
        }
      }

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const result = parseSSEChunk(value, decoder, buffer)
        buffer = result.buffer

        for (const { event, data } of result.events) {
          try {
            const parsed = JSON.parse(data)
            switch (event) {
              case 'node_start':
                callbacks.onNodeStart?.(parsed)
                break
              case 'node_done':
                callbacks.onNodeDone?.(parsed)
                break
              case 'node_error':
                callbacks.onNodeError?.(parsed)
                break
              case 'run_done':
                callbacks.onRunDone?.(parsed)
                break
              case 'error':
                callbacks.onError?.(parsed.detail || 'Unknown error')
                break
              case 'done':
                safeOnDone()
                break
            }
          } catch {
            // ignore
          }
        }
      }
    } catch (e: any) {
      if (e.name !== 'AbortError') {
        callbacks.onError?.(e.message)
      }
    } finally {
      safeOnDone()
    }
  })()

  return controller
}

// ========== Chat Session ==========

/** 获取所有聊天会话 */
export async function fetchChatSessions(): Promise<ChatSession[]> {
  const res = await http.get<ChatSession[]>('/chat/sessions')
  return res.data
}

/** 创建聊天会话 */
export async function createChatSession(data: CreateChatSessionRequest): Promise<ChatSession> {
  const res = await http.post<ChatSession>('/chat/sessions', data)
  return res.data
}

/** 获取单个会话详情 */
export async function fetchChatSession(id: string): Promise<ChatSession> {
  const res = await http.get<ChatSession>(`/chat/sessions/${id}`)
  return res.data
}

/** 更新聊天会话 */
export async function updateChatSession(id: string, data: UpdateChatSessionRequest): Promise<ChatSession> {
  const res = await http.patch<ChatSession>(`/chat/sessions/${id}`, data)
  return res.data
}

/** 删除聊天会话 */
export async function deleteChatSession(id: string): Promise<void> {
  await http.delete(`/chat/sessions/${id}`)
}

// ========== Chat Message ==========

/** 获取会话消息列表 */
export async function fetchChatMessages(sessionId: string): Promise<ChatMessage[]> {
  const res = await http.get<ChatMessage[]>(`/chat/sessions/${sessionId}/messages`)
  return res.data
}

/** 发送消息（返回用户消息 + Agent 回复列表） */
export async function sendChatMessage(sessionId: string, content: string, agentType?: string): Promise<ChatMessage[]> {
  const res = await http.post<ChatMessage[]>(`/chat/sessions/${sessionId}/messages`, { content, agent_type: agentType || null })
  return res.data
}

/** 流式发送消息（SSE 逐 token 推送） */
export async function sendMessageStream(
  sessionId: string,
  content: string,
  callbacks: {
    onUserMessage?: (msg: ChatMessage) => void
    onAgentStart?: (sender: string) => void
    onAgentDelta?: (sender: string, delta: string) => void
    onAgentEnd?: (msg: ChatMessage) => void
    onSystemHint?: (hint: string) => void
    onMemoryExtracted?: (data: { facts_count: number; knowledge_count: number; total_items: number; message: string }) => void
    onError?: (detail: string) => void
    onDone?: () => void
  },
  agentType?: string,
  abortSignal?: AbortSignal,
): Promise<void> {
  const apiKey = localStorage.getItem('agentHub_api_key')
  const resp = await fetch(`/api/chat/sessions/${sessionId}/messages/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(apiKey ? { Authorization: `Bearer ${apiKey}` } : {}),
    },
    body: JSON.stringify({ content, agent_type: agentType || null }),
    signal: abortSignal,
  })

  if (!resp.ok) {
    const errText = await resp.text()
    callbacks.onError?.(errText || `HTTP ${resp.status}`)
    return
  }

  const reader = resp.body?.getReader()
  if (!reader) {
    callbacks.onError?.('No response body')
    return
  }

  const decoder = new TextDecoder()
  let buffer = ''
  let doneCalled = false

  const safeOnDone = () => {
    if (!doneCalled) {
      doneCalled = true
      callbacks.onDone?.()
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const result = parseSSEChunk(value, decoder, buffer)
      buffer = result.buffer

      for (const { event, data } of result.events) {
        try {
          const parsed = JSON.parse(data)
          switch (event) {
            case 'user_message':
              callbacks.onUserMessage?.(parsed as ChatMessage)
              break
            case 'agent_start':
              callbacks.onAgentStart?.(parsed.sender)
              break
            case 'agent_delta':
              callbacks.onAgentDelta?.(parsed.sender, parsed.delta)
              break
            case 'agent_end':
              callbacks.onAgentEnd?.(parsed as ChatMessage)
              break
            case 'system_hint':
              callbacks.onSystemHint?.(parsed.hint || '')
              break
            case 'memory_extracted':
              callbacks.onMemoryExtracted?.(parsed)
              break
            case 'error':
              callbacks.onError?.(parsed.detail || 'Unknown error')
              break
            case 'done':
              safeOnDone()
              break
          }
        } catch {
          // ignore parse errors for incomplete chunks
        }
      }
    }
  } finally {
    safeOnDone()
  }
}

// ========== Session Sharing ==========

export interface ShareSessionResponse {
  share_token: string
  session_id: string
  share_url: string
}

export interface SharedSessionData {
  session: ChatSession
  messages: ChatMessage[]
}

export async function shareSession(sessionId: string): Promise<ShareSessionResponse> {
  const res = await http.post<ShareSessionResponse>(`/chat/sessions/${sessionId}/share`)
  return res.data
}

export async function getSharedSession(token: string): Promise<SharedSessionData> {
  const res = await http.get<SharedSessionData>(`/chat/shared/${token}`)
  return res.data
}

// ========== Pipeline / Orchestrator ==========

export interface PipelineStartResponse {
  id: string
  session_id: string
  mode: string
  mode_name: string
  mode_description: string
  detected: boolean
  current_stage: string
  stages: string[]
  status: string
  quality_threshold: number
  max_retries: number
  created_at: string
}

export interface PipelineDetailResponse {
  id: string
  session_id: string
  user_request: string
  mode: string
  mode_name: string
  current_stage: string
  stages: string[]
  sub_tasks: SubTask[]
  total_score: number
  status: string
  created_at: string
  updated_at: string | null
}

/** 启动自主流水线 */
export async function startPipeline(
  sessionId: string,
  userRequest: string,
  options?: {
    mode?: PipelineMode | 'auto'
    qualityThreshold?: number
    maxRetries?: number
  },
): Promise<PipelineStartResponse> {
  const res = await http.post<PipelineStartResponse>('/pipeline/start', {
    session_id: sessionId,
    user_request: userRequest,
    mode: options?.mode || 'auto',
    quality_threshold: options?.qualityThreshold ?? 6.0,
    max_retries: options?.maxRetries ?? 2,
  })
  return res.data
}

/** 流式启动自主流水线（SSE 逐事件推送） */
export async function startPipelineStream(
  sessionId: string,
  userRequest: string,
  callbacks: {
    onPipelineStart?: (data: any) => void
    onStageStart?: (data: any) => void
    onSubtaskStart?: (data: any) => void
    onSubtaskDelta?: (data: any) => void
    onSubtaskEnd?: (data: any) => void
    onStageEnd?: (data: any) => void
    onPipelineComplete?: (data: any) => void
    onError?: (detail: string) => void
    onDone?: () => void
  },
  options?: {
    mode?: string
    qualityThreshold?: number
    maxRetries?: number
  },
  abortSignal?: AbortSignal,
): Promise<void> {
  const resp = await fetch('/api/pipeline/start-stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(localStorage.getItem('agentHub_api_key') ? { Authorization: `Bearer ${localStorage.getItem('agentHub_api_key')}` } : {}),
    },
    body: JSON.stringify({
      session_id: sessionId,
      user_request: userRequest,
      mode: options?.mode || 'auto',
      quality_threshold: options?.qualityThreshold ?? 6.0,
      max_retries: options?.maxRetries ?? 2,
    }),
    signal: abortSignal,
  })

  if (!resp.ok) {
    const errText = await resp.text()
    callbacks.onError?.(errText || `HTTP ${resp.status}`)
    return
  }

  const reader = resp.body?.getReader()
  if (!reader) {
    callbacks.onError?.('No response body')
    return
  }

  const decoder = new TextDecoder()
  let buffer = ''
  let doneCalled = false

  const safeOnDone = () => {
    if (!doneCalled) {
      doneCalled = true
      callbacks.onDone?.()
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const result = parseSSEChunk(value, decoder, buffer)
      buffer = result.buffer

      for (const { event, data } of result.events) {
        try {
          const parsed = JSON.parse(data)
          switch (event) {
            case 'pipeline_start':
              callbacks.onPipelineStart?.(parsed)
              break
            case 'stage_start':
              callbacks.onStageStart?.(parsed)
              break
            case 'subtask_start':
              callbacks.onSubtaskStart?.(parsed)
              break
            case 'subtask_delta':
              callbacks.onSubtaskDelta?.(parsed)
              break
            case 'subtask_end':
              callbacks.onSubtaskEnd?.(parsed)
              break
            case 'stage_end':
              callbacks.onStageEnd?.(parsed)
              break
            case 'pipeline_complete':
              callbacks.onPipelineComplete?.(parsed)
              break
            case 'pipeline_error':
              callbacks.onError?.(parsed.detail || 'Unknown error')
              break
            case 'heartbeat':
              // keep-alive, ignore
              break
            case 'done':
              safeOnDone()
              break
          }
        } catch {
          // ignore parse errors for incomplete chunks
        }
      }
    }
  } catch (e: any) {
    if (e.name !== 'AbortError') {
      console.error('[Pipeline SSE] 连接异常:', e.message)
      callbacks.onError?.(e.message || 'SSE 连接中断')
    }
  } finally {
    safeOnDone()
  }
}

/** 获取流水线状态 */
export async function fetchPipeline(pipelineId: string): Promise<PipelineDetailResponse> {
  const res = await http.get<PipelineDetailResponse>(`/pipeline/${pipelineId}`)
  return res.data
}

/** 中止流水线 */
export async function abortPipeline(pipelineId: string): Promise<{ id: string; status: string; message: string }> {
  const res = await http.post<{ id: string; status: string; message: string }>(`/pipeline/${pipelineId}/abort`)
  return res.data
}

/** 跳过当前阶段 */
export async function skipPipelineStage(
  pipelineId: string,
): Promise<{ id: string; skipped: string | null; current_stage: string | null; status: string; message: string }> {
  const res = await http.post<{ id: string; skipped: string | null; current_stage: string | null; status: string; message: string }>(
    `/pipeline/${pipelineId}/skip-stage`,
  )
  return res.data
}

/** 人工介入确认 */
export async function humanReviewPipeline(
  pipelineId: string,
  subtaskId: string,
  approved: boolean,
  feedback?: string,
  modifiedContent?: string,
): Promise<{ id: string; subtask_id: string; approved: boolean; feedback: string; status: string; message: string }> {
  const res = await http.post<{ id: string; subtask_id: string; approved: boolean; feedback: string; status: string; message: string }>(
    `/pipeline/${pipelineId}/human-review`,
    {
      subtask_id: subtaskId,
      approved,
      feedback: feedback || '',
      modified_content: modifiedContent || '',
    },
  )
  return res.data
}

/** 从断点恢复流水线 */
export async function resumePipeline(
  pipelineId: string,
): Promise<{ id: string; status: string; restored_from_version: number; current_stage: string; message: string }> {
  const res = await http.post<{ id: string; status: string; restored_from_version: number; current_stage: string; message: string }>(
    `/pipeline/${pipelineId}/resume`,
  )
  return res.data
}

/** 保存断点 */
export async function savePipelineCheckpoint(
  pipelineId: string,
): Promise<{ id: string; version: number; stage: string; status: string; message: string }> {
  const res = await http.post<{ id: string; version: number; stage: string; status: string; message: string }>(
    `/pipeline/${pipelineId}/checkpoint`,
  )
  return res.data
}

/** 获取流水线历史 */
export async function fetchPipelineHistory(
  pipelineId: string,
): Promise<{ pipeline_id: string; checkpoints: { version: number; stage: string; status: string; total_score: number | null; created_at: string }[] }> {
  const res = await http.get<{ pipeline_id: string; checkpoints: { version: number; stage: string; status: string; total_score: number | null; created_at: string }[] }>(
    `/pipeline/${pipelineId}/history`,
  )
  return res.data
}

// ========== Pipeline Debug ==========

export interface PipelineDebugStartResponse {
  pipeline_id: string
  status: string
  debug_mode: boolean
  message: string
}

export interface PipelineBreakpointResponse {
  pipeline_id: string
  breakpoints: string[]
  action: string
  message: string
}

export interface PipelineStepResponse {
  pipeline_id: string
  executed_subtask_id: string | null
  stage: string
  status: string
  message: string
}

export interface PipelineContinueResponse {
  pipeline_id: string
  executed_subtask_ids: string[]
  stopped_at: string | null
  stage: string
  status: string
  message: string
}

export interface PipelineVariablesResponse {
  pipeline_id: string
  debug_mode: boolean
  breakpoints: string[]
  step_mode: boolean
  execution_pointer: { stage_idx: number; subtask_idx: number }
  current_subtask: SubTask | null
  sub_tasks: SubTask[]
  history: any[]
}

/** 以调试模式启动流水线 */
export async function debugStartPipeline(pipelineId: string): Promise<PipelineDebugStartResponse> {
  const res = await http.post<PipelineDebugStartResponse>(`/pipeline/${pipelineId}/debug/start`)
  return res.data
}

/** 设置/移除断点 */
export async function setPipelineBreakpoint(
  pipelineId: string,
  target: string,
  action: 'set' | 'remove' = 'set',
): Promise<PipelineBreakpointResponse> {
  const res = await http.post<PipelineBreakpointResponse>(
    `/pipeline/${pipelineId}/breakpoint?target=${encodeURIComponent(target)}&action=${action}`,
  )
  return res.data
}

/** 单步执行 */
export async function stepPipeline(pipelineId: string): Promise<PipelineStepResponse> {
  const res = await http.post<PipelineStepResponse>(`/pipeline/${pipelineId}/step`)
  return res.data
}

/** 继续执行到下一个断点 */
export async function continuePipeline(pipelineId: string): Promise<PipelineContinueResponse> {
  const res = await http.post<PipelineContinueResponse>(`/pipeline/${pipelineId}/continue`)
  return res.data
}

/** 获取流水线调试变量 */
export async function getPipelineVariables(pipelineId: string): Promise<PipelineVariablesResponse> {
  const res = await http.get<PipelineVariablesResponse>(`/pipeline/${pipelineId}/variables`)
  return res.data
}

// ========== Audit / 决策历史 ==========

export interface DecisionRecord {
  id: string
  session_id: string
  pipeline_id: string | null
  decision_type: string
  stage: string
  trigger_input: string
  reasoning: string
  chosen_option: string
  alternatives: string[]
  evidence: string[]
  rules_applied: string[]
  confidence: number | null
  agent_type: string | null
  agent_name: string | null
  timestamp: string | null
  artifacts?: ExecutionArtifact[]
}

export interface ExecutionArtifact {
  id: string
  session_id: string
  decision_id: string | null
  artifact_type: string
  title: string | null
  content: string | null
  file_path: string | null
  summary: string | null
  reviewed: boolean
  approved: boolean | null
  reviewer_comments: string | null
  created_at: string | null
}

export interface AuditReport {
  id: string
  session_id: string
  pipeline_id: string | null
  title: string
  summary: string | null
  objectives: any[]
  outcomes: any[]
  total_tasks: number
  completed_tasks: number
  failed_tasks: number
  total_duration_seconds: number | null
  total_tokens: number | null
  avg_confidence: number | null
  escalation_count: number
  report_content: string | null
  created_at: string | null
}

export interface SessionReplay {
  id: string
  session_id: string
  replay_data: ReplayData
  duration_seconds: number | null
  message_count: number
  decision_count: number
  created_at: string | null
}

export interface ReplayData {
  session: {
    id: string
    title: string
    mode: string
    agents: string[]
    created_at: string
  }
  messages: Array<{
    id: string
    role: string
    sender: string
    content: string
    metadata: any
    timestamp: string
  }>
  decisions: Array<{
    id: string
    type: string
    stage: string
    chosen_option: string
    confidence: number | null
    reasoning: string
    alternatives: string[]
    agent_type: string | null
    timestamp: string
  }>
  events: Array<{
    id: string
    type: string
    stage: string
    content: string
    agent_type: string | null
    metadata: any
    timestamp: string
  }>
}

export interface ExecutionTimeline {
  session_id: string
  total_duration: number
  stages: TimelineStage[]
}

export interface TimelineStage {
  name: string
  start_time: string | null
  end_time: string | null
  duration_seconds: number
  status: string
  decisions: Array<{
    id: string
    type: string
    chosen_option: string
    confidence: number | null
    timestamp: string
  }>
  artifacts: any[]
  events: Array<{
    id: string
    type: string
    content: string
    agent_type: string | null
    timestamp: string
  }>
}

export interface SessionAudit {
  session_id: string
  session_title: string
  decision_count: number
  artifact_count: number
  event_count: number
  report_count: number
  avg_confidence: number
  decisions_by_type: Record<string, number>
  decisions_by_stage: Record<string, number>
  artifacts_by_type: Record<string, number>
}

/** 获取全局审计统计 */
export async function fetchAuditStats(): Promise<{
  total_decisions: number
  total_artifacts: number
  total_reports: number
  total_replays: number
  total_events: number
  avg_confidence: number
}> {
  const res = await http.get('/audit/stats')
  return res.data
}

/** 获取会话审计概览 */
export async function fetchSessionAudit(sessionId: string): Promise<SessionAudit> {
  const res = await http.get<SessionAudit>(`/audit/session/${sessionId}`)
  return res.data
}

/** 获取决策历史 */
export async function fetchDecisionHistory(
  sessionId: string,
  options?: { stage?: string; decision_type?: string; page?: number; page_size?: number },
): Promise<{ items: DecisionRecord[]; total: number; page: number; page_size: number }> {
  const params = new URLSearchParams()
  if (options?.stage) params.append('stage', options.stage)
  if (options?.decision_type) params.append('decision_type', options.decision_type)
  if (options?.page) params.append('page', String(options.page))
  if (options?.page_size) params.append('page_size', String(options.page_size))
  const res = await http.get(`/audit/session/${sessionId}/decisions?${params}`)
  return res.data
}

/** 获取执行时间线 */
export async function fetchExecutionTimeline(sessionId: string): Promise<ExecutionTimeline> {
  const res = await http.get<ExecutionTimeline>(`/audit/session/${sessionId}/timeline`)
  return res.data
}

/** 获取会话报告列表 */
export async function fetchSessionReports(sessionId: string): Promise<AuditReport[]> {
  const res = await http.get<AuditReport[]>(`/audit/session/${sessionId}/reports`)
  return res.data
}

/** 生成审计报告 */
export async function generateAuditReport(sessionId: string): Promise<AuditReport> {
  const res = await http.post<AuditReport>(`/audit/session/${sessionId}/generate-report`)
  return res.data
}

/** 获取回放数据 */
export async function fetchReplayData(sessionId: string): Promise<ReplayData> {
  const res = await http.get<ReplayData>(`/audit/session/${sessionId}/replay`)
  return res.data
}

/** 保存回放快照 */
export async function saveReplay(sessionId: string): Promise<SessionReplay> {
  const res = await http.post<SessionReplay>(`/audit/session/${sessionId}/save-replay`)
  return res.data
}

/** 导出回放 */
export async function exportReplay(replayId: string): Promise<any> {
  const res = await http.get(`/audit/replay/${replayId}/export`)
  return res.data
}

// ========== Marketplace ==========

export interface MarketplaceQueryOptions {
  tag?: string
  search?: string
  page?: number
  page_size?: number
}

/** 获取 Agent 模板列表 */
export async function fetchAgentTemplates(
  options: MarketplaceQueryOptions = {},
): Promise<{
  items: AgentTemplate[]
  total: number
  page: number
  page_size: number
  total_pages: number
}> {
  const params = new URLSearchParams()
  if (options.tag) params.append('tag', options.tag)
  if (options.search) params.append('search', options.search)
  if (options.page) params.append('page', String(options.page))
  if (options.page_size) params.append('page_size', String(options.page_size))
  const res = await http.get(`/marketplace/agents?${params}`)
  return res.data
}

/** 获取单个 Agent 模板 */
export async function fetchAgentTemplate(templateId: string): Promise<AgentTemplate> {
  const res = await http.get<AgentTemplate>(`/marketplace/agents/${templateId}`)
  return res.data
}

/** 创建 Agent 模板 */
export async function createAgentTemplate(data: {
  name: string
  display_name: string
  description?: string
  author?: string
  tags?: string[]
  agent_type?: string
  model?: string
  system_prompt?: string
  skill_tags?: string[]
  config_schema?: Record<string, any>
  default_params?: Record<string, any>
}): Promise<AgentTemplate> {
  const res = await http.post<AgentTemplate>('/marketplace/agents', data)
  return res.data
}

/** 更新 Agent 模板 */
export async function updateAgentTemplate(
  templateId: string,
  data: Partial<{
    display_name: string
    description: string
    version: string
    author: string
    tags: string[]
    agent_type: string
    model: string
    system_prompt: string
    skill_tags: string[]
    config_schema: Record<string, any>
    default_params: Record<string, any>
    is_public: boolean
  }>,
): Promise<AgentTemplate> {
  const res = await http.put<AgentTemplate>(`/marketplace/agents/${templateId}`, data)
  return res.data
}

/** 删除 Agent 模板 */
export async function deleteAgentTemplate(templateId: string): Promise<void> {
  await http.delete(`/marketplace/agents/${templateId}`)
}

/** 使用 Agent 模板创建会话 */
export async function useAgentTemplate(templateId: string): Promise<UseTemplateResult> {
  const res = await http.post<UseTemplateResult>(`/marketplace/agents/${templateId}/use`)
  return res.data
}

/** 获取工作流模板列表 */
export async function fetchWorkflowTemplates(
  options: MarketplaceQueryOptions = {},
): Promise<{
  items: WorkflowTemplate[]
  total: number
  page: number
  page_size: number
  total_pages: number
}> {
  const params = new URLSearchParams()
  if (options.tag) params.append('tag', options.tag)
  if (options.search) params.append('search', options.search)
  if (options.page) params.append('page', String(options.page))
  if (options.page_size) params.append('page_size', String(options.page_size))
  const res = await http.get(`/marketplace/workflows?${params}`)
  return res.data
}

/** 获取单个工作流模板 */
export async function fetchWorkflowTemplate(templateId: string): Promise<WorkflowTemplate> {
  const res = await http.get<WorkflowTemplate>(`/marketplace/workflows/${templateId}`)
  return res.data
}

/** 创建工作流模板 */
export async function createWorkflowTemplate(data: {
  name: string
  display_name: string
  description?: string
  author?: string
  tags?: string[]
  agents?: Array<{ type: string; name: string; config: Record<string, any> }>
  execution_mode?: string
  pipeline_mode?: string
  parameters?: TemplateParameter[]
  default_params?: Record<string, any>
}): Promise<WorkflowTemplate> {
  const res = await http.post<WorkflowTemplate>('/marketplace/workflows', data)
  return res.data
}

/** 更新工作流模板 */
export async function updateWorkflowTemplate(
  templateId: string,
  data: Partial<{
    display_name: string
    description: string
    version: string
    author: string
    tags: string[]
    agents: Array<{ type: string; name: string; config: Record<string, any> }>
    execution_mode: string
    pipeline_mode: string
    parameters: TemplateParameter[]
    default_params: Record<string, any>
    is_public: boolean
  }>,
): Promise<WorkflowTemplate> {
  const res = await http.put<WorkflowTemplate>(`/marketplace/workflows/${templateId}`, data)
  return res.data
}

/** 删除工作流模板 */
export async function deleteWorkflowTemplate(templateId: string): Promise<void> {
  await http.delete(`/marketplace/workflows/${templateId}`)
}

/** 使用工作流模板创建会话 */
export async function useWorkflowTemplate(templateId: string): Promise<UseTemplateResult> {
  const res = await http.post<UseTemplateResult>(`/marketplace/workflows/${templateId}/use`)
  return res.data
}

/** 导出模板 */
export async function exportTemplate(
  templateType: 'agent' | 'workflow',
  templateId: string,
): Promise<TemplateExport> {
  const res = await http.post<TemplateExport>(`/marketplace/export/${templateType}/${templateId}`)
  return res.data
}

/** 导入模板 */
export async function importTemplate(exportJson: string): Promise<ImportResult> {
  const res = await http.post<ImportResult>('/marketplace/import', { export_json: exportJson })
  return res.data
}

/** 生成分享链接 */
export async function shareTemplate(
  templateType: 'agent' | 'workflow',
  templateId: string,
  expiresHours?: number,
): Promise<ShareLink> {
  const params = expiresHours ? `?expires_hours=${expiresHours}` : ''
  const res = await http.post<ShareLink>(`/marketplace/share/${templateType}/${templateId}${params}`)
  return res.data
}

/** 评分模板 */
export async function rateTemplate(
  templateType: 'agent' | 'workflow',
  templateId: string,
  data: { rating: number; comment?: string },
): Promise<{ message: string; rating: number }> {
  const res = await http.post<{ message: string; rating: number }>(
    `/marketplace/rate/${templateType}/${templateId}`,
    data,
  )
  return res.data
}

/** 获取模板评分列表 */
export async function fetchTemplateRatings(
  templateType: 'agent' | 'workflow',
  templateId: string,
): Promise<TemplateRating[]> {
  const res = await http.get<TemplateRating[]>(`/marketplace/ratings/${templateType}/${templateId}`)
  return res.data
}

// ========== Model Services ==========

export async function fetchModelServices(): Promise<ModelService[]> {
  const res = await http.get<ModelService[]>('/settings/model-services')
  return res.data
}

export async function createModelService(data: CreateModelServiceRequest): Promise<ModelService> {
  const res = await http.post<ModelService>('/settings/model-services', data)
  return res.data
}

export async function updateModelService(id: string, data: UpdateModelServiceRequest): Promise<ModelService> {
  const res = await http.put<ModelService>(`/settings/model-services/${id}`, data)
  return res.data
}

export async function deleteModelService(id: string): Promise<void> {
  await http.delete(`/settings/model-services/${id}`)
}

export async function fetchServiceModels(id: string): Promise<{ models: string[]; hint?: string }> {
  const res = await http.get<{ models: string[]; hint?: string }>(`/settings/model-services/${id}/models`)
  return res.data
}

export async function fetchAgentModelBindings(): Promise<AgentModelBinding[]> {
  const res = await http.get<AgentModelBinding[]>('/settings/agent-bindings')
  return res.data
}

export async function upsertAgentModelBinding(agentType: string, data: {
  model_service_id: string
  override_model?: string
  override_temperature?: number
  override_max_tokens?: number
}): Promise<AgentModelBinding> {
  const res = await http.put<AgentModelBinding>(`/settings/agent-bindings/${agentType}`, data)
  return res.data
}

export async function deleteAgentModelBinding(agentType: string): Promise<void> {
  await http.delete(`/settings/agent-bindings/${agentType}`)
}

// ========== External Agents ==========

export async function fetchExternalAgents(): Promise<ExternalAgent[]> {
  const res = await http.get<ExternalAgent[]>('/settings/external-agents')
  return res.data
}

export async function createExternalAgent(data: CreateExternalAgentRequest): Promise<ExternalAgent> {
  const res = await http.post<ExternalAgent>('/settings/external-agents', data)
  return res.data
}

export async function updateExternalAgent(id: string, data: UpdateExternalAgentRequest): Promise<ExternalAgent> {
  const res = await http.put<ExternalAgent>(`/settings/external-agents/${id}`, data)
  return res.data
}

export async function deleteExternalAgent(id: string): Promise<void> {
  await http.delete(`/settings/external-agents/${id}`)
}

export async function testExternalAgent(id: string): Promise<{ success: boolean; message: string }> {
  const res = await http.post<{ success: boolean; message: string }>(`/settings/external-agents/${id}/test`)
  return res.data
}

// ========== Skills ==========

export interface SkillInfo {
  id: string
  name: string
  display_name: string
  description: string
  category: string
  trigger_keywords: string[]
  agent_types: string[]
  system_prompt_template: string
  priority: number
  usage_count: number
  is_enabled: boolean
  is_builtin: boolean
}

export interface SkillDetail extends SkillInfo {
  trigger_patterns: string[]
  output_format: string | null
}

export interface SkillMatchResult {
  skill_id: string
  name: string
  display_name: string
  output_format: string | null
  parameters: Record<string, any>
  priority: number
}

/** 获取所有技能列表 */
export async function fetchSkills(): Promise<SkillInfo[]> {
  const res = await http.get<SkillInfo[]>('/skills/')
  return res.data
}

/** 获取单个技能详情 */
export async function fetchSkillDetail(name: string): Promise<SkillDetail> {
  const res = await http.get<SkillDetail>(`/skills/${name}`)
  return res.data
}

/** 根据用户输入匹配技能 */
export async function matchSkills(userInput: string, agentType?: string): Promise<{ matches: SkillMatchResult[]; count: number }> {
  const res = await http.post<{ matches: SkillMatchResult[]; count: number }>('/skills/match', {
    user_input: userInput,
    agent_type: agentType || '',
  })
  return res.data
}

/** 调用指定技能 */
export async function invokeSkill(skillName: string, userInput?: string, variables?: Record<string, string>): Promise<{ skill_name: string; rendered_prompt: string }> {
  const res = await http.post<{ skill_name: string; rendered_prompt: string }>('/skills/invoke', {
    skill_name: skillName,
    user_input: userInput || '',
    variables: variables || {},
  })
  return res.data
}

/** 创建自定义技能 */
export async function createSkill(data: {
  name: string
  display_name: string
  description: string
  category?: string
  trigger_keywords?: string[]
  trigger_patterns?: string[]
  agent_types?: string[]
  system_prompt_template: string
  output_format?: string
  priority?: number
}): Promise<{ ok: boolean; skill: any }> {
  const res = await http.post('/skills/', data)
  return res.data
}

/** 更新技能 */
export async function updateSkill(name: string, data: Partial<{
  display_name: string
  description: string
  category: string
  trigger_keywords: string[]
  trigger_patterns: string[]
  agent_types: string[]
  system_prompt_template: string
  output_format: string
  priority: number
  is_enabled: boolean
}>): Promise<{ ok: boolean }> {
  const res = await http.put(`/skills/${name}`, data)
  return res.data
}

/** 删除自定义技能 */
export async function deleteSkill(name: string): Promise<{ ok: boolean }> {
  const res = await http.delete(`/skills/${name}`)
  return res.data
}

/** 从 Git URL 或本地路径导入技能 */
export async function importSkillsFromUrl(source: string) {
  const res = await http.post('/skills/import-url', { source })
  return res.data
}

// ========== Negotiation ==========

export async function fetchNegotiationPresets(): Promise<Record<string, string[]>> {
  const res = await http.get<Record<string, string[]>>('/negotiation/presets')
  return res.data
}

export async function runNegotiation(
  task: string,
  agentTypes: string[],
  strategy: 'best_of_n' | 'merge' | 'debate' | 'chain' = 'best_of_n',
  maxRounds: number = 1,
  taskType?: string,
): Promise<NegotiationResult> {
  const res = await http.post<NegotiationResult>('/negotiation/negotiate', {
    task,
    agent_types: agentTypes,
    strategy,
    max_rounds: maxRounds,
    task_type: taskType || undefined,
  }, { timeout: 300000 })
  return res.data
}

// ========== Filesystem ==========

export interface FileListItem {
  name: string
  path: string
  is_dir: boolean
  size: number
}

export interface FileContent {
  path: string
  content: string
  size: number
  language: string
}

/** 获取当前活跃的项目路径 */
export async function getProjectPath(): Promise<{ project_path: string; exists: boolean }> {
  const res = await http.get<{ project_path: string; exists: boolean }>('/filesystem/project-path')
  return res.data
}

/** 列出目录内容 */
export async function listDirectory(path: string, projectPath: string): Promise<FileListItem[]> {
  const res = await http.get<FileListItem[]>('/filesystem/list', {
    params: { path, project_path: projectPath },
  })
  return res.data
}

/** 读取文件内容 */
export async function readFile(path: string, projectPath: string): Promise<FileContent> {
  const res = await http.get<FileContent>('/filesystem/read', {
    params: { path, project_path: projectPath },
  })
  return res.data
}

/** 写入文件 */
export async function writeFile(path: string, content: string, projectPath: string): Promise<{ status: string; path: string; size: number; message: string }> {
  const res = await http.post('/filesystem/write', { path, content, project_path: projectPath })
  return res.data
}
