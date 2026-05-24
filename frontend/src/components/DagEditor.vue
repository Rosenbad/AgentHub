<template>
  <div class="dag-editor">
    <!-- 工具栏 -->
    <div class="dag-toolbar">
      <div class="toolbar-left">
        <span class="toolbar-label">节点: {{ nodes.length }} | 连线: {{ edges.length }}</span>
      </div>
      <div class="toolbar-right">
        <el-button size="small" @click="fitView" :disabled="!nodes.length">
          <el-icon><FullScreen /></el-icon> 适应画布
        </el-button>
        <el-button size="small" @click="toggleBackground">
          {{ showGrid ? '隐藏网格' : '显示网格' }}
        </el-button>
      </div>
    </div>

    <!-- Vue Flow 画布 -->
    <div class="vue-flow-wrapper">
      <VueFlow
        ref="vueFlowRef"
        :nodes="flowNodes"
        :edges="flowEdges"
        :default-viewport="{ x: 200, y: 100, zoom: 0.9 }"
        :min-zoom="0.3"
        :max-zoom="2"
        @nodes-change="onNodesChange"
        @edges-change="onEdgesChange"
        @node-click="onNodeClick"
        @pane-click="onPaneClick"
        @connect="onConnect"
        fit-view-on-init
      >
        <!-- 自定义节点渲染 -->
        <template #node-custom="nodeProps">
          <div class="custom-node" :class="[nodeClass(nodeProps.data)]" @dblclick="editNode(nodeProps)">
            <div class="custom-node-header">
              <span class="node-type-badge">{{ nodeProps.data.agentType }}</span>
              <el-icon class="node-close-btn" size="12" @click.stop="removeNode(nodeProps.id)">
                <Close />
              </el-icon>
            </div>
            <div class="custom-node-body">
              <strong>{{ nodeProps.data.label || nodeProps.id }}</strong>
            </div>
            <div class="custom-node-footer" v-if="nodeProps.data.configMsg">
              <small>{{ nodeProps.data.configMsg }}</small>
            </div>
          </div>
        </template>

        <Background :gap="20" :variant="showGrid ? 'dots' : 'none'" />
        <Controls />
        <MiniMap :node-color="miniMapNodeColor" />
      </VueFlow>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import {
  VueFlow,
  useVueFlow,
  type Node,
  type Edge,
  type NodeChange,
  type EdgeChange,
  type Connection,
} from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import { FullScreen, Close } from '@element-plus/icons-vue'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import '@vue-flow/minimap/dist/style.css'
import type { DagNode, DagEdge, AgentType } from '@/types'

const props = defineProps<{
  nodes: DagNode[]
  edges: DagEdge[]
  agentTypes: AgentType
}>()

const emit = defineEmits<{
  'update:nodes': [nodes: DagNode[]]
  'update:edges': [edges: DagEdge[]]
  'node-edit': [node: DagNode]
}>()

const showGrid = ref(true)
const vueFlowRef = ref<any>(null)

// ===== 转换为 Vue Flow 格式 =====
const flowNodes = computed<Node[]>(() =>
  props.nodes.map((n, i) => ({
    id: n.id,
    type: 'custom',
    position: n.config._pos ?? { x: 100 + (i % 3) * 220, y: 80 + Math.floor(i / 3) * 150 },
    data: {
      label: n.config.label || n.id,
      agentType: n.type,
      configMsg: summarizeConfig(n.config),
      _rawConfig: n.config,
    },
  }))
)

const flowEdges = computed<Edge[]>(() =>
  props.edges.map((e, i) => ({
    id: `e-${i}`,
    source: e.source,
    target: e.target,
    animated: true,
    style: { stroke: '#409eff' },
  }))
)

// ===== 事件处理 =====
function onNodesChange(changes: NodeChange[]) {
  // 位置更新同步回 props
  for (const ch of changes) {
    if (ch.type === 'position' && ch.position) {
      const dagNode = props.nodes.find(n => n.id === ch.id)
      if (dagNode) {
        dagNode.config._pos = ch.position
      }
    }
  }
}

