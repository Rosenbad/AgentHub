<template>
  <div
    class="wf-node wf-node-logic"
    :class="{ selected }"
    :style="{ borderLeftColor: data?.color || '#f59e0b' }"
  >
    <span class="wf-node-status" :class="`status-${status}`" />

    <div class="wf-node-header">
      <span class="wf-node-icon">{{ data?.icon || '🔀' }}</span>
      <span class="wf-node-label">{{ data?.config?.label || id }}</span>
    </div>

    <div class="wf-node-footer">
      <span class="wf-node-badge">{{ logicTypeLabel }}</span>
    </div>

    <Handle type="target" :position="Position.Top" class="handle" />

    <div class="logic-outputs">
      <div
        v-for="(output, idx) in outputHandles"
        :key="idx"
        class="logic-output-item"
      >
        <span class="logic-output-label">{{ output.label }}</span>
        <Handle
          type="source"
          :position="Position.Bottom"
          :id="output.id"
          class="handle"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'

interface OutputHandle {
  id: string
  label: string
}

const props = defineProps<{
  id: string
  data?: {
    type?: string
    category?: string
    config?: {
      label?: string
      branches?: number
    }
    icon?: string
    color?: string
    status?: string
  }
  selected?: boolean
}>()

const status = computed(() => {
  const s = props.data?.status
  if (s === 'pending' || s === 'running') return 'running'
  if (s === 'completed') return 'completed'
  if (s === 'failed') return 'failed'
  if (s === 'paused') return 'paused'
  return 'idle'
})

const logicTypeLabel = computed(() => {
  const t = props.data?.type
  if (t === 'condition') return '条件判断'
  if (t === 'loop') return '循环'
  if (t === 'parallel') return '并行分支'
  return t || '逻辑'
})

const outputHandles = computed<OutputHandle[]>(() => {
  const t = props.data?.type
  if (t === 'condition') {
    return [
      { id: `handle-${props.id}-output-0`, label: 'true' },
      { id: `handle-${props.id}-output-1`, label: 'false' },
      { id: `handle-${props.id}-output-2`, label: 'default' },
    ]
  }
  if (t === 'loop') {
    return [
      { id: `handle-${props.id}-output-0`, label: 'body' },
      { id: `handle-${props.id}-output-1`, label: 'done' },
    ]
  }
  if (t === 'parallel') {
    const count = props.data?.config?.branches || 3
    return Array.from({ length: count }, (_, i) => ({
      id: `handle-${props.id}-output-${i}`,
      label: `${i + 1}`,
    }))
  }
  return [{ id: `handle-${props.id}-output-0`, label: 'out' }]
})
</script>

<style scoped>
.wf-node {
  min-width: 160px;
  background: white;
  border-radius: 8px;
  padding: 12px;
  border: 1px solid #e4e7ed;
  border-left-width: 4px;
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.wf-node:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  transform: translateY(-1px);
}

.wf-node.selected {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.2);
}

.wf-node-logic {
  border-radius: 12px;
  border-width: 2px;
}

.wf-node-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.wf-node-icon {
  font-size: 20px;
}

.wf-node-label {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.wf-node-footer {
  display: flex;
  align-items: center;
  gap: 4px;
}

.wf-node-badge {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
  background: #f0f2f5;
  color: #909399;
}

.wf-node-status {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.logic-outputs {
  display: flex;
  justify-content: space-around;
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px dashed #e4e7ed;
}

.logic-output-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  position: relative;
  min-width: 40px;
}

.logic-output-label {
  font-size: 10px;
  font-weight: 500;
  color: #909399;
  text-transform: uppercase;
}

.status-idle {
  background: #c0c4cc;
}

.status-running {
  background: #409eff;
  animation: pulse 1.5s infinite;
}

.status-completed {
  background: #67c23a;
}

.status-failed {
  background: #f56c6c;
}

.status-paused {
  background: #e6a23c;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.handle {
  width: 10px;
  height: 10px;
  border: 2px solid #909399;
  background: white;
}
</style>