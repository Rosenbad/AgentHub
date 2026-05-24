import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type {
  Workflow,
  WorkflowRun,
  DagDefinition,
  DagNode,
  DagEdge,
  AgentType,
  NodeExecutionState,
  RunResult,
} from '@/types'
import * as api from '@/api'

export const useWorkflowStore = defineStore('workflow', () => {
  // ===== State =====
  const workflows = ref<Workflow[]>([])
  const currentWorkflow = ref<Workflow | null>(null)
  const runs = ref<WorkflowRun[]>([])
  const currentRun = ref<WorkflowRun | null>(null)
  const agents = ref<AgentType>({})
  const nodeStates = ref<Record<string, NodeExecutionState>>({})
  const loading = ref(false)
  const running = ref(false)

  // ===== Getters =====
  const dag = computed<DagDefinition | null>(() => currentWorkflow.value?.dag ?? null)
  const dagNodes = computed<DagNode[]>(() => dag.value?.nodes ?? [])
  const dagEdges = computed<DagEdge[]>(() => dag.value?.edges ?? [])

  // ===== Actions =====

  /** 加载 Agent 类型列表 */
  async function loadAgents() {
    try {
      agents.value = await api.fetchAgents()
    } catch (err) {
      console.error('Failed to load agents:', err)
      agents.value = {}
    }
  }

  /** 加载工作流列表 */
  async function loadWorkflows() {
    loading.value = true
    try {
      workflows.value = await api.fetchWorkflows()
    } finally {
      loading.value = false
    }
  }

  /** 加载单个工作流 */
  async function loadWorkflow(id: string) {
    loading.value = true
    try {
      currentWorkflow.value = await api.fetchWorkflow(id)
    } finally {
      loading.value = false
    }
  }

  /** 创建工作流 */
  async function createWorkflow(name: string, description: string, dag: DagDefinition): Promise<Workflow> {
    const wf = await api.createWorkflow({ name, description, dag })
    workflows.value.push(wf)
    return wf
  }

  /** 更新工作流 */
  async function updateWorkflow(id: string, data: { name?: string; description?: string; dag?: DagDefinition }) {
    currentWorkflow.value = await api.updateWorkflow(id, data)
    const idx = workflows.value.findIndex(w => w.id === id)
    if (idx >= 0) workflows.value[idx] = currentWorkflow.value
  }

  /** 删除工作流 */
  async function deleteWorkflow(id: string) {
    await api.deleteWorkflow(id)
    workflows.value = workflows.value.filter(w => w.id !== id)
    if (currentWorkflow.value?.id === id) currentWorkflow.value = null
  }

  /** 同步执行工作流 */
  async function executeWorkflow(id: string): Promise<RunResult> {
    running.value = true
    try {
      // 将所有节点设为 idle
      const wf = workflows.value.find(w => w.id === id) ?? currentWorkflow.value
      if (wf) {
        for (const n of wf.dag.nodes) {
          nodeStates.value[n.id] = { nodeId: n.id, status: 'idle' }
        }
      }
      const result = await api.runWorkflow(id)
      // 更新节点状态
      if (result.result) {
        for (const [nodeId, output] of Object.entries(result.result)) {
          const state = nodeStates.value[nodeId]
          if (state) {
            state.status = 'completed'
            state.output = output
          }
        }
      }
      // 重新加载 runs
      await loadRuns(id)
      return result
    } finally {
      running.value = false
    }
  }

  /** 加载某工作流的执行记录 */
  async function loadRuns(workflowId: string) {
    runs.value = await api.fetchRuns(workflowId)
  }

  /** 加载单次执行详情 */
  async function loadRunDetail(runId: string) {
    currentRun.value = await api.fetchRunDetail(runId)
  }

  /** 重置节点状态 */
  function resetNodeStates() {
    nodeStates.value = {}
  }

  return {
    // state
    workflows,
    currentWorkflow,
    runs,
    currentRun,
    agents,
    nodeStates,
    loading,
    running,
    // getters
    dag,
    dagNodes,
    dagEdges,
    // actions
    loadAgents,
    loadWorkflows,
    loadWorkflow,
    createWorkflow,
    updateWorkflow,
    deleteWorkflow,
    executeWorkflow,
    loadRuns,
    loadRunDetail,
    resetNodeStates,
  }
})
