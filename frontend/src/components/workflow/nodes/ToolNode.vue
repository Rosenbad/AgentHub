<template>
  <div
    class="wf-node"
    :class="{ selected }"
    :style="{ borderLeftColor: data?.color || '#06b6d4' }"
  >
    <span class="wf-node-status" :class="`status-${status}`" />

    <div class="wf-node-header">
      <span class="wf-node-icon">{{ data?.icon || '🔧' }}</span>
      <span class="wf-node-label">{{ data?.config?.label || id }}</span>
    </div>

    <div class="wf-node-footer">
      <span class="wf-node-badge">{{ toolTypeLabel }}</span>
    </div>

    <Handle type="target" :position="Position.Top" class="handle" />
    <Handle type="source" :position="Position.Bottom" class="handle" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'

const props = defineProps<{
  id: string
  data?: {
    type?: string
    category?: string
    config?: { label?: string }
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

const toolTypeLabel = computed(() => {
  const t = props.data?.type
  if (t === 'httpRequest') return 'HTTP'
  if (t === 'codeExecute') return 'Code'
  if (t === 'fileOperation') return 'File'
  return t || '工具'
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