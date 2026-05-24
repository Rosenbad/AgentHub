// ============================================================
// AgentHub 前端类型定义
// ============================================================

/** DAG 节点 */
export interface DagNode {
  id: string
  type: string
  config: Record<string, any>
}

/** DAG 边（依赖关系） */
export interface DagEdge {
  source: string
  target: string
}

/** DAG 定义 */
export interface DagDefinition {
  nodes: DagNode[]
  edges: DagEdge[]
}

/** 工作流 */
export interface Workflow {
  id: string
  name: string
  description: string
  dag: DagDefinition
  created_at: string
  updated_at: string
}

/** 创建工作流请求 */
export interface CreateWorkflowRequest {
  name: string
  description?: string
  dag: DagDefinition
}

/** 更新工作流请求 */
export interface UpdateWorkflowRequest {
  name?: string
  description?: string
  dag?: DagDefinition
}

/** 执行状态 */
export type RunStatus = 'pending' | 'running' | 'completed' | 'failed'

/** 工作流执行 */
export interface WorkflowRun {
  id: string
  workflow_id: string
  status: RunStatus
  current_node: string | null
  result: any
  started_at: string | null
  finished_at: string | null
}

/** 工作流执行结果（同步） */
export interface RunResult {
  run_id: string
  status: RunStatus
  result: Record<string, any>
  current_node: string | null
  started_at: string
  finished_at: string | null
}

/** Agent 类型信息 */
export interface AgentType {
  [type: string]: string
}

/** 节点执行状态（用于前端可视化） */
export interface NodeExecutionState {
  nodeId: string
  status: 'idle' | 'running' | 'completed' | 'failed' | 'skipped'
  output?: any
  error?: string
}

// ========== Chat ==========

/** 聊天会话模式 */
export type ChatMode = 'single' | 'group'

/** 聊天会话 */
export interface ChatSession {
  id: string
  title: string
  mode: ChatMode
  agents: string[]
  agent_configs: Record<string, any>[]
  created_at: string
  updated_at: string
  last_message: string | null
}

/** 创建聊天会话请求 */
export interface CreateChatSessionRequest {
  title?: string
  mode?: ChatMode
  agents?: string[]
  agent_configs?: Record<string, any>[]
}

/** 更新聊天会话请求 */
export interface UpdateChatSessionRequest {
  title?: string
  agents?: string[]
  agent_configs?: Record<string, any>[]
}

/** 消息角色 */
export type MessageRole = 'user' | 'agent' | 'system'

/** 聊天消息 */
export interface ChatMessage {
  id: string
  session_id: string
  seq: number
  role: MessageRole
  sender: string
  content: string
  metadata: Record<string, any> | null
  created_at: string
}

// ========== Session Group ==========

export interface SessionGroup {
  id: string
  name: string
  sessions: string[]
  collapsed: boolean
}

// ========== Work Panel ==========

export type WorkPanelType = 'diff' | 'preview' | 'deploy' | 'review' | 'audit' | 'timeline' | 'negotiation' | null

export interface WorkPanelState {
  active: WorkPanelType
  visible: boolean
  width: number
  diffData: DiffPanelData | null
  previewData: PreviewPanelData | null
  deployData: DeployPanelData | null
}

export interface DiffPanelData {
  filename: string
  diffBlocks?: FileDiff[]
  rawDiff?: string
  summary?: string
}

export interface FileDiff {
  filename: string
  status: 'added' | 'removed' | 'modified'
  additions: number
  deletions: number
  lines: string[]
}

export interface PreviewPanelData {
  htmlContent?: string
  previewUrl?: string
  filename?: string
}

export interface DeployPanelData {
  tasks: DeployTask[]
}

export interface DeployTask {
  id: string
  environment: string
  status: 'queued' | 'building' | 'deploying' | 'success' | 'failed'
  logs: string[]
  startedAt?: string
  finishedAt?: string
  accessUrl?: string
}

// ========== Pipeline / Orchestrator ==========

/** 执行模式：手动模式(用户 @Agent) 或 自主模式(自动流水线) */
export type ExecutionMode = 'manual' | 'auto'

/** 流水线复杂度模式 */
export type PipelineMode = 'flash' | 'standard' | 'enterprise'

/** 子任务执行状态 */
export type SubTaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'escalated'

/** 流水线阶段 */
export type PipelineStage = 'analyze' | 'plan' | 'design' | 'execute' | 'test' | 'review' | 'deliver'

