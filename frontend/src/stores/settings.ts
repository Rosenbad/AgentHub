import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import type {
  OrchestratorSettings,
  NotificationSettings,
  ToolSettings,
  DeployTarget,
  ManagedAgent,
  ExecutionMode,
  PipelineConfig,
  SandboxSettings,
  AgentApiConfig,
  AgentApiConfigs,
} from '@/types'
import { DEFAULT_AGENT_API_CONFIG } from '@/types'

export const useSettingsStore = defineStore('settings', () => {
  const orchestrator = ref<OrchestratorSettings>(loadFromStorage('orchestrator', {
    taskGranularity: 3,
    autoInviteEnabled: true,
    auditLevel: 'key_nodes',
    maxParallelWorkers: 3,
    crossSessionMemory: false,
    executionMode: 'manual' as ExecutionMode,
    qualityGateThreshold: 6,
    maxRetries: 2,
    autoModeKeywords: ['security', 'critical', 'compliance', 'enterprise', 'architecture', 'performance', 'scalability'],
  }))

  const pipelineConfig = ref<PipelineConfig>(loadFromStorage('pipelineConfig', {
    defaultMode: 'standard',
    allowSkipStage: true,
    requireHumanReview: false,
    autoStartEnabled: false,
  }))

  const notifications = ref<NotificationSettings>(loadFromStorage('notifications', {
    desktopEnabled: true,
    soundAgentComplete: true,
    soundError: true,
    soundNewMessage: false,
    taskTimeoutSeconds: 120,
    reminderDensity: 'medium',
  }))

  const tools = ref<ToolSettings>(loadFromStorage('tools', {
    sandboxImage: 'node:20-alpine',
    sandboxNodeVersion: '20',
    diffEngine: 'unified',
    diffIgnoreWhitespace: true,
    previewPortRange: '3000-3010',
    previewDomain: 'localhost',
    deployTargets: [],
    webhookUrl: '',
    webhookEnabled: false,
  }))

  const sandbox = ref<SandboxSettings>(loadFromStorage('sandbox', {
    enabled: true,
    permissionLevel: 2,
    dockerImage: 'python:3.11-slim',
    memoryLimit: '512m',
    cpuLimit: 1.0,
    timeoutSeconds: 60,
    allowedCommands: ['python', 'node', 'npm', 'pip', 'cargo'],
    networkEnabled: false,
    blockDeletePatterns: ['rm -rf /', 'del /f /s /q', 'format', 'shutil.rmtree'],
    blockNetworkPatterns: ['curl', 'wget', 'requests.get', 'requests.post', 'fetch('],
  }))

  const agentApiConfigs = ref<AgentApiConfigs>(loadFromStorage('agentApiConfigs', {}))
  const managedAgents = ref<ManagedAgent[]>(loadFromStorage('managedAgents', []))
  const globalSkillTags = ref<string[]>(loadFromStorage('skillTags', ['代码生成', '代码审查', '部署', '文档', '测试', '前端开发', '后端开发', '数据分析']))

  const onboardingCompleted = ref(loadFromStorage('onboardingCompleted', false))
  const defaultProjectPath = ref(loadFromStorage('defaultProjectPath', ''))

  watch(orchestrator, (val) => saveToStorage('orchestrator', val), { deep: true })
  watch(notifications, (val) => saveToStorage('notifications', val), { deep: true })
  watch(tools, (val) => saveToStorage('tools', val), { deep: true })
  watch(managedAgents, (val) => saveToStorage('managedAgents', val), { deep: true })
  watch(globalSkillTags, (val) => saveToStorage('skillTags', val), { deep: true })
  watch(onboardingCompleted, (val) => saveToStorage('onboardingCompleted', val))
  watch(pipelineConfig, (val) => saveToStorage('pipelineConfig', val), { deep: true })
  watch(sandbox, (val) => saveToStorage('sandbox', val), { deep: true })
  watch(agentApiConfigs, (val) => saveToStorage('agentApiConfigs', val), { deep: true })
  watch(defaultProjectPath, (val) => saveToStorage('defaultProjectPath', val))

  function setExecutionMode(mode: ExecutionMode) {
    orchestrator.value.executionMode = mode
  }

  function updateOrchestrator(updates: Partial<OrchestratorSettings>) {
    Object.assign(orchestrator.value, updates)
  }

  function updatePipelineConfig(updates: Partial<PipelineConfig>) {
    Object.assign(pipelineConfig.value, updates)
  }

  function addDeployTarget(target: DeployTarget) {
    tools.value.deployTargets.push(target)
  }

  function removeDeployTarget(id: string) {
    tools.value.deployTargets = tools.value.deployTargets.filter(t => t.id !== id)
  }

  function updateDeployTarget(id: string, updates: Partial<DeployTarget>) {
    const t = tools.value.deployTargets.find(d => d.id === id)
    if (t) Object.assign(t, updates)
  }

  function addManagedAgent(agent: ManagedAgent) {
    managedAgents.value.push(agent)
  }

  function removeManagedAgent(id: string) {
    managedAgents.value = managedAgents.value.filter(a => a.id !== id)
  }

  function updateManagedAgent(id: string, updates: Partial<ManagedAgent>) {
    const a = managedAgents.value.find(m => m.id === id)
    if (a) Object.assign(a, updates)
  }

  function addSkillTag(tag: string) {
    if (!globalSkillTags.value.includes(tag)) {
      globalSkillTags.value.push(tag)
    }
  }

  function removeSkillTag(tag: string) {
    globalSkillTags.value = globalSkillTags.value.filter(t => t !== tag)
  }

  function completeOnboarding() {
    onboardingCompleted.value = true
  }

  function setDefaultProjectPath(path: string) {
    defaultProjectPath.value = path
  }

  /** 获取指定 Agent 类型的 API 配置（无则返回默认值） */
  function getAgentApiConfig(agentType: string): AgentApiConfig {
    return agentApiConfigs.value[agentType] || { ...DEFAULT_AGENT_API_CONFIG }
  }

  /** 设置指定 Agent 类型的 API 配置 */
  function setAgentApiConfig(agentType: string, config: Partial<AgentApiConfig>) {
    const current = agentApiConfigs.value[agentType] || { ...DEFAULT_AGENT_API_CONFIG }
    agentApiConfigs.value[agentType] = { ...current, ...config }
  }

  /** 重置指定 Agent 类型的 API 配置为默认值 */
  function resetAgentApiConfig(agentType: string) {
    delete agentApiConfigs.value[agentType]
  }

  return {
    orchestrator,
    notifications,
    tools,
    sandbox,
    managedAgents,
    globalSkillTags,
    onboardingCompleted,
    defaultProjectPath,
    pipelineConfig,
    agentApiConfigs,
    getAgentApiConfig,
    setAgentApiConfig,
    resetAgentApiConfig,
    addDeployTarget,
    removeDeployTarget,
    updateDeployTarget,
    addManagedAgent,
    removeManagedAgent,
    updateManagedAgent,
    addSkillTag,
    removeSkillTag,
    completeOnboarding,
    setDefaultProjectPath,
    setExecutionMode,
    updateOrchestrator,
    updatePipelineConfig,
  }
})

function loadFromStorage<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(`agentHub_${key}`)
    if (raw) return JSON.parse(raw)
  } catch (e) {
    console.warn(`[Settings] Failed to load "${key}" from localStorage:`, e)
  }
  return fallback
}

function saveToStorage(key: string, value: any) {
  try {
    localStorage.setItem(`agentHub_${key}`, JSON.stringify(value))
  } catch (e) {
    console.warn(`[Settings] Failed to save "${key}" to localStorage:`, e)
  }
}