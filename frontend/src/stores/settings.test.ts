import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { nextTick } from 'vue'
import { useSettingsStore } from '@/stores/settings'

// Mock localStorage
const localStorageMock = (() => {
  let store: Record<string, string> = {}
  return {
    getItem: (key: string) => store[key] ?? null,
    setItem: (key: string, value: string) => { store[key] = value },
    removeItem: (key: string) => { delete store[key] },
    clear: () => { store = {} },
  }
})()

Object.defineProperty(globalThis, 'localStorage', { value: localStorageMock })

describe('Settings Store', () => {
  beforeEach(() => {
    localStorageMock.clear()
    setActivePinia(createPinia())
  })

  it('should initialize with default values', () => {
    const store = useSettingsStore()
    expect(store.orchestrator.taskGranularity).toBe(3)
    expect(store.orchestrator.autoInviteEnabled).toBe(true)
    expect(store.orchestrator.executionMode).toBe('manual')
    expect(store.pipelineConfig.defaultMode).toBe('standard')
    expect(store.pipelineConfig.allowSkipStage).toBe(true)
    expect(store.notifications.desktopEnabled).toBe(true)
    expect(store.tools.sandboxImage).toBe('node:20-alpine')
  })

  it('should load values from localStorage', () => {
    localStorageMock.setItem('agentHub_orchestrator', JSON.stringify({
      taskGranularity: 5,
      autoInviteEnabled: false,
      auditLevel: 'full',
      maxParallelWorkers: 6,
      crossSessionMemory: true,
      executionMode: 'auto',
      qualityGateThreshold: 8,
      maxRetries: 3,
      autoModeKeywords: ['test'],
    }))
    localStorageMock.setItem('agentHub_pipelineConfig', JSON.stringify({
      defaultMode: 'fast',
      allowSkipStage: false,
      requireHumanReview: true,
      autoStartEnabled: true,
    }))

    setActivePinia(createPinia())
    const store = useSettingsStore()

    expect(store.orchestrator.taskGranularity).toBe(5)
    expect(store.orchestrator.autoInviteEnabled).toBe(false)
    expect(store.orchestrator.executionMode).toBe('auto')
    expect(store.pipelineConfig.defaultMode).toBe('fast')
    expect(store.pipelineConfig.requireHumanReview).toBe(true)
  })

  it('should update orchestrator settings', () => {
    const store = useSettingsStore()
    store.updateOrchestrator({ taskGranularity: 7, executionMode: 'auto' })
    expect(store.orchestrator.taskGranularity).toBe(7)
    expect(store.orchestrator.executionMode).toBe('auto')
    // Other fields should be preserved
    expect(store.orchestrator.autoInviteEnabled).toBe(true)
  })

  it('should update pipeline config', () => {
    const store = useSettingsStore()
    store.updatePipelineConfig({ defaultMode: 'fast', requireHumanReview: true })
    expect(store.pipelineConfig.defaultMode).toBe('fast')
    expect(store.pipelineConfig.requireHumanReview).toBe(true)
    expect(store.pipelineConfig.allowSkipStage).toBe(true) // preserved
  })

  it('should set execution mode', () => {
    const store = useSettingsStore()
    store.setExecutionMode('auto')
    expect(store.orchestrator.executionMode).toBe('auto')
  })

  it('should persist settings to localStorage after update', async () => {
    const store = useSettingsStore()
    store.updateOrchestrator({ taskGranularity: 9 })
    await nextTick()
    const stored = JSON.parse(localStorageMock.getItem('agentHub_orchestrator')!)
    expect(stored.taskGranularity).toBe(9)
  })

  it('should add and remove deploy targets', () => {
    const store = useSettingsStore()
    const initialLength = store.tools.deployTargets.length
    store.addDeployTarget({
      name: 'test-target',
      type: 'docker',
      config: { host: 'localhost' },
    })
    expect(store.tools.deployTargets.length).toBe(initialLength + 1)
    const added = store.tools.deployTargets[store.tools.deployTargets.length - 1]
    store.removeDeployTarget(added.id)
    expect(store.tools.deployTargets.length).toBe(initialLength)
  })

  it('should add and remove managed agents', () => {
    const store = useSettingsStore()
    const initialLength = store.managedAgents.length
    store.addManagedAgent({
      name: 'test-agent',
      type: 'llm',
      systemPrompt: 'You are a test agent',
      model: 'gpt-4',
    })
    expect(store.managedAgents.length).toBe(initialLength + 1)
    const added = store.managedAgents[store.managedAgents.length - 1]
    store.removeManagedAgent(added.id)
    expect(store.managedAgents.length).toBe(initialLength)
  })

  it('should add and remove skill tags', () => {
    const store = useSettingsStore()
    store.addSkillTag('testing')
    expect(store.globalSkillTags).toContain('testing')
    // Adding duplicate should not add again
    store.addSkillTag('testing')
    expect(store.globalSkillTags.filter(t => t === 'testing').length).toBe(1)
    store.removeSkillTag('testing')
    expect(store.globalSkillTags).not.toContain('testing')
  })

  it('should complete onboarding', () => {
    const store = useSettingsStore()
    expect(store.onboardingCompleted).toBe(false)
    store.completeOnboarding()
    expect(store.onboardingCompleted).toBe(true)
  })

  it('should handle corrupted localStorage gracefully', () => {
    localStorageMock.setItem('agentHub_orchestrator', 'not-valid-json{{{')
    setActivePinia(createPinia())
    const store = useSettingsStore()
    // Should fall back to defaults
    expect(store.orchestrator.taskGranularity).toBe(3)
  })
})