/** 任务产物类型 */
export type TaskArtifactType = 'code' | 'doc' | 'diff' | 'plan' | 'test' | 'report'

/** 任务产物 */
export interface TaskArtifact {
  type: TaskArtifactType
  filename?: string
  content: string
  summary: string
}

/** 子任务定义 */
export interface SubTask {
  id: string
  pipelineId: string
  stage: PipelineStage
  description: string
  assignedAgents: string[]
  status: SubTaskStatus
  score: number | null
  retryCount: number
  artifacts: TaskArtifact[]
  createdAt: string
  startedAt: string | null
  finishedAt: string | null
}

/** 流水线状态 */
export interface PipelineState {
  id: string
  sessionId: string
  mode: PipelineMode
  stage: PipelineStage
  subTasks: SubTask[]
  currentSubTaskId: string | null
  totalScore: number
  status: 'running' | 'paused' | 'completed' | 'failed' | 'awaiting_review'
  createdAt: string
  updatedAt: string
}

/** 流水线阶段信息 */
export interface PipelineStageInfo {
  key: PipelineStage
  label: string
  icon: string
  description: string
}

/** 质量评分结果 */
export interface QualityScore {
  overall: number
  completeness: number
  errorRate: number
  tokenEfficiency: number
  feedback: string
}

// ========== Agent API Configuration ==========

/** 单个 Agent 的 API 配置 */
export interface AgentApiConfig {
  base_url: string
  api_key: string
  model: string
  temperature: number
  max_tokens: number
  timeout: number
}

/** 所有 Agent 类型的 API 配置映射 */
export type AgentApiConfigs = Record<string, AgentApiConfig>

/** Agent API 配置默认值 */
export const DEFAULT_AGENT_API_CONFIG: AgentApiConfig = {
  base_url: 'http://localhost:11434',
  api_key: '',
  model: '',
  temperature: 0.7,
  max_tokens: 1024,
  timeout: 60,
}

// ========== Settings ==========

/** 编排器设置（扩展） */
export interface OrchestratorSettings {
  taskGranularity: number
  autoInviteEnabled: boolean
  auditLevel: 'error_only' | 'key_nodes' | 'all'
  maxParallelWorkers: number
  crossSessionMemory: boolean
  executionMode: ExecutionMode
  qualityGateThreshold: number
  maxRetries: number
  autoModeKeywords: string[]
}

/** 流水线配置 */
export interface PipelineConfig {
  defaultMode: PipelineMode
  allowSkipStage: boolean
  requireHumanReview: boolean
  autoStartEnabled: boolean
}

export interface NotificationSettings {
  desktopEnabled: boolean
  soundAgentComplete: boolean
  soundError: boolean
  soundNewMessage: boolean
  taskTimeoutSeconds: number
  reminderDensity: 'high' | 'medium' | 'low'
}

export interface ToolSettings {
  sandboxImage: string
  sandboxNodeVersion: string
  diffEngine: string
  diffIgnoreWhitespace: boolean
  previewPortRange: string
  previewDomain: string
  deployTargets: DeployTarget[]
  webhookUrl: string
  webhookEnabled: boolean
}

/** 沙箱设置 */
export interface SandboxSettings {
  enabled: boolean
  permissionLevel: number
  dockerImage: string
  memoryLimit: string
  cpuLimit: number
  timeoutSeconds: number
  allowedCommands: string[]
  networkEnabled: boolean
  blockDeletePatterns: string[]
  blockNetworkPatterns: string[]
}

export interface DeployTarget {
  id: string
  name: string
  platform: string
  apiKey: string
  defaultParams: Record<string, string>
}

// ========== Agent Management (Settings) ==========

export interface ManagedAgent {
  id: string
  name: string
  adapterType: string
  skillTags: string[]
  status: 'online' | 'offline' | 'error'
  lastHeartbeat: string | null
  config: Record<string, any>
}

// ========== Session Templates ==========

export interface SessionTemplate {
  id: string
  name: string
  description: string
  mode: ChatMode
  agents: string[]
  icon: string
}

// ========== Code Review ==========

export type SeverityLevel = 'critical' | 'high' | 'medium' | 'low' | 'info'

export interface ReviewIssue {
  id: string
  severity: number
  severity_label: string
  severity_color: string
  category: string
  title: string
  description: string
  file_path: string
  line_start: number
  line_end: number
  code_snippet: string
  suggestion: string
  auto_fixable: boolean
  rule_id: string
  cwe_id: string
  owasp_category: string
}

