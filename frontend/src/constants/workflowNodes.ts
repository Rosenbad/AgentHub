export type WfNodeCategory = 'trigger' | 'agent' | 'tool' | 'logic' | 'end'

export type WfNodeStatus = 'idle' | 'pending' | 'running' | 'completed' | 'failed' | 'paused'

export type WfRunStatus = 'ready' | 'running' | 'paused' | 'completed' | 'failed'

export interface WfNodeDefinition {
  type: string
  category: WfNodeCategory
  label: string
  icon: string
  description: string
  defaultLabel: string
  inputs: number
  outputs: number
  color: string
}

export interface WfNodeConfig {
  label: string
  agentType?: string
  model?: string
  promptTemplate?: string
  outputFormat?: 'json' | 'text' | 'markdown'
  timeoutSeconds?: number
  retryCount?: number
  retryEnabled?: boolean
  conditionExpression?: string
  branches?: WfBranchCondition[]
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

export interface WfBranchCondition {
  label: string
  expression: string
  targetNodeId: string
}

export interface WfNodeData {
  type: string
  category: WfNodeCategory
  config: WfNodeConfig
  icon: string
  color: string
}

export const NODE_DEFINITIONS: WfNodeDefinition[] = [
  {
    type: 'manualTrigger',
    category: 'trigger',
    label: '手动触发',
    icon: '🖐️',
    description: '手动点击运行按钮启动工作流',
    defaultLabel: '手动触发',
    inputs: 0,
    outputs: 1,
    color: '#6366f1',
  },
  {
    type: 'cronTrigger',
    category: 'trigger',
    label: '定时触发',
    icon: '⏰',
    description: '按 Cron 表达式定时自动执行工作流',
    defaultLabel: '定时触发',
    inputs: 0,
    outputs: 1,
    color: '#6366f1',
  },
  {
    type: 'webhookTrigger',
    category: 'trigger',
    label: 'Webhook',
    icon: '🔗',
    description: '通过 HTTP Webhook 回调触发工作流',
    defaultLabel: 'Webhook',
    inputs: 0,
    outputs: 1,
    color: '#6366f1',
  },
  {
    type: 'codeGenAgent',
    category: 'agent',
    label: '代码生成',
    icon: '🤖',
    description: '代码生成 Agent 节点：根据需求描述生成代码',
    defaultLabel: '代码生成',
    inputs: 1,
    outputs: 1,
    color: '#8b5cf6',
  },
  {
    type: 'codeReviewAgent',
    category: 'agent',
    label: '代码审查',
    icon: '🔍',
    description: '代码审查 Agent 节点：对代码进行安全、性能、风格多维度审查',
    defaultLabel: '代码审查',
    inputs: 1,
    outputs: 1,
    color: '#8b5cf6',
  },
  {
    type: 'deployAgent',
    category: 'agent',
    label: '部署',
    icon: '🚀',
    description: '部署 Agent 节点：将代码部署到指定环境',
    defaultLabel: '部署',
    inputs: 1,
    outputs: 1,
    color: '#8b5cf6',
  },
  {
    type: 'docAgent',
    category: 'agent',
    label: '文档生成',
    icon: '📝',
    description: '文档生成 Agent 节点：自动生成技术文档',
    defaultLabel: '文档生成',
    inputs: 1,
    outputs: 1,
    color: '#8b5cf6',
  },
  {
    type: 'testAgent',
    category: 'agent',
    label: '测试',
    icon: '🧪',
    description: '测试 Agent 节点：自动生成并执行测试用例',
    defaultLabel: '测试',
    inputs: 1,
    outputs: 1,
    color: '#8b5cf6',
  },
  {
    type: 'httpRequest',
    category: 'tool',
    label: 'HTTP 请求',
    icon: '🌐',
    description: '发送 HTTP 请求，支持 GET/POST/PUT/DELETE',
    defaultLabel: 'HTTP 请求',
    inputs: 1,
    outputs: 1,
    color: '#06b6d4',
  },
  {
    type: 'codeExecute',
    category: 'tool',
    label: '代码执行',
    icon: '⚡',
    description: '在沙箱中执行代码片段',
    defaultLabel: '代码执行',
    inputs: 1,
    outputs: 1,
    color: '#06b6d4',
  },
  {
    type: 'fileOperation',
    category: 'tool',
    label: '文件操作',
    icon: '📁',
    description: '读取、写入、删除文件操作',
    defaultLabel: '文件操作',
    inputs: 1,
    outputs: 1,
    color: '#06b6d4',
  },
  {
    type: 'condition',
    category: 'logic',
    label: '条件判断',
    icon: '🔀',
    description: '根据条件表达式分流到不同分支',
    defaultLabel: '条件判断',
    inputs: 1,
    outputs: 3,
    color: '#f59e0b',
  },
  {
    type: 'loop',
    category: 'logic',
    label: '循环',
    icon: '🔄',
    description: '对数据集或条件进行循环迭代',
    defaultLabel: '循环',
    inputs: 1,
    outputs: 2,
    color: '#f59e0b',
  },
  {
    type: 'parallel',
    category: 'logic',
    label: '并行分支',
    icon: '⑂',
    description: '将任务同时派发给多个节点并行执行',
    defaultLabel: '并行分支',
    inputs: 1,
    outputs: 3,
    color: '#f59e0b',
  },
  {
    type: 'end',
    category: 'end',
    label: '结束',
    icon: '✅',
    description: '工作流结束节点，标记流程终点',
    defaultLabel: '结束',
    inputs: 1,
    outputs: 0,
    color: '#10b981',
  },
]

export function getNodeDefinition(type: string): WfNodeDefinition | undefined {
  return NODE_DEFINITIONS.find(n => n.type === type)
}

export function getNodesByCategory(category: WfNodeCategory): WfNodeDefinition[] {
  return NODE_DEFINITIONS.filter(n => n.category === category)
}

export const CATEGORY_GROUPS: { category: WfNodeCategory; label: string; icon: string }[] = [
  { category: 'trigger', label: '触发器', icon: '🏠' },
  { category: 'agent', label: 'Agent', icon: '🤖' },
  { category: 'tool', label: '工具', icon: '🔧' },
  { category: 'logic', label: '逻辑', icon: '🔄' },
  { category: 'end', label: '结束', icon: '✅' },
]

export const DEFAULT_NODE_POSITION = { x: 250, y: 200 }