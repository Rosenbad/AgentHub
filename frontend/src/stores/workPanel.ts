import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import type { WorkPanelType, DiffPanelData, PreviewPanelData, DeployPanelData, DeployTask, ReviewResult, ReviewIssue, NegotiationProposalCompare, AgentProposal } from '@/types'

export interface NegotiationProgressEvent {
  event: string
  data: any
  time: number
}

export interface NegotiationLiveState {
  negotiating: boolean
  progressEvents: NegotiationProgressEvent[]
  currentStep: string
  result: any | null
  agentOutputs: Record<string, string>  // agent_type -> output
}

export const useWorkPanelStore = defineStore('workPanel', () => {
  const active = ref<WorkPanelType>(null)
  const visible = ref(false)
  const width = ref(420)

  const diffData = ref<DiffPanelData | null>(null)
  const previewData = ref<PreviewPanelData | null>(null)
  const deployTasks = ref<DeployTask[]>([])
  const reviewResult = ref<ReviewResult | null>(null)
  const highlightedLines = ref<{ start: number; end: number } | null>(null)

  // 协商实时状态
  const negotiationLive = ref<NegotiationLiveState>({
    negotiating: false,
    progressEvents: [],
    currentStep: '',
    result: null,
    agentOutputs: {},
  })

  // 协商方案对比数据（用于 Diff 面板）
  const negotiationDiff = ref<NegotiationProposalCompare | null>(null)

  const persistedWidth = localStorage.getItem('workPanelWidth')
  if (persistedWidth) {
    width.value = parseInt(persistedWidth) || 420
  }

  watch(width, (val) => {
    localStorage.setItem('workPanelWidth', String(val))
  })

  function openDiff(data: DiffPanelData) {
    diffData.value = data
    active.value = 'diff'
    visible.value = true
  }

  function openPreview(data: PreviewPanelData) {
    previewData.value = data
    active.value = 'preview'
    visible.value = true
  }

  function openDeploy() {
    active.value = 'deploy'
    visible.value = true
  }

  function openReview(result?: ReviewResult) {
    if (result) {
      reviewResult.value = result
    }
    active.value = 'review'
    visible.value = true
  }

  function openAudit() {
    active.value = 'audit'
    visible.value = true
  }

  function openTimeline() {
    active.value = 'timeline'
    visible.value = true
  }

  function openNegotiation() {
    active.value = 'negotiation'
    visible.value = true
  }

  function toggle() {
    visible.value = !visible.value
  }

  function close() {
    visible.value = false
  }

  function switchTab(type: WorkPanelType) {
    if (active.value === type && visible.value) {
      visible.value = false
    } else {
      active.value = type
      visible.value = true
    }
  }

  function addDeployTask(task: DeployTask) {
    const existing = deployTasks.value.find(t => t.id === task.id)
    if (existing) {
      Object.assign(existing, task)
    } else {
      deployTasks.value.unshift(task)
    }
  }

  function updateDeployTask(taskId: string, updates: Partial<DeployTask>) {
    const task = deployTasks.value.find(t => t.id === taskId)
    if (task) {
      Object.assign(task, updates)
    }
  }

  function appendDeployLog(taskId: string, log: string) {
    const task = deployTasks.value.find(t => t.id === taskId)
    if (task) {
      task.logs.push(log)
    }
  }

  function highlightLine(start: number, end: number) {
    highlightedLines.value = { start, end }
    if (active.value !== 'diff') {
      active.value = 'diff'
      visible.value = true
    }
    setTimeout(() => {
      highlightedLines.value = null
    }, 3000)
  }

  function setReviewResult(result: ReviewResult | null) {
    reviewResult.value = result
  }

  // 协商实时状态操作
  function startNegotiation() {
    negotiationLive.value = {
      negotiating: true,
      progressEvents: [],
      currentStep: '',
      result: null,
      agentOutputs: {},
    }
    negotiationDiff.value = null
  }

  function pushNegotiationEvent(event: NegotiationProgressEvent) {
    negotiationLive.value.progressEvents.push(event)
    if (event.data?.message) {
      negotiationLive.value.currentStep = event.data.message
    }
    // 实时更新 agent 输出内容
    if (event.event === 'agent_content' && event.data?.agent_type) {
      console.log('[Store] Updating agent output:', event.data.agent_type, 'content length:', event.data.content?.length)
      negotiationLive.value.agentOutputs[event.data.agent_type] = event.data.content || ''
    }
  }

  function finishNegotiation(result: any) {
    negotiationLive.value.negotiating = false
    negotiationLive.value.result = result
    // 提取各 agent 的输出
    if (result?.proposals) {
      for (const p of result.proposals) {
        negotiationLive.value.agentOutputs[p.agent_type] = p.output
      }
    }
  }

  function failNegotiation(error: string) {
    negotiationLive.value.negotiating = false
    negotiationLive.value.progressEvents.push({
      event: 'error',
      data: { message: error },
      time: Date.now(),
    })
  }

  function clearNegotiation() {
    negotiationLive.value = {
      negotiating: false,
      progressEvents: [],
      currentStep: '',
      result: null,
      agentOutputs: {},
    }
    negotiationDiff.value = null
  }

  function openNegotiationDiff(data: NegotiationProposalCompare) {
    negotiationDiff.value = data
    active.value = 'diff'
    visible.value = true
  }

  function selectProposalWinner(proposal: AgentProposal) {
    if (negotiationDiff.value) {
      negotiationDiff.value.winner = proposal
    }
    if (negotiationLive.value.result) {
      negotiationLive.value.result.winner = proposal
    }
  }

  return {
    active,
    visible,
    width,
    diffData,
    previewData,
    deployTasks,
    reviewResult,
    highlightedLines,
    negotiationLive,
    negotiationDiff,
    openDiff,
    openPreview,
    openDeploy,
    openReview,
    openAudit,
    openTimeline,
    openNegotiation,
    toggle,
    close,
    switchTab,
    addDeployTask,
    updateDeployTask,
    appendDeployLog,
    highlightLine,
    setReviewResult,
    startNegotiation,
    pushNegotiationEvent,
    finishNegotiation,
    failNegotiation,
    clearNegotiation,
    openNegotiationDiff,
    selectProposalWinner,
  }
})