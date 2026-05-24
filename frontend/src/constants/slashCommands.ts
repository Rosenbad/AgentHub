import type { ExecutionMode, PipelineMode } from '@/types'

export const categoryLabels: Record<string, string> = {
  workflow: '工作流',
  agent: 'Agent',
  action: '操作',
  config: '配置',
}

export interface SlashCommandFull {
  id: string
  name: string
  description: string
  aliases: string[]
  category: 'workflow' | 'agent' | 'action' | 'config'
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

export const SLASH_COMMANDS: SlashCommandFull[] = [
  {
    id: 'build',
    name: 'build',
    description: '全栈开发：分析需求 → 代码生成 → 审查 → 部署',
    aliases: ['/b', '/构建', '/开发'],
    category: 'workflow',
    icon: '🤖',
    agents: ['llm', 'code'],
    pipelineMode: 'standard',
    executionMode: 'auto',
    requiresArgs: true,
    argsPrompt: '描述你想要构建的功能...',
  },
  {
    id: 'review',
    name: 'review',
    description: '代码审查：安全 + 性能 + 风格全面审查',
    aliases: ['/r', '/审查', '/review'],
    category: 'workflow',
    icon: '🔍',
    agents: ['code'],
    executionMode: 'auto',
    requiresArgs: false,
  },
  {
    id: 'fix',
    name: 'fix',
    description: '快速修复：分析并修复代码问题',
    aliases: ['/f', '/修复', '/fix'],
    category: 'workflow',
    icon: '🔧',
    agents: ['llm', 'code'],
    pipelineMode: 'flash',
    executionMode: 'auto',
    requiresArgs: true,
    argsPrompt: '描述要修复的问题或粘贴错误信息...',
  },
  {
    id: 'deploy',
    name: 'deploy',
    description: '一键部署：构建 → 测试 → 部署到指定环境',
    aliases: ['/d', '/部署', '/deploy'],
    category: 'workflow',
    icon: '🚀',
    agents: ['llm', 'code'],
    pipelineMode: 'standard',
    executionMode: 'auto',
    requiresArgs: true,
    argsPrompt: '选择部署环境 (production / staging / preview)',
    argsTemplate: '{env}',
  },
  {
    id: 'test',
    name: 'test',
    description: '生成并执行测试用例',
    aliases: ['/t', '/测试', '/test'],
    category: 'workflow',
    icon: '🧪',
    agents: ['llm'],
    executionMode: 'auto',
    requiresArgs: true,
    argsPrompt: '指定要测试的文件或功能...',
  },
  {
    id: 'security',
    name: 'security',
    description: '安全审查：OWASP Top 10 全面检查',
    aliases: ['/sec', '/安全', '/security'],
    category: 'workflow',
    icon: '🔒',
    agents: ['llm', 'code'],
    pipelineMode: 'flash',
    executionMode: 'auto',
    requiresArgs: false,
  },
  {
    id: 'docs',
    name: 'docs',
    description: '生成技术文档：README / API 文档 / 架构说明',
    aliases: ['/doc', '/文档', '/docs'],
    category: 'workflow',
    icon: '📝',
    agents: ['llm'],
    executionMode: 'manual',
    requiresArgs: true,
    argsPrompt: '选择文档类型 (readme / api / arch)',
    argsTemplate: '{type}',
  },
  {
    id: 'refactor',
    name: 'refactor',
    description: '代码重构：改善代码质量同时保持功能不变',
    aliases: ['/ref', '/重构', '/refactor'],
    category: 'workflow',
    icon: '♻️',
    agents: ['llm', 'code'],
    pipelineMode: 'standard',
    executionMode: 'manual',
    requiresArgs: true,
    argsPrompt: '描述重构目标或指定文件...',
  },
  {
    id: 'explain',
    name: 'explain',
    description: '代码解释：详细解释选中代码的工作原理',
    aliases: ['/exp', '/解释', '/explain'],
    category: 'agent',
    icon: '💡',
    agents: ['llm'],
    executionMode: 'manual',
    requiresArgs: false,
  },
  {
    id: 'mode-auto',
    name: 'mode:auto',
    description: '切换到自主执行模式',
    aliases: ['/auto'],
    category: 'config',
    icon: '⚡',
    executionMode: 'auto',
    requiresArgs: false,
  },
  {
    id: 'mode-manual',
    name: 'mode:manual',
    description: '切换到手动执行模式',
    aliases: ['/manual'],
    category: 'config',
    icon: '🖱️',
    executionMode: 'manual',
    requiresArgs: false,
  },
]