function onEdgesChange(changes: EdgeChange[]) {
  // 处理删除边
  for (const ch of changes) {
    if (ch.type === 'remove') {
      const idx = parseInt(ch.id.replace('e-', ''))
      if (!isNaN(idx) && idx < props.edges.length) {
        const newEdges = [...props.edges]
        newEdges.splice(idx, 1)
        emit('update:edges', newEdges)
      }
    }
  }
}

function onNodeClick({ node }: { node: Node }) {
  // 点击选中
}

function onPaneClick() {
  // 点击空白取消选中
}

function onConnect(connection: Connection) {
  if (!connection.source || !connection.target) return
  const newEdge: DagEdge = {
    source: connection.source,
    target: connection.target,
  }
  emit('update:edges', [...props.edges, newEdge])
}

function editNode(nodeProps: any) {
  const dagNode = props.nodes.find(n => n.id === nodeProps.id)
  if (dagNode) {
    emit('node-edit', dagNode)
  }
}

function removeNode(nodeId: string) {
  const newNodes = props.nodes.filter(n => n.id !== nodeId)
  const newEdges = props.edges.filter(e => e.source !== nodeId && e.target !== nodeId)
  emit('update:nodes', newNodes)
  emit('update:edges', newEdges)
}

function fitView() {
  vueFlowRef.value?.fitView()
}

function toggleBackground() {
  showGrid.value = !showGrid.value
}

function miniMapNodeColor(node: any) {
  if (!node.data) return '#409eff'
  const t = node.data.agentType
  if (t === 'print') return '#67c23a'
  if (t === 'llm') return '#e6a23c'
  if (t === 'search') return '#409eff'
  if (t === 'save') return '#909399'
  return '#409eff'
}

function nodeClass(data: any) {
  if (!data) return ''
  const t = data.agentType
  if (t === 'print') return 'node-print'
  if (t === 'llm') return 'node-llm'
  if (t === 'search') return 'node-search'
  if (t === 'save') return 'node-save'
  return ''
}

function summarizeConfig(config: Record<string, any>) {
  if (!config) return ''
  const parts: string[] = []
  if (config.message) parts.push(`📝 ${config.message.substring(0, 20)}`)
  if (config.prompt) parts.push(`🤖 ${config.prompt.substring(0, 20)}`)
  if (config.query) parts.push(`🔍 ${config.query.substring(0, 20)}`)
  if (config.filename) parts.push(`💾 ${config.filename}`)
  return parts.join(' | ')
}

// 当外部 nodes/edges 变化时通知父组件
watch(() => props.nodes, (val) => {
  emit('update:nodes', val)
}, { deep: true })
</script>

<style scoped>
.dag-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}
.dag-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}
.toolbar-label {
  font-size: 13px;
  color: #909399;
}
.toolbar-right {
  display: flex;
  gap: 8px;
}
.vue-flow-wrapper {
  flex: 1;
  min-height: 400px;
}

/* 自定义节点样式 */
.custom-node {
  min-width: 150px;
  border-radius: 8px;
  border: 2px solid #409eff;
  background: #fff;
  font-size: 13px;
  cursor: pointer;
  transition: box-shadow 0.2s;
}
.custom-node:hover {
  box-shadow: 0 2px 12px rgba(0,0,0,0.15);
}
.custom-node-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 4px 8px;
  background: #409eff;
  color: #fff;
  border-radius: 6px 6px 0 0;
}
.node-print  .custom-node-header { background: #67c23a; }
.node-llm    .custom-node-header { background: #e6a23c; }
.node-search .custom-node-header { background: #409eff; }
.node-save   .custom-node-header { background: #909399; }
.node-type-badge {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
}
.node-close-btn {
  cursor: pointer;
  opacity: 0.7;
}
.node-close-btn:hover {
  opacity: 1;
}
.custom-node-body {
  padding: 8px;
  text-align: center;
}
.custom-node-footer {
  padding: 2px 8px 6px;
  font-size: 11px;
  color: #909399;
}
</style>
