<template>
  <!-- 渲染错误提示 -->
  <div v-if="renderError" class="we-error">
    <el-result icon="error" title="页面渲染错误" :sub-title="renderError">
      <template #extra>
        <el-button type="primary" @click="renderError = null">重试</el-button>
        <el-button @click="$router.push('/workflows')">返回列表</el-button>
      </template>
    </el-result>
  </div>

  <div v-else class="workflow-editor" @drop.prevent="onDrop" @dragover.prevent>
    <!-- 顶部工具栏 -->
    <WorkflowToolbar
      v-model:workflow-name="store.workflowName"
      :run-status="store.runStatus"
      :debug-mode="store.debugMode"
      :is-dirty="store.isDirty"
      :can-undo="store.canUndo"
      :can-redo="store.canRedo"
      @save="handleSave"
      @publish="handlePublish"
      @run="handleRun"
      @pause="handlePause"
      @toggle-debug="store.toggleDebugMode()"
      @undo="store.undo()"
      @redo="store.redo()"
      @auto-layout="handleAutoLayout"
      @zoom-in="zoomIn"
      @zoom-out="zoomOut"
      @fit-view="fitView"
      @ai-assistant="handleAiOpen"
    />

    <!-- 主体三栏 -->
    <div class="we-body">
      <!-- 左侧：节点库 -->
      <NodeLibrary
        :collapsed="leftCollapsed"
        :width="240"
        @toggle-collapse="leftCollapsed = !leftCollapsed"
        @add-node="handleAddNode"
      />

      <!-- 中间：画布 -->
      <div class="we-canvas-wrapper">
        <VueFlow
          ref="vueFlowRef"
          :nodes="store.nodes"
          :edges="store.edges"
          :node-types="nodeTypes"
          :default-edge-options="defaultEdgeOptions"
          :connection-line-style="connectionLineStyle"
          :snap-to-grid="true"
          :snap-grid="[20, 20]"
          fit-view-on-init
          @update:nodes="(nodes: Node[]) => store.nodes = nodes"
          @update:edges="(edges: Edge[]) => store.edges = edges"
          @connect="onConnect"
          @node-click="onNodeClick"
          @node-context-menu="onNodeContextMenu"
          @pane-click="onPaneClick"
          @node-drag-stop="onNodeDragStop"
          @edge-click="onEdgeClick"
        >
          <Background :gap="20" :size="1" :bg-color="'#efe8dc'" />
          <Controls position="bottom-right" />
          <MiniMap position="bottom-left" class="we-minimap" />

          <!-- 空白画布提示 -->
          <div v-if="store.nodes.length === 0" class="we-empty-hint">
            <span>从左侧拖拽节点到画布，或</span>
            <el-button type="primary" size="small" text @click="store.initBlank()">
              使用空白模板
            </el-button>
          </div>
        </VueFlow>
      </div>

      <!-- 右侧：属性面板 -->
      <PropertyPanel
        :collapsed="rightCollapsed"
        :width="280"
        :selected-node="store.getSelectedNode"
        @toggle-collapse="rightCollapsed = !rightCollapsed"
        @update-config="store.updateNodeConfig"
        @delete-node="handleDeleteNode"
      />
    </div>

    <!-- 底部状态栏 -->
    <div class="we-statusbar">
      <span class="wsb-item">节点: <strong>{{ store.nodes.length }}</strong></span>
      <span class="wsb-item">连线: <strong>{{ store.edges.length }}</strong></span>
      <span v-if="store.selectedNodeId" class="wsb-item">
        已选中: <strong>{{ store.getSelectedNode?.data?.config?.label || store.selectedNodeId }}</strong>
      </span>
      <span class="wsb-item wsb-right">
        按 <el-tag size="small" effect="plain">?</el-tag> 查看快捷键
      </span>
    </div>

    <!-- 运行历史面板（弹出） -->
    <el-drawer
      v-model="showRunHistory"
      title="运行历史"
      direction="rtl"
      size="420px"
    >
      <RunHistoryPanel
        :workflow-id="workflowId"
        @replay="handleReplay"
      />
    </el-drawer>

    <!-- 模板市场弹窗 -->
    <el-dialog
      v-model="showTemplateMarket"
      title="工作流模板市场"
      width="800px"
      :close-on-click-modal="false"
    >
      <TemplateMarket @import="handleImportTemplate" />
    </el-dialog>

    <!-- 调试状态提示 -->
    <div v-if="store.debugMode" class="debug-indicator">
      <el-icon><VideoCamera /></el-icon> 调试模式 · 断点: {{ store.debugBreakpoints.size }}
    </div>

    <!-- 右键菜单 -->
    <NodeContextMenu
      :visible="contextMenu.visible"
      :position="contextMenu.position"
      :node-id="contextMenu.nodeId"
      :node-data="contextMenu.nodeData"
      :has-breakpoint="contextMenu.nodeId ? store.debugBreakpoints.has(contextMenu.nodeId) : false"
      @close="contextMenu.visible = false"
      @duplicate="handleDuplicateNode"
      @disable="handleToggleDisable"
      @breakpoint="handleToggleBreakpoint"
      @copy-config="handleCopyConfig"
      @delete="handleDeleteNode"
    />

    <!-- 快捷键面板 -->
    <el-dialog v-model="showShortcuts" title="键盘快捷键" width="480px">
      <div class="shortcuts-grid">
        <div v-for="s in shortcuts" :key="s.key" class="shortcut-row">
          <span class="shortcut-label">{{ s.label }}</span>
          <el-tag size="small" effect="plain">{{ s.key }}</el-tag>
        </div>
      </div>
    </el-dialog>

    <!-- AI 智能生成工作流 -->
    <el-dialog
      v-model="showAiDialog"
      title="AI 智能生成工作流"
      width="600px"
      :close-on-click-modal="false"
      @closed="handleAiDialogClosed"
    >
      <div class="ai-dialog-body">
        <div class="ai-examples">
          <span class="ai-examples-label">试试这些：</span>
          <el-tag
            v-for="example in examplePrompts"
            :key="example"
            class="ai-example-tag"
            :type="aiPrompt === example ? 'primary' : 'info'"
            effect="plain"
            @click="aiPrompt = example"
          >
            {{ example }}
          </el-tag>
        </div>

        <el-input
          v-model="aiPrompt"
          type="textarea"
          :rows="4"
          placeholder="用自然语言描述你想要的工作流，例如：先搜索新闻，然后用 AI 分析情感，最后保存到数据库"
          class="ai-prompt-input"
        />

        <div class="ai-model-select">
          <span class="ai-model-label">模型：</span>
          <el-select
            v-model="selectedModelServiceId"
            placeholder="默认模型"
            clearable
            size="default"
            style="flex: 1"
          >
            <el-option
              v-for="svc in modelServices"
              :key="svc.id"
              :label="svc.display_name + ' (' + svc.default_model + ')'"
              :value="svc.id"
            />
          </el-select>
        </div>

        <div v-if="aiPreview" class="ai-preview">
          <el-alert
            :title="`预览：${aiPreview.nodes.length} 个节点，${aiPreview.edges.length} 条连线`"
            type="success"
            :closable="false"
            show-icon
          />
          <div class="ai-preview-list">
            <div class="ai-preview-section">
              <h4>节点列表</h4>
              <div v-for="node in aiPreview.nodes" :key="node.id" class="ai-preview-item">
                <el-tag size="small" type="primary">{{ node.type }}</el-tag>
                <span>{{ node.label }}</span>
              </div>
            </div>
            <div class="ai-preview-section">
              <h4>连线关系</h4>
              <div v-for="edge in aiPreview.edges" :key="`${edge.source}-${edge.target}`" class="ai-preview-item">
                <span class="ai-edge-source">{{ edge.source }}</span>
                <el-icon><Right /></el-icon>
                <span class="ai-edge-target">{{ edge.target }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-if="aiGenerating" class="ai-loading">
          <el-skeleton :rows="4" animated />
        </div>
      </div>

      <template #footer>
        <el-button @click="showAiDialog = false">取消</el-button>
        <el-button
          type="primary"
          :loading="aiGenerating"
          :disabled="!aiPrompt.trim()"
          @click="handleAiGenerate"
        >
          <el-icon><MagicStick /></el-icon>
          生成
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, markRaw, watch, onErrorCaptured } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { VideoCamera, MagicStick, Right } from '@element-plus/icons-vue'
import { VueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import type { Node, Edge, Connection } from '@vue-flow/core'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import '@vue-flow/minimap/dist/style.css'

import { useWorkflowEditorStore } from '@/stores/workflowEditor'
import { useWorkflowStore } from '@/stores/workflow'
import { getNodeDefinition, DEFAULT_NODE_POSITION } from '@/constants/workflowNodes'
import { generateWorkflow, fetchModelServices } from '@/api'
import type { ModelService } from '@/types'

import WorkflowToolbar from '@/components/workflow/WorkflowToolbar.vue'
import NodeLibrary from '@/components/workflow/NodeLibrary.vue'
import PropertyPanel from '@/components/workflow/PropertyPanel.vue'
import TemplateMarket from '@/components/workflow/TemplateMarket.vue'
import RunHistoryPanel from '@/components/workflow/RunHistoryPanel.vue'
import NodeContextMenu from '@/components/workflow/NodeContextMenu.vue'

import TriggerNode from '@/components/workflow/nodes/TriggerNode.vue'
import AgentNode from '@/components/workflow/nodes/AgentNode.vue'
import ToolNode from '@/components/workflow/nodes/ToolNode.vue'
import LogicNode from '@/components/workflow/nodes/LogicNode.vue'
import EndNode from '@/components/workflow/nodes/EndNode.vue'

const nodeTypes = {
  trigger: markRaw(TriggerNode),
  agent: markRaw(AgentNode),
  tool: markRaw(ToolNode),
  logic: markRaw(LogicNode),
  end: markRaw(EndNode),
}

const defaultEdgeOptions = {
  type: 'smoothstep',
  animated: false,
  style: { stroke: '#b1b1b7', strokeWidth: 2 },
}

const connectionLineStyle = { stroke: '#c23a2b', strokeWidth: 2, strokeDasharray: '5,5' }

const route = useRoute()
const router = useRouter()
const store = useWorkflowEditorStore()
const workflowStore = useWorkflowStore()

const vueFlowRef = ref<InstanceType<typeof VueFlow> | null>(null)

function zoomIn() {
  vueFlowRef.value?.zoomIn()
}
function zoomOut() {
  vueFlowRef.value?.zoomOut()
}
function fitView() {
  vueFlowRef.value?.fitView()
}

const workflowId = ref<string | null>(null)
const leftCollapsed = ref(false)
const rightCollapsed = ref(false)
const showRunHistory = ref(false)
const showTemplateMarket = ref(false)
const renderError = ref<string | null>(null)

const contextMenu = ref({
  visible: false,
  position: { x: 0, y: 0 },
  nodeId: null as string | null,
  nodeData: null as Record<string, any> | null,
})

const showShortcuts = ref(false)

const showAiDialog = ref(false)
const aiPrompt = ref('')
const aiGenerating = ref(false)
const aiPreview = ref<{ nodes: any[]; edges: any[] } | null>(null)
const modelServices = ref<ModelService[]>([])
const selectedModelServiceId = ref('')

const examplePrompts = [
  '搜索新闻并分析保存',
  '翻译文档并摘要',
  '代码审查并部署',
  '抓取网页数据并生成报告',
  '监控服务器状态并告警',
]

const shortcuts = [
  { label: '保存草稿', key: 'Ctrl+S' },
  { label: '撤销', key: 'Ctrl+Z' },
  { label: '重做', key: 'Ctrl+Y / Ctrl+Shift+Z' },
  { label: '删除选中节点', key: 'Delete / Backspace' },
  { label: '全选画布节点', key: 'Ctrl+A' },
  { label: '复制节点', key: 'Ctrl+D' },
  { label: '平移画布', key: 'Space + 拖拽' },
  { label: '缩放画布', key: '鼠标滚轮' },
  { label: '打开快捷键面板', key: '?' },
]

onErrorCaptured((err: Error) => {
  console.error('WorkflowEditor render error:', err)
  renderError.value = err.message
  return false
})

function mapNodeType(nodeType: string): string {
  const def = getNodeDefinition(nodeType)
  if (!def) return 'agent'
  if (def.category === 'trigger') return 'trigger'
  if (def.category === 'agent') return 'agent'
  if (def.category === 'tool') return 'tool'
  if (def.category === 'logic') return 'logic'
  if (def.category === 'end') return 'end'
  return 'agent'
}

function handleAddNode(type: string) {
  const def = getNodeDefinition(type)
  if (!def) return
  const id = `node_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  const position = { x: DEFAULT_NODE_POSITION.x + Math.random() * 200, y: DEFAULT_NODE_POSITION.y + Math.random() * 200 }
  store.addNode(type, position)
}

function onDrop(event: DragEvent) {
  const type = event.dataTransfer?.getData('wf-node-type')
  if (type) {
    const bounds = (event.currentTarget as HTMLElement).getBoundingClientRect()
    const position = {
      x: event.clientX - bounds.left - 80,
      y: event.clientY - bounds.top - 30,
    }
    store.addNode(type, position)
  }
}

function onConnect(connection: Connection) {
  if (!connection.source || !connection.target) return
  if (connection.source === connection.target) {
    ElMessage.warning('不能连接自身')
    return
  }
  const existing = store.edges.find(
    e => e.source === connection.source && e.target === connection.target
  )
  if (existing) {
    ElMessage.warning('连线已存在')
    return
  }
  const sourceNode = store.nodes.find(n => n.id === connection.source)
  const targetNode = store.nodes.find(n => n.id === connection.target)
  if (sourceNode && targetNode) {
    const sourceDef = getNodeDefinition(sourceNode.data?.type)
    const targetDef = getNodeDefinition(targetNode.data?.type)
    if (targetDef?.category === 'trigger') {
      ElMessage.warning('触发器节点不能作为目标节点')
      return
    }
    if (sourceDef?.category === 'end') {
      ElMessage.warning('结束节点不能作为源节点')
      return
    }
  }
  const edgeLabel = store.getEdgeLabel(connection.source, connection.target)
  const newEdge: Edge = {
    id: `edge_${connection.source}_${connection.target}_${Date.now()}`,
    source: connection.source,
    target: connection.target,
    type: 'smoothstep',
    label: edgeLabel || undefined,
    style: { stroke: '#b1b1b7', strokeWidth: 2 },
    labelStyle: { fill: '#606266', fontWeight: 500, fontSize: 12 },
    labelBgStyle: { fill: '#fff', fillOpacity: 0.9 },
    labelBgPadding: [4, 3] as [number, number],
    labelBgBorderRadius: 4,
  }
  store.edges.push(newEdge)
  store.saveHistory()
}

function onNodeClick({ node }: { node: Node }) {
  store.selectNode(node.id)
}

function onPaneClick() {
  store.selectNode(null)
  closeContextMenu()
}

function onEdgeClick({ edge }: { edge: Edge }) {
  store.selectNode(null)
}

function onNodeDragStop({ node }: { node: Node }) {
  store.updateNodePosition(node.id, node.position)
}

function handleDeleteNode(nodeId: string) {
  ElMessageBox.confirm('确定要删除此节点吗？关联的连线也将被移除。', '删除节点', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  }).then(() => {
    store.removeNode(nodeId)
  }).catch(() => {})
}

async function handleSave() {
  try {
    const dag = store.toDag()
    if (workflowId.value) {
      await workflowStore.updateWorkflow(workflowId.value, {
        name: store.workflowName || '未命名工作流',
        description: store.workflowDescription,
        dag,
      })
    } else {
      const wf = await workflowStore.createWorkflow(
        store.workflowName || '未命名工作流',
        store.workflowDescription,
        dag,
      )
      workflowId.value = wf.id
      router.replace(`/workflows/${wf.id}/edit`)
    }
    store.saveDraft()
    ElMessage.success('草稿已保存')
  } catch (error) {
    ElMessage.error('保存失败')
  }
}

function handlePublish() {
  ElMessageBox.confirm('发布后当前版本将推送到生产环境，确定发布？', '发布工作流', {
    confirmButtonText: '发布',
    cancelButtonText: '取消',
    type: 'info',
  }).then(async () => {
    await handleSave()
    store.publish()
    ElMessage.success('工作流已发布')
  }).catch(() => {})
}

async function handleRun() {
  if (!workflowId.value) {
    await handleSave()
    if (!workflowId.value) {
      ElMessage.warning('请先保存工作流')
      return
    }
  }

  if (store.debugMode) {
    ElMessage.info('调试模式已启用，请使用单步执行')
    return
  }

  store.resetExecution()
  store.setRunStatus('running')
  isExecuting.value = true

  try {
    const result = await workflowStore.executeWorkflow(workflowId.value)

    const nodeIds = Object.keys(result.result || {})
    const executionOrder = computeExecutionOrder(nodeIds)

    for (let i = 0; i < executionOrder.length; i++) {
      const nodeId = executionOrder[i]

      store.setNodeExecutionState(nodeId, 'running')
      activateEdgesToNode(nodeId)

      await delay(600 + Math.random() * 400)

      store.setNodeExecutionState(nodeId, 'completed')

      if (i < executionOrder.length - 1) {
        await delay(200)
      }
    }

    store.setRunStatus('completed')
    ElMessage.success('工作流执行完成')
  } catch (error) {
    for (const node of store.nodes) {
      if (store.nodeExecutionStates[node.id] === 'running') {
        store.setNodeExecutionState(node.id, 'failed')
      }
    }
    store.setRunStatus('failed')
    ElMessage.error('工作流执行失败')
  } finally {
    setTimeout(() => {
      isExecuting.value = false
    }, 1500)
  }
}

function handlePause() {
  store.setRunStatus('paused')
  ElMessage.info('工作流已暂停')
}

const isExecuting = ref(false)

function computeExecutionOrder(resultNodeIds: string[]): string[] {
  const ordered: string[] = []
  const visited = new Set<string>()
  const nodeSet = new Set(resultNodeIds)

  function visit(nodeId: string) {
    if (visited.has(nodeId) || !nodeSet.has(nodeId)) return
    visited.add(nodeId)
    const incomingEdges = store.edges.filter(e => e.target === nodeId)
    for (const edge of incomingEdges) {
      visit(edge.source)
    }
    ordered.push(nodeId)
  }

  for (const id of resultNodeIds) {
    visit(id)
  }
  return ordered
}

function activateEdgesToNode(nodeId: string) {
  for (const edge of store.edges) {
    if (edge.target === nodeId) {
      const edgeIndex = store.edges.indexOf(edge)
      if (edgeIndex >= 0) {
        store.edges[edgeIndex] = {
          ...edge,
          animated: true,
          style: {
            ...edge.style,
            stroke: '#c23a2b',
            strokeWidth: 2.5,
          },
          class: 'edge-active',
        }
      }
    }
  }
}

function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms))
}

function handleAutoLayout() {
  const nodes = store.nodes
  if (nodes.length === 0) return

  const startNodes = nodes.filter(n => {
    const def = getNodeDefinition(n.data?.type)
    return def?.category === 'trigger'
  })

  let currentY = 0
  const visited = new Set<string>()
  const positioned = new Set<string>()

  function layoutNode(nodeId: string, x: number): number {
    if (visited.has(nodeId)) return currentY
    visited.add(nodeId)
    positioned.add(nodeId)

    const node = nodes.find(n => n.id === nodeId)
    if (!node) return currentY

    const outgoingEdges = store.edges.filter(e => e.source === nodeId)
    const children = outgoingEdges.map(e => e.target)

    if (children.length === 0) {
      node.position = { x, y: currentY }
      currentY += 120
      return currentY
    }

    const startY = currentY
    for (const childId of children) {
      currentY = layoutNode(childId, x + 240)
    }
    const endY = currentY

    node.position = { x, y: startY + (endY - startY) / 2 - 60 }
    return endY
  }

  for (const startNode of startNodes) {
    currentY = layoutNode(startNode.id, 100)
  }

  nodes.forEach(n => {
    if (!positioned.has(n.id)) {
      n.position = { x: 800, y: currentY }
      currentY += 120
    }
  })

  fitView()
}

function handleReplay(runId: string) {
  showRunHistory.value = false
  router.push(`/runs/${runId}`)
}

function handleImportTemplate(template: any) {
  if (template.dag) {
    store.loadFromDag(template.dag)
    store.workflowName = template.name || '导入的工作流'
  }
  showTemplateMarket.value = false
  ElMessage.success('模板已导入')
}

async function handleAiOpen() {
  showAiDialog.value = true
  if (modelServices.value.length === 0) {
    try {
      modelServices.value = await fetchModelServices()
    } catch {
      // ignore, will use default
    }
  }
}

function handleAiDialogClosed() {
  aiPrompt.value = ''
  aiPreview.value = null
  aiGenerating.value = false
  selectedModelServiceId.value = ''
}

async function handleAiGenerate() {
  const prompt = aiPrompt.value.trim()
  if (!prompt) return

  aiGenerating.value = true
  aiPreview.value = null

  try {
    const result = await generateWorkflow(prompt, undefined, selectedModelServiceId.value || undefined)
    aiPreview.value = result.dag

    store.loadFromDag(result.dag)
    store.workflowName = result.name || 'AI 生成的工作流'
    store.workflowDescription = result.description || ''

    showAiDialog.value = false
    ElMessage.success(`已生成 ${result.dag.nodes.length} 个节点和 ${result.dag.edges.length} 条连线`)
    fitView()
  } catch (error: any) {
    const msg = error?.response?.data?.detail || error?.message || 'AI 生成失败，请重试'
    ElMessage.error(msg)
  } finally {
    aiGenerating.value = false
  }
}

function handleDuplicateNode(nodeId: string) {
  contextMenu.visible = false
  const node = store.nodes.find(n => n.id === nodeId)
  if (!node) return
  const newId = `node_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  const newNode = {
    ...JSON.parse(JSON.stringify(node)),
    id: newId,
    position: { x: node.position.x + 50, y: node.position.y + 50 },
  }
  newNode.data.config.label = (newNode.data.config.label || '') + ' (副本)'
  store.nodes.push(newNode)
  store.saveHistory()
  ElMessage.success('节点已复制')
}

function handleToggleDisable(nodeId: string) {
  contextMenu.visible = false
  const node = store.nodes.find(n => n.id === nodeId)
  if (node && node.data) {
    node.data.config = { ...node.data.config, disabled: !node.data.config.disabled }
    store.saveHistory()
  }
}

function handleToggleBreakpoint(nodeId: string) {
  contextMenu.visible = false
  store.setBreakpoint(nodeId)
}

function handleCopyConfig(nodeId: string) {
  contextMenu.visible = false
  const node = store.nodes.find(n => n.id === nodeId)
  if (node?.data?.config) {
    navigator.clipboard.writeText(JSON.stringify(node.data.config, null, 2))
    ElMessage.success('节点配置已复制到剪贴板')
  }
}

function onNodeContextMenu({ event, node }: { event: MouseEvent; node: Node }) {
  event.preventDefault()
  contextMenu.value = {
    visible: true,
    position: { x: event.clientX, y: event.clientY },
    nodeId: node.id,
    nodeData: node.data as Record<string, any>,
  }
}

function closeContextMenu() {
  contextMenu.value.visible = false
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === '?' && !isInputFocused()) {
    e.preventDefault()
    showShortcuts.value = !showShortcuts.value
    return
  }
  if (e.key === 'Escape') {
    closeContextMenu()
    return
  }
  if ((e.ctrlKey || e.metaKey) && e.key === 'd' && !isInputFocused()) {
    e.preventDefault()
    if (store.selectedNodeId) {
      handleDuplicateNode(store.selectedNodeId)
    }
    return
  }
  if (e.key === 'Delete' || e.key === 'Backspace') {
    if (store.selectedNodeId && !isInputFocused()) {
      handleDeleteNode(store.selectedNodeId)
    }
  }
  if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !e.shiftKey) {
    e.preventDefault()
    store.undo()
  }
  if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.key === 'z' && e.shiftKey))) {
    e.preventDefault()
    store.redo()
  }
  if ((e.ctrlKey || e.metaKey) && e.key === 's') {
    e.preventDefault()
    handleSave()
  }
}

