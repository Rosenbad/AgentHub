import { defineStore } from 'pinia'
import { ref, computed, shallowRef } from 'vue'
import type { Node, Edge, Connection } from '@vue-flow/core'
import {
  type WfNodeConfig,
  type WfNodeData,
  type WfNodeStatus,
  type WfRunStatus,
  DEFAULT_NODE_POSITION,
  getNodeDefinition,
} from '@/constants/workflowNodes'

interface HistorySnapshot {
  nodes: Node[]
  edges: Edge[]
}

interface DagNode {
  id: string
  type: string
  config: WfNodeConfig
}

interface DagEdge {
  source: string
  target: string
}

export const useWorkflowEditorStore = defineStore('workflowEditor', () => {
  const nodes = ref<Node[]>([])
  const edges = ref<Edge[]>([])
  const selectedNodeId = ref<string | null>(null)
  const workflowName = ref('')
  const workflowDescription = ref('')
  const runStatus = ref<WfRunStatus>('ready')
  const nodeExecutionStates = ref<Record<string, WfNodeStatus>>({})
  const debugMode = ref(false)
  const debugBreakpoints = shallowRef<Set<string>>(new Set())
  const isDirty = ref(false)
  const isPublished = ref(false)
  const publishedVersion = ref(0)
  const draftVersion = ref(1)
  const undoStack = ref<HistorySnapshot[]>([])
  const redoStack = ref<HistorySnapshot[]>([])

  const getSelectedNode = computed<Node | null>(() => {
    if (!selectedNodeId.value) return null
    return nodes.value.find(n => n.id === selectedNodeId.value) ?? null
  })

  const canUndo = computed(() => undoStack.value.length > 0)
  const canRedo = computed(() => redoStack.value.length > 0)

  function generateNodeId(): string {
    return `node_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  }

  function generateEdgeId(source: string, target: string): string {
    return `edge_${source}_${target}_${Date.now()}`
  }

  function cloneSnapshot(): HistorySnapshot {
    return {
      nodes: JSON.parse(JSON.stringify(nodes.value)),
      edges: JSON.parse(JSON.stringify(edges.value)),
    }
  }

  const MAX_HISTORY = 50

  function saveHistory() {
    undoStack.value.push(cloneSnapshot())
    // 限制 undo 栈大小，防止内存无限增长
    if (undoStack.value.length > MAX_HISTORY) {
      undoStack.value = undoStack.value.slice(-MAX_HISTORY)
    }
    redoStack.value = []
    isDirty.value = true
  }

  function addNode(nodeType: string, position?: { x: number; y: number }) {
    const def = getNodeDefinition(nodeType)
    if (!def) return

    const id = generateNodeId()
    const pos = position ?? {
      x: DEFAULT_NODE_POSITION.x + nodes.value.length * 50,
      y: DEFAULT_NODE_POSITION.y + nodes.value.length * 30,
    }

    const data: WfNodeData = {
      type: nodeType,
      category: def.category,
      config: { label: def.defaultLabel },
      icon: def.icon,
      color: def.color,
    }

    const node: Node = {
      id,
      type: def.category,
      position: pos,
      data,
    }

    saveHistory()
    nodes.value.push(node)
    nodeExecutionStates.value[id] = 'idle'
  }

  function removeNode(nodeId: string) {
    saveHistory()
    nodes.value = nodes.value.filter(n => n.id !== nodeId)
    edges.value = edges.value.filter(e => e.source !== nodeId && e.target !== nodeId)
    if (selectedNodeId.value === nodeId) {
      selectedNodeId.value = null
    }
    delete nodeExecutionStates.value[nodeId]
  }

  function updateNodeConfig(nodeId: string, config: Partial<WfNodeConfig>) {
    const node = nodes.value.find(n => n.id === nodeId)
    if (!node) return
    const data = node.data as WfNodeData
    data.config = { ...data.config, ...config }
    node.data = { ...data }
  }

  function updateNodePosition(nodeId: string, position: { x: number; y: number }) {
    const node = nodes.value.find(n => n.id === nodeId)
    if (!node) return
    node.position = position
  }

  function selectNode(nodeId: string | null) {
    selectedNodeId.value = nodeId
  }

  function addEdge(connection: Connection) {
    if (!connection.source || !connection.target) return
    if (connection.source === connection.target) return

    const exists = edges.value.some(
      e => e.source === connection.source && e.target === connection.target,
    )
    if (exists) return

    const edge: Edge = {
      id: generateEdgeId(connection.source, connection.target),
      source: connection.source,
      target: connection.target,
      sourceHandle: connection.sourceHandle ?? undefined,
      targetHandle: connection.targetHandle ?? undefined,
    }

    saveHistory()
    edges.value.push(edge)
  }

  function removeEdge(edgeId: string) {
    saveHistory()
    edges.value = edges.value.filter(e => e.id !== edgeId)
  }

  function undo() {
    if (!canUndo.value) return
    redoStack.value.push(cloneSnapshot())
    const snapshot = undoStack.value.pop()!
    nodes.value = snapshot.nodes
    edges.value = snapshot.edges
  }

  function redo() {
    if (!canRedo.value) return
    undoStack.value.push(cloneSnapshot())
    const snapshot = redoStack.value.pop()!
    nodes.value = snapshot.nodes
    edges.value = snapshot.edges
  }

  function setNodeExecutionState(nodeId: string, status: WfNodeStatus) {
    nodeExecutionStates.value[nodeId] = status
    const node = nodes.value.find(n => n.id === nodeId)
    if (node) {
      node.data = { ...node.data, status }
    }
  }

  function setRunStatus(status: WfRunStatus) {
    runStatus.value = status
  }

  function resetExecution() {
    const ids = Object.keys(nodeExecutionStates.value)
    for (const id of ids) {
      nodeExecutionStates.value[id] = 'idle'
      const node = nodes.value.find(n => n.id === id)
      if (node) {
        node.data = { ...node.data, status: 'idle' }
      }
    }
    runStatus.value = 'ready'
  }

  function toggleDebugMode() {
    debugMode.value = !debugMode.value
    if (!debugMode.value) {
      debugBreakpoints.value = new Set()
    }
  }

  function setBreakpoint(nodeId: string) {
    const next = new Set(debugBreakpoints.value)
    if (next.has(nodeId)) {
      next.delete(nodeId)
    } else {
      next.add(nodeId)
    }
    debugBreakpoints.value = next
  }

  function loadFromDag(dag: { nodes: any[]; edges: any[] }) {
    const loadedNodes: Node[] = dag.nodes.map((n, index) => {
      const def = getNodeDefinition(n.type)
      const data: WfNodeData = {
        type: n.type,
        category: def?.category ?? 'tool',
        config: n.config ?? { label: def?.defaultLabel ?? n.type },
        icon: def?.icon ?? '📦',
        color: def?.color ?? '#409eff',
      }
      return {
        id: n.id,
        type: def?.category ?? 'tool',
        position: {
          x: DEFAULT_NODE_POSITION.x + index * 250,
          y: DEFAULT_NODE_POSITION.y + (index % 3) * 150,
        },
        data,
      }
    })

    const loadedEdges: Edge[] = dag.edges.map((e: any) => ({
      id: generateEdgeId(e.source, e.target),
      source: e.source,
      target: e.target,
    }))

    nodes.value = loadedNodes
    edges.value = loadedEdges
    undoStack.value = []
    redoStack.value = []

    for (const n of loadedNodes) {
      nodeExecutionStates.value[n.id] = 'idle'
    }
  }

  function toDag(): { nodes: DagNode[]; edges: DagEdge[] } {
    const dagNodes: DagNode[] = nodes.value.map(n => ({
      id: n.id,
      type: (n.data as WfNodeData).type,
      config: (n.data as WfNodeData).config,
    }))

    const dagEdges: DagEdge[] = edges.value.map(e => ({
      source: e.source,
      target: e.target,
    }))

    return { nodes: dagNodes, edges: dagEdges }
  }

  function initBlank() {
    nodes.value = []
    edges.value = []
    undoStack.value = []
    redoStack.value = []
    selectedNodeId.value = null
    runStatus.value = 'ready'
    nodeExecutionStates.value = {}
    debugMode.value = false
    debugBreakpoints.value = new Set()
    isDirty.value = false
    isPublished.value = false
    publishedVersion.value = 0
    draftVersion.value = 1

    addNode('manualTrigger', { x: 250, y: 200 })
    addNode('end', { x: 750, y: 200 })

    undoStack.value = []
    redoStack.value = []
    isDirty.value = false
  }

  function saveDraft() {
    isDirty.value = false
    draftVersion.value++
  }

  function publish() {
    isPublished.value = true
    publishedVersion.value = draftVersion.value
  }

  function getEdgeLabel(sourceId: string, targetId: string): string {
    const sourceNode = nodes.value.find(n => n.id === sourceId)
    if (!sourceNode) return ''
    const data = sourceNode.data as WfNodeData
    if (data.config.branches) {
      const branch = data.config.branches.find(b => b.targetNodeId === targetId)
      if (branch) return branch.label
    }
    return ''
  }

  return {
    nodes,
    edges,
    selectedNodeId,
    workflowName,
    workflowDescription,
    runStatus,
    nodeExecutionStates,
    debugMode,
    debugBreakpoints,
    isDirty,
    isPublished,
    publishedVersion,
    draftVersion,
    undoStack,
    redoStack,
    getSelectedNode,
    canUndo,
    canRedo,
    addNode,
    removeNode,
    updateNodeConfig,
    updateNodePosition,
    selectNode,
    addEdge,
    removeEdge,
    saveHistory,
    undo,
    redo,
    setNodeExecutionState,
    setRunStatus,
    resetExecution,
    toggleDebugMode,
    setBreakpoint,
    loadFromDag,
    toDag,
    initBlank,
    saveDraft,
    publish,
    getEdgeLabel,
  }
})