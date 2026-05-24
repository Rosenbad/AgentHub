<template>
  <div class="workflow-visualizer" ref="containerRef">
    <div class="visualizer-toolbar">
      <div class="toolbar-left">
        <span class="toolbar-title">工作流执行状态</span>
        <span class="toolbar-info">节点: {{ nodes.length }} | 执行: {{ executedCount }}/{{ nodes.length }}</span>
      </div>
      <div class="toolbar-right">
        <el-button-group size="small">
          <el-button @click="zoomIn" title="放大">
            <el-icon><ZoomIn /></el-icon>
          </el-button>
          <el-button @click="zoomOut" title="缩小">
            <el-icon><ZoomOut /></el-icon>
          </el-button>
          <el-button @click="resetZoom" title="重置">
            <el-icon><Refresh /></el-icon>
          </el-button>
        </el-button-group>
        <el-button size="small" @click="toggleFullscreen" :icon="isFullscreen ? 'Close' : 'FullScreen'">
          {{ isFullscreen ? '退出全屏' : '全屏' }}
        </el-button>
      </div>
    </div>

    <div
      class="visualizer-canvas"
      ref="canvasRef"
      @wheel.prevent="handleWheel"
      @mousedown="handleMouseDown"
      @mousemove="handleMouseMove"
      @mouseup="handleMouseUp"
      @mouseleave="handleMouseUp"
    >
      <svg
        class="dag-svg"
        :viewBox="`0 0 ${svgWidth} ${svgHeight}`"
        :style="{ transform: `scale(${zoom}) translate(${panX}px, ${panY}px)` }"
      >
        <defs>
          <marker
            id="arrowhead"
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon points="0 0, 10 3.5, 0 7" fill="#909399" />
          </marker>
          <marker
            id="arrowhead-success"
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon points="0 0, 10 3.5, 0 7" fill="#67c23a" />
          </marker>
          <marker
            id="arrowhead-failed"
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon points="0 0, 10 3.5, 0 7" fill="#f56c6c" />
          </marker>
          <marker
            id="arrowhead-running"
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon points="0 0, 10 3.5, 0 7" fill="#409eff" />
          </marker>
        </defs>

        <g v-for="edge in renderedEdges" :key="edge.id">
          <path
            :d="edge.path"
            :stroke="edge.color"
            stroke-width="2"
            fill="none"
            :stroke-dasharray="edge.dashed ? '5,5' : 'none'"
            :marker-end="`url(#arrowhead${edge.markerSuffix})`"
            class="dag-edge"
            :class="{ 'edge-animated': edge.animated }"
          />
          <path
            v-if="edge.animated"
            :d="edge.path"
            stroke="#409eff"
            stroke-width="2"
            fill="none"
            class="edge-flow"
          />
        </g>

        <foreignObject
          v-for="node in positionedNodes"
          :key="node.id"
          :x="node.x - nodeWidth / 2"
          :y="node.y - nodeHeight / 2"
          :width="nodeWidth"
          :height="nodeHeight"
          class="dag-node-wrapper"
        >
          <div
            class="dag-node"
            :class="[
              `node-${node.status}`,
              { 'node-selected': selectedNodeId === node.id },
              { 'node-clickable': true }
            ]"
            @click.stop="selectNode(node)"
            @dblclick.stop="showNodeDetail(node)"
          >
            <div class="node-header" :style="{ background: getNodeColor(node.type) }">
              <el-icon class="node-type-icon">
                <component :is="getNodeIcon(node.type)" />
              </el-icon>
              <span class="node-type-label">{{ node.type }}</span>
            </div>
            <div class="node-body">
              <div class="node-name">{{ node.name || node.id }}</div>
              <div class="node-status-badge">
                <el-tag
                  v-if="node.status !== 'idle'"
                  :type="getStatusTagType(node.status)"
                  size="small"
                  effect="dark"
                >
                  {{ getStatusLabel(node.status) }}
                </el-tag>
              </div>
            </div>
            <div v-if="node.duration" class="node-duration">
              {{ formatDuration(node.duration) }}
            </div>
          </div>
        </foreignObject>
      </svg>

      <div v-if="!nodes.length" class="canvas-empty">
        <el-empty description="暂无工作流数据" :image-size="80" />
      </div>
    </div>

    <el-dialog
      v-model="detailDialogVisible"
      :title="`节点详情: ${selectedNode?.name || selectedNode?.id || ''}`"
      width="600px"
    >
      <div v-if="selectedNode" class="node-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="节点ID">{{ selectedNode.id }}</el-descriptions-item>
          <el-descriptions-item label="节点类型">
            <el-tag size="small">{{ selectedNode.type }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="执行状态">
            <el-tag :type="getStatusTagType(selectedNode.status)" size="small">
              {{ getStatusLabel(selectedNode.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="执行耗时">
            {{ selectedNode.duration ? formatDuration(selectedNode.duration) : '-' }}
          </el-descriptions-item>
        </el-descriptions>

        <div v-if="selectedNode.input" class="detail-section">
          <h4>输入参数</h4>
          <pre class="detail-code">{{ formatJson(selectedNode.input) }}</pre>
        </div>

        <div v-if="selectedNode.output" class="detail-section">
          <h4>输出结果</h4>
          <pre class="detail-code">{{ formatJson(selectedNode.output) }}</pre>
        </div>

        <div v-if="selectedNode.logs?.length" class="detail-section">
          <div class="detail-section-header">
            <h4>执行日志</h4>
            <span class="log-count">{{ selectedNode.logs.length }} 条</span>
          </div>
          <div class="detail-logs">
            <div v-for="(log, i) in selectedNode.logs.slice(0, 20)" :key="i" class="detail-log-line">
              <span class="log-time">{{ log.time }}</span>
              <span class="log-level" :class="`log-${log.level}`">{{ log.level }}</span>
              <span class="log-message">{{ log.message }}</span>
            </div>
            <div v-if="selectedNode.logs.length > 20" class="detail-log-more">
              还有 {{ selectedNode.logs.length - 20 }} 条日志...
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="detailDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="viewFullLogs" v-if="selectedNode?.logs?.length">
          查看完整日志
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import {
  ZoomIn, ZoomOut, Refresh, FullScreen, Close,
  Document, Connection, Search, Setting, Timer, Check, Close as CloseIcon, VideoPlay, MoreFilled
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

export interface WorkflowNode {
  id: string
  name?: string
  type: string
  status: 'idle' | 'running' | 'success' | 'failed' | 'skipped'
  input?: any
  output?: any
  duration?: number
  logs?: Array<{ time: string; level: string; message: string }>
  x?: number
  y?: number
}

export interface WorkflowEdge {
  id: string
  source: string
  target: string
}

export interface RenderedEdge {
  id: string
  path: string
  color: string
  dashed: boolean
  animated: boolean
  markerSuffix: string
}

export interface PositionedNode extends WorkflowNode {
  x: number
  y: number
}

const props = withDefaults(defineProps<{
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
}>(), {
  nodes: () => [],
  edges: () => [],
})

const emit = defineEmits<{
  'node-click': [node: WorkflowNode]
  'view-logs': [node: WorkflowNode]
}>()

const containerRef = ref<HTMLElement | null>(null)
const canvasRef = ref<HTMLElement | null>(null)

const svgWidth = 800
const svgHeight = 600
const nodeWidth = 140
const nodeHeight = 70

const zoom = ref(1)
const panX = ref(0)
const panY = ref(0)

const isDragging = ref(false)
const lastMousePos = ref({ x: 0, y: 0 })

const isFullscreen = ref(false)

const selectedNodeId = ref<string | null>(null)
const detailDialogVisible = ref(false)
const selectedNode = ref<WorkflowNode | null>(null)

const executedCount = computed(() =>
  props.nodes.filter(n => n.status !== 'idle' && n.status !== 'skipped').length
)

const positionedNodes = computed<PositionedNode[]>(() => {
  if (!props.nodes.length) return []

  const nodeMap = new Map<string, PositionedNode>()
  const nodeIds = props.nodes.map(n => n.id)
  const levels = new Map<string, number>()
  const inDegree = new Map<string, number>()

  props.nodes.forEach(n => inDegree.set(n.id, 0))
  props.edges.forEach(e => {
    inDegree.set(e.target, (inDegree.get(e.target) || 0) + 1)
  })

  const queue: string[] = []
  inDegree.forEach((deg, id) => {
    if (deg === 0) queue.push(id)
  })

  while (queue.length > 0) {
    const id = queue.shift()!
    const node = props.nodes.find(n => n.id === id)
    if (!node) continue

    const preds = props.edges.filter(e => e.target === id)
    let maxPredLevel = -1
    preds.forEach(p => {
      const predLevel = levels.get(p.source) || 0
      maxPredLevel = Math.max(maxPredLevel, predLevel)
    })
    const level = maxPredLevel + 1
    levels.set(id, level)
    queue.push(...props.nodes.filter(n =>
      props.edges.some(e => e.source === id && e.target === n.id) &&
      props.edges.filter(e => e.target === n.id).every(e => levels.has(e.source))
    ).map(n => n.id))
  }

  props.nodes.forEach(n => {
    if (!levels.has(n.id)) levels.set(n.id, 0)
  })

  const levelGroups = new Map<number, string[]>()
  levels.forEach((level, id) => {
    if (!levelGroups.has(level)) levelGroups.set(level, [])
    levelGroups.get(level)!.push(id)
  })

  const startX = 100
  const startY = 80
  const levelGap = 200
  const nodeGap = 100

  props.nodes.forEach((node, i) => {
    const level = levels.get(node.id) || 0
    const nodesInLevel = levelGroups.get(level) || []
    const indexInLevel = nodesInLevel.indexOf(node.id)
    const levelNodeCount = nodesInLevel.length

    const totalLevelWidth = levelNodeCount * nodeWidth + (levelNodeCount - 1) * nodeGap
    const levelStartX = startX + (svgWidth - totalLevelWidth) / 2

    nodeMap.set(node.id, {
      ...node,
      x: levelStartX + indexInLevel * (nodeWidth + nodeGap) + nodeWidth / 2,
      y: startY + level * (nodeHeight + levelGap),
    })
  })

  return Array.from(nodeMap.values())
})

const renderedEdges = computed<RenderedEdge[]>(() => {
  return props.edges.map(edge => {
    const sourceNode = positionedNodes.value.find(n => n.id === edge.source)
    const targetNode = positionedNodes.value.find(n => n.id === edge.target)

    if (!sourceNode || !targetNode) {
      return { id: edge.id, path: '', color: '#909399', dashed: true, animated: false, markerSuffix: '' }
    }

    const sourceX = sourceNode.x + nodeWidth / 2
    const sourceY = sourceNode.y + nodeHeight / 2
    const targetX = targetNode.x - nodeWidth / 2
    const targetY = targetNode.y + nodeHeight / 2

    const midX = (sourceX + targetX) / 2
    const path = `M ${sourceX} ${sourceY} C ${midX} ${sourceY}, ${midX} ${targetY}, ${targetX} ${targetY}`

    const sourceStatus = sourceNode.status
    const targetStatus = targetNode.status

    let color = '#909399'
    let dashed = true
    let animated = false
    let markerSuffix = ''

    if (sourceStatus !== 'idle' && sourceStatus !== 'skipped') {
      dashed = false
      if (sourceStatus === 'running') {
        color = '#409eff'
        animated = true
        markerSuffix = '-running'
      } else if (sourceStatus === 'success' && (targetStatus === 'success' || targetStatus === 'running')) {
        color = '#67c23a'
        markerSuffix = '-success'
      } else if (sourceStatus === 'failed' || targetStatus === 'failed') {
        color = '#f56c6c'
        markerSuffix = '-failed'
      } else {
        markerSuffix = '-success'
      }
    }

    return { id: edge.id, path, color, dashed, animated, markerSuffix }
  })
})

function getNodeColor(type: string): string {
  const colors: Record<string, string> = {
    llm: '#e6a23c',
    search: '#409eff',
    print: '#67c23a',
    code: '#f56c6c',
    save: '#909399',
    fetch: '#9c27b0',
    default: '#409eff',
  }
  return colors[type] || colors.default
}

function getNodeIcon(type: string) {
  const icons: Record<string, any> = {
    llm: VideoPlay,
    search: Search,
    print: Document,
    code: Document,
    save: Setting,
    fetch: Connection,
    default: MoreFilled,
  }
  return icons[type] || icons.default
}

function getStatusTagType(status: string): '' | 'success' | 'warning' | 'danger' | 'info' {
  const types: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
    idle: 'info',
    running: 'warning',
    success: 'success',
    failed: 'danger',
    skipped: 'info',
  }
  return types[status] || 'info'
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    idle: '等待',
    running: '执行中',
    success: '成功',
    failed: '失败',
    skipped: '跳过',
  }
  return labels[status] || status
}

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  return `${Math.floor(ms / 60000)}m ${Math.floor((ms % 60000) / 1000)}s`
}

function formatJson(obj: any): string {
  try {
    return JSON.stringify(obj, null, 2)
  } catch {
    return String(obj)
  }
}

function selectNode(node: WorkflowNode) {
  selectedNodeId.value = node.id
  emit('node-click', node)
}

function showNodeDetail(node: WorkflowNode) {
  selectedNode.value = node
  detailDialogVisible.value = true
}

function viewFullLogs() {
  if (selectedNode.value) {
    emit('view-logs', selectedNode.value)
    detailDialogVisible.value = false
  }
}

function handleWheel(e: WheelEvent) {
  const delta = e.deltaY > 0 ? -0.1 : 0.1
  const newZoom = Math.max(0.3, Math.min(2, zoom.value + delta))
  zoom.value = newZoom
}

function handleMouseDown(e: MouseEvent) {
  if (e.button === 0) {
    isDragging.value = true
    lastMousePos.value = { x: e.clientX, y: e.clientY }
  }
}

function handleMouseMove(e: MouseEvent) {
  if (isDragging.value) {
    const dx = e.clientX - lastMousePos.value.x
    const dy = e.clientY - lastMousePos.value.y
    panX.value += dx / zoom.value
    panY.value += dy / zoom.value
    lastMousePos.value = { x: e.clientX, y: e.clientY }
  }
}

function handleMouseUp() {
  isDragging.value = false
}

function zoomIn() {
  zoom.value = Math.min(2, zoom.value + 0.2)
}

function zoomOut() {
  zoom.value = Math.max(0.3, zoom.value - 0.2)
}

function resetZoom() {
  zoom.value = 1
  panX.value = 0
  panY.value = 0
}

function toggleFullscreen() {
  if (!containerRef.value) return

  if (!isFullscreen.value) {
    if (containerRef.value.requestFullscreen) {
      containerRef.value.requestFullscreen()
    }
    isFullscreen.value = true
  } else {
    if (document.exitFullscreen) {
      document.exitFullscreen()
    }
    isFullscreen.value = false
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && isFullscreen.value) {
    isFullscreen.value = false
  }
}

onMounted(() => {
  document.addEventListener('keydown', handleKeydown)
  document.addEventListener('fullscreenchange', () => {
    if (!document.fullscreenElement) {
      isFullscreen.value = false
    }
  })
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.workflow-visualizer {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 400px;
  background: #fafafa;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.visualizer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.toolbar-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.toolbar-info {
  font-size: 12px;
  color: #909399;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.visualizer-canvas {
  flex: 1;
  position: relative;
  overflow: hidden;
  cursor: grab;
  background:
    radial-gradient(circle, #e4e7ed 1px, transparent 1px);
  background-size: 20px 20px;
}

.visualizer-canvas:active {
  cursor: grabbing;
}

.dag-svg {
  width: 100%;
  height: 100%;
  transform-origin: center center;
  transition: transform 0.1s ease-out;
}

.dag-edge {
  transition: stroke 0.3s, stroke-dasharray 0.3s;
}

.edge-animated {
  stroke-dasharray: 5, 5;
}

.edge-flow {
  animation: flowAnimation 1s linear infinite;
}

@keyframes flowAnimation {
  from { stroke-dashoffset: 10; }
  to { stroke-dashoffset: 0; }
}

.dag-node-wrapper {
  cursor: pointer;
}

.dag-node {
  width: 140px;
  height: 70px;
  border-radius: 8px;
  background: #fff;
  border: 2px solid #dcdfe6;
  overflow: hidden;
  transition: all 0.2s;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.dag-node:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  transform: translateY(-2px);
}

.dag-node.node-selected {
  box-shadow: 0 0 0 3px rgba(64, 158, 255, 0.3);
}

.node-idle {
  border-color: #dcdfe6;
  background: #f5f7fa;
}

.node-running {
  border-color: #409eff;
  background: #ecf5ff;
  animation: pulse-border 1.5s infinite;
}

@keyframes pulse-border {
  0%, 100% { box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1), 0 0 0 0 rgba(64, 158, 255, 0.4); }
  50% { box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1), 0 0 0 6px rgba(64, 158, 255, 0); }
}

.node-success {
  border-color: #67c23a;
  background: #f0f9eb;
}

.node-failed {
  border-color: #f56c6c;
  background: #fef0f0;
}

.node-skipped {
  border-color: #909399;
  background: #f4f4f5;
}

.node-header {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  color: #fff;
}

.node-type-icon {
  font-size: 12px;
}

.node-type-label {
  font-size: 10px;
  font-weight: 600;
  text-transform: uppercase;
}

.node-body {
  padding: 6px 8px;
}

.node-name {
  font-size: 12px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.node-status-badge {
  margin-top: 4px;
}

.node-duration {
  padding: 2px 8px;
  font-size: 10px;
  color: #909399;
  text-align: right;
  background: #fafafa;
}

.canvas-empty {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.node-detail {
  max-height: 60vh;
  overflow-y: auto;
}

.detail-section {
  margin-top: 16px;
}

.detail-section h4 {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.detail-section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.log-count {
  font-size: 12px;
  color: #909399;
}

.detail-code {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 12px;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.5;
  overflow-x: auto;
  font-family: 'Consolas', 'Monaco', monospace;
  max-height: 200px;
  overflow-y: auto;
}

.detail-logs {
  background: #1e1e1e;
  border-radius: 6px;
  max-height: 250px;
  overflow-y: auto;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
}

.detail-log-line {
  display: flex;
  padding: 4px 12px;
  gap: 8px;
}

.detail-log-line:hover {
  background: rgba(255, 255, 255, 0.04);
}

.log-time {
  color: #6e7681;
  flex-shrink: 0;
}

.log-level {
  font-weight: 600;
  flex-shrink: 0;
  min-width: 50px;
}

.log-info { color: #c9d1d9; }
.log-warn { color: #e6a23c; }
.log-error { color: #f85149; }
.log-success { color: #7ee787; }
.log-debug { color: #8b949e; }

.log-message {
  color: #c9d1d9;
  word-break: break-all;
}

.detail-log-more {
  padding: 8px 12px;
  color: #6e7681;
  font-style: italic;
  text-align: center;
}
</style>