function isInputFocused(): boolean {
  const active = document.activeElement
  return active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement || (active as HTMLElement)?.isContentEditable === true
}

watch(() => route.params.id, async (id) => {
  if (id && typeof id === 'string') {
    workflowId.value = id
    try {
      await workflowStore.loadWorkflow(id)
      if (workflowStore.currentWorkflow) {
        store.loadFromDag(workflowStore.currentWorkflow.dag)
        store.workflowName = workflowStore.currentWorkflow.name
        store.workflowDescription = workflowStore.currentWorkflow.description || ''
        store.saveDraft()
      }
    } catch {
      ElMessage.error('加载工作流失败')
    }
  }
}, { immediate: true })

onMounted(async () => {
  try {
    await workflowStore.loadAgents()
  } catch {
    console.warn('Failed to load agents, continuing without backend')
  }
  document.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
})
</script>

<style>
.we-error {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 40px;
}

.workflow-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  background: linear-gradient(160deg, #f7f3ed 0%, #efe8dc 100%);
}

.we-body {
  display: flex;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.we-canvas-wrapper {
  flex: 1;
  position: relative;
  min-width: 0;
}

.we-canvas-wrapper .vue-flow {
  width: 100%;
  height: 100%;
}

.we-minimap {
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.we-empty-hint {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  font-size: 14px;
  pointer-events: all;
  z-index: 5;
}

.debug-indicator {
  position: fixed;
  bottom: 16px;
  left: 300px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  background: rgba(194, 58, 43, 0.06);
  border: 1px solid #b3d8ff;
  border-radius: 20px;
  color: #409eff;
  font-size: 13px;
  z-index: 1000;
  box-shadow: 0 2px 8px rgba(64,158,255,0.15);
}

.vue-flow__node {
  cursor: pointer;
}

.vue-flow__edge-path {
  stroke-width: 2;
}

.vue-flow__edge.selected .vue-flow__edge-path {
  stroke: #409eff;
  stroke-width: 3;
}

.vue-flow__edge.edge-active .vue-flow__edge-path {
  stroke: var(--cn-vermilion, #c23a2b);
  stroke-width: 2.5;
  filter: drop-shadow(0 0 4px rgba(194, 58, 43, 0.4));
}

.vue-flow__edge.animated .vue-flow__edge-path {
  stroke-dasharray: 6 4;
  animation: edge-flow 0.8s linear infinite;
}

@keyframes edge-flow {
  from { stroke-dashoffset: 0; }
  to { stroke-dashoffset: -10; }
}

.shortcuts-grid {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.shortcut-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  border-radius: 6px;
  transition: background 0.15s;
}

.shortcut-row:hover {
  background: #f5f7fa;
}

.shortcut-label {
  font-size: 14px;
  color: #303133;
}

.we-statusbar {
  display: flex;
  align-items: center;
  gap: 16px;
  height: 28px;
  padding: 0 12px;
  background: #fff;
  border-top: 1px solid #e4e7ed;
  font-size: 12px;
  color: #909399;
  flex-shrink: 0;
}

.we-statusbar strong {
  color: var(--cn-ink, #2c2c2c);
}

.wsb-right {
  margin-left: auto;
}

.ai-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ai-examples {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-examples-label {
  font-size: 13px;
  color: #909399;
}

.ai-example-tag {
  cursor: pointer;
  transition: transform 0.15s;
}

.ai-example-tag:hover {
  transform: translateY(-1px);
}

.ai-prompt-input {
  width: 100%;
}

.ai-preview {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ai-preview-list {
  display: flex;
  gap: 24px;
}

.ai-preview-section {
  flex: 1;
  min-width: 0;
}

.ai-preview-section h4 {
  margin: 0 0 8px;
  font-size: 13px;
  color: #606266;
}

.ai-preview-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 0;
  font-size: 13px;
  color: #303133;
}

.ai-edge-source,
.ai-edge-target {
  font-family: monospace;
  font-size: 12px;
  color: #606266;
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-loading {
  padding: 12px 0;
}

.ai-model-select {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ai-model-label {
  font-size: 13px;
  color: #606266;
  white-space: nowrap;
}

/* 深色模式 */
.app-dark .ai-edge-source,
.app-dark .ai-edge-target {
  color: var(--cn-ink-light);
}

.app-dark .ai-model-label {
  color: var(--cn-ink-light);
}
</style>