export interface ReviewResult {
  scores: Record<string, number>
  results: Array<{
    reviewer_name: string
    issues: ReviewIssue[]
    stats: Record<string, number>
  }>
  summary: string
}

export interface ReviewAnalyzeRequest {
  code: string
  language: string
  modes?: string[]
  file_path?: string
  session_id?: string
}

export interface ReviewAnalyzeResponse {
  review_id: string
  result: ReviewResult
  scores: Record<string, number>
  summary: string
  execution_time_ms: number
}

export interface ReviewHistoryItem {
  id: string
  session_id: string | null
  file_path: string
  language: string
  scores: Record<string, number>
  modes: string[]
  status: string
  execution_time_ms: number
  created_at: string
  issue_count: number
}

export interface FixResult {
  success: boolean
  original_code: string
  fixed_code: string
  fixed_count: number
  failed_count: number
  model_used: string
}

// ========== Marketplace ==========

export interface AgentTemplate {
  id: string
  name: string
  display_name: string
  description: string
  version: string
  author: string
  tags: string[]
  agent_type: string
  model: string | null
  system_prompt: string
  skill_tags: string[]
  use_count: number
  rating: number
  rating_count: number
  is_builtin: boolean
  is_public: boolean
  config_schema: Record<string, any> | null
  default_params: Record<string, any> | null
  created_at: string
  updated_at: string
}

export interface WorkflowTemplate {
  id: string
  name: string
  display_name: string
  description: string
  version: string
  author: string
  tags: string[]
  agents: WorkflowTemplateAgent[]
  execution_mode: 'manual' | 'auto'
  pipeline_mode: 'flash' | 'standard' | 'enterprise'
  parameters: TemplateParameter[]
  default_params: Record<string, any>
  use_count: number
  is_builtin: boolean
  created_at: string
  updated_at: string
}

export interface WorkflowTemplateAgent {
  type: string
  name: string
  config: Record<string, any>
}

export interface TemplateParameter {
  name: string
  type: 'string' | 'select' | 'textarea'
  label: string
  required?: boolean
  placeholder?: string
  options?: string[]
  default?: string
}

export interface TemplateRating {
  id: string
  rating: number
  comment: string | null
  user_id: string | null
  created_at: string
}

export interface TemplateExport {
  version: string
  type: 'agent' | 'workflow'
  name: string
  exported_at: string
  data: Record<string, any>
}

export interface ImportResult {
  success: boolean
  message: string
  template_id: string | null
  is_update: boolean
}

export interface ShareLink {
  share_code: string
  template_id: string
  template_type: 'agent' | 'workflow'
  template_name: string
  expires_at: string | null
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface UseTemplateResult {
  session_id: string
  title: string
  mode: 'single' | 'group'
  agents: string[]
  agent_configs: Record<string, any>[]
}

export interface PlaygroundResult {
  type: string
  prompt: string
  response: string
  execution_time_ms: number
  token_usage?: number
}

export interface AgentStatInfo {
  call_count: number
  avg_duration_ms: number
  success_rate: number
  token_usage: number
  capabilities?: string[]
  use_cases?: string[]
}

export interface AgentStatsResponse {
  agents: Record<string, AgentStatInfo>
  total_calls: number
  total_tokens: number
}

export interface AgentDetailEnhanced {
  type: string
  class: string
  doc: string
  capabilities: string[]
  use_cases: string[]
  stats: AgentStatInfo
  config_schema: Record<string, any>
}

export interface PlaygroundHistoryItem {
  id: string
  agentType: string
  prompt: string
  response: string
  executionTimeMs: number
  tokenUsage?: number
  timestamp: string
}

// ========== Audit / 决策历史 ==========

export type DecisionType =
  | 'task_decomposition'
  | 'agent_selection'
  | 'code_generation'
  | 'review_judgment'
  | 'escalation'
  | 'unknown'

export interface AuditDecisionRecord {
  id: string
  session_id: string
  pipeline_id: string | null
  decision_type: DecisionType
  stage: PipelineStage | 'unknown'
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
  artifacts?: AuditArtifact[]
}

export interface AuditArtifact {
  id: string
  session_id: string
  decision_id: string | null
  artifact_type: 'code' | 'doc' | 'diff' | 'plan' | 'test' | 'report' | 'screenshot' | 'unknown'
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
  artifacts: AuditArtifact[]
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

// ========== Slash Command ==========

/**
 * Slash Command 命令分类
 */
export type SlashCommandCategory = 'workflow' | 'agent' | 'action' | 'config'

/**
 * Slash Command 快捷命令定义
 */
export interface SlashCommand {
  id: string
  name: string
  description: string
  aliases: string[]
  category: SlashCommandCategory
  icon: string
  agents?: string[]
  pipelineMode?: PipelineMode
  executionMode?: ExecutionMode
  systemPrompt?: string
  requiresArgs: boolean
  argsPrompt?: string
  argsTemplate?: string
  requiresConfirm?: boolean
}

// ========== Workflow Editor ==========

export interface WorkflowNodeConfig {
  label: string
  agentType?: string
  model?: string
  promptTemplate?: string
  outputFormat?: 'json' | 'text' | 'markdown'
  timeoutSeconds?: number
  retryCount?: number
  retryEnabled?: boolean
  conditionExpression?: string
  branches?: { label: string; expression: string; targetNodeId: string }[]
  httpMethod?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  httpUrl?: string
  httpHeaders?: Record<string, string>
  httpBody?: string
  codeLanguage?: string
  codeContent?: string
  fileOperation?: string
  filePath?: string
  loopMaxIterations?: number
  loopCondition?: string
  parallelBranches?: number
  cronExpression?: string
  webhookPath?: string
  subWorkflowId?: string
}

export interface WorkflowDag {
  nodes: DagNode[]
  edges: DagEdge[]
}

export interface WfTemplate {
  id: string
  name: string
  icon: string
  description: string
  category: string
  tags: string[]
  version: number
  usageCount: number
  rating: number
  dag: WorkflowDag
}

export interface GeneratedDagNode {
  id: string
  type: string
  label: string
  config: Record<string, any>
  position?: { x: number; y: number }
}

export interface GeneratedDagEdge {
  source: string
  target: string
  sourceHandle?: string
  targetHandle?: string
}

export interface GeneratedWorkflow {
  name: string
  description: string
  dag: {
    nodes: GeneratedDagNode[]
    edges: GeneratedDagEdge[]
  }
}

export interface GenerateWorkflowRequest {
  prompt: string
  name?: string
}

// ========== Model Service ==========

export interface ModelService {
  id: string
  name: string
  display_name: string
  service_type: 'ollama' | 'openai_compatible' | 'anthropic'
  base_url: string
  api_key: string
  default_model: string
  description: string
  created_at: string
  updated_at: string
}

export interface CreateModelServiceRequest {
  name: string
  display_name: string
  service_type: 'ollama' | 'openai_compatible' | 'anthropic'
  base_url: string
  api_key?: string
  default_model?: string
  description?: string
}

export interface UpdateModelServiceRequest {
  display_name?: string
  service_type?: 'ollama' | 'openai_compatible'
  base_url?: string
  api_key?: string
  default_model?: string
  description?: string
}

export interface AgentModelBinding {
  id: string
  agent_type: string
  model_service_id: string
  model_service_name: string
  override_model: string | null
  override_temperature: number | null
  override_max_tokens: number | null
}

// ========== Negotiation ==========

export type NegotiationStrategy = 'best_of_n' | 'merge' | 'debate' | 'chain'

export interface AgentProposal {
  id: string
  agent_type: string
  task: string
  output: string
  score: number
  score_details: Record<string, number>
  created_at: string
}

export interface NegotiationResult {
  id: string
  strategy: NegotiationStrategy
  task: string
  proposals: AgentProposal[]
  winner: AgentProposal | null
  merged_output: string | null
  conflict_files: Array<{
    file_path: string
    agents: string[]
    description: string
  }>
  rounds: number
  total_tokens: number
  duration_ms: number
}

export interface NegotiationProposalCompare {
  proposals: AgentProposal[]
  winner: AgentProposal | null
  task: string
  strategy: NegotiationStrategy
}

// ========== External Agent ==========

export interface ExternalAgent {
  id: string
  name: string
  adapter_type: 'claude_code' | 'codex' | 'custom'
  cli_path: string
  working_dir: string
  skill_tags: string[]
  description: string
  status: 'online' | 'offline' | 'unknown'
  created_at: string
  updated_at: string
}

export interface CreateExternalAgentRequest {
  name: string
  adapter_type: 'claude_code' | 'codex' | 'custom'
  cli_path?: string
  working_dir?: string
  api_key?: string
  env_vars?: Record<string, string>
  skill_tags?: string[]
  description?: string
}

export interface UpdateExternalAgentRequest {
  name?: string
  cli_path?: string
  working_dir?: string
  api_key?: string
  env_vars?: Record<string, string>
  skill_tags?: string[]
  description?: string
}