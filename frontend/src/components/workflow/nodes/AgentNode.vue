<template>
  <div
    class="wf-node"
    :class="[`status-${status}`, { selected }]"
    :style="{ '--node-color': data?.color || '#8b5cf6' }"
  >
    <div v-if="status === 'running'" class="wf-node-spinner">
      <svg class="spinner-ring" viewBox="0 0 40 40">
        <circle cx="20" cy="20" r="18" fill="none" stroke="var(--node-color)" stroke-width="2.5" stroke-dasharray="80 30" stroke-linecap="round" />
      </svg>
    </div>

    <div v-if="status === 'completed'" class="wf-node-check">
      <svg viewBox="0 0 16 16" width="16" height="16">
        <circle cx="8" cy="8" r="8" fill="#67c23a" />
        <path d="M4.5 8L7 10.5L11.5 5.5" stroke="#fff" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </div>

    <div v-if="status === 'failed'" class="wf-node-check">
      <svg viewBox="0 0 16 16" width="16" height="16">
        <circle cx="8" cy="8" r="8" fill="#f56c6c" />
        <path d="M5.5 5.5L10.5 10.5M10.5 5.5L5.5 10.5" stroke="#fff" stroke-width="1.8" fill="none" stroke-linecap="round" />
      </svg>
    </div>

    <span v-if="isBreakpoint" class="wf-node-breakpoint" />

    <div class="wf-node-header">
      <div class="wf-node-avatar" :style="avatarStyle">
        <span class="wf-node-avatar-text">{{ agentInitial }}</span>
      </div>
      <span class="wf-node-label">{{ data?.config?.label || id }}</span>
    </div>

    <div class="wf-node-footer">
      <span class="wf-node-badge">{{ agentTypeLabel }}</span>
      <span v-if="executionTimeText" class="wf-node-timer">{{ executionTimeText }}</span>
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
    config?: {
      label?: string
      agentType?: string
    }
    icon?: string
    color?: string
    status?: string
    executionTime?: number
    debugBreakpoints?: string[]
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

const isBreakpoint = computed(() => {
  const bps = props.data?.debugBreakpoints
  if (!bps || !Array.isArray(bps)) return false
  return bps.includes(props.id)
})

const agentTypeLabel = computed(() => {
  const t = props.data?.config?.agentType || props.data?.type
  if (t === 'codeGenAgent' || t === 'codeGen') return '代码生成'
  if (t === 'codeReviewAgent' || t === 'codeReview') return '代码审查'
  if (t === 'deployAgent' || t === 'deploy') return '部署'
  if (t === 'docAgent' || t === 'doc') return '文档'
  if (t === 'testAgent' || t === 'test') return '测试'
  return t || 'Agent'
})

const executionTimeText = computed(() => {
  const ms = props.data?.executionTime
  if (!ms) return ''
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  return `${Math.floor(ms / 60000)}m`
})

const agentInitial = computed(() => {
  const label = props.data?.config?.label || props.data?.type || 'A'
  return label.charAt(0).toUpperCase()
})

const avatarStyle = computed(() => {
  const color = props.data?.color || '#8b5cf6'
  return {
    background: `linear-gradient(135deg, ${color} 0%, ${lightenColor(color, 30)} 100%)`,
    boxShadow: props.data?.status === 'running'
      ? `0 0 12px ${color}80`
      : props.data?.status === 'completed'
      ? `0 0 8px ${color}40`
      : 'none',
  }
})

function lightenColor(hex: string, percent: number): string {
  const num = parseInt(hex.replace('#', ''), 16)
  const r = Math.min(255, (num >> 16) + Math.round(255 * percent / 100))
  const g = Math.min(255, ((num >> 8) & 0x00FF) + Math.round(255 * percent / 100))
  const b = Math.min(255, (num & 0x0000FF) + Math.round(255 * percent / 100))
  return `#${(r << 16 | g << 8 | b).toString(16).padStart(6, '0')}`
}
</script>

<style scoped>
.wf-node {
  min-width: 170px;
  background: linear-gradient(135deg, #faf6f0 0%, #fff 100%);
  border-radius: 10px;
  padding: 12px 14px;
  border: 1.5px solid var(--cn-border, #d9d0c1);
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.06);
}

.wf-node:hover {
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.12);
  transform: translateY(-2px);
}

.wf-node.selected {
  border-color: var(--node-color);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--node-color) 20%, transparent);
}

.wf-node.status-running {
  border-color: var(--node-color);
  box-shadow: 0 0 20px color-mix(in srgb, var(--node-color) 25%, transparent);
  animation: node-glow 2s ease-in-out infinite;
}

.wf-node.status-completed {
  border-color: var(--cn-jade, #3a8a7a);
  background: linear-gradient(135deg, #e8f5f0 0%, #fff 100%);
}

.wf-node.status-failed {
  border-color: var(--cn-vermilion, #c23a2b);
  background: linear-gradient(135deg, #fce8e5 0%, #fff 100%);
}

@keyframes node-glow {
  0%, 100% { box-shadow: 0 0 15px color-mix(in srgb, var(--node-color) 20%, transparent); }
  50% { box-shadow: 0 0 25px color-mix(in srgb, var(--node-color) 35%, transparent); }
}

.wf-node-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.wf-node-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: box-shadow 0.3s;
}

.wf-node-avatar-text {
  color: #fff;
  font-size: 14px;
  font-weight: 700;
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
}

.wf-node-label {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.wf-node-footer {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-left: 42px;
}

.wf-node-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: color-mix(in srgb, var(--node-color) 10%, #f5f7fa);
  color: var(--node-color);
  font-weight: 500;
}

.wf-node-timer {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  background: #ecf5ff;
  color: #409eff;
  font-variant-numeric: tabular-nums;
}

.wf-node-spinner {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 28px;
  height: 28px;
}

.spinner-ring {
  width: 100%;
  height: 100%;
  animation: spin 1.2s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.wf-node-check {
  position: absolute;
  top: -6px;
  right: -6px;
  filter: drop-shadow(0 1px 3px rgba(0,0,0,0.2));
  animation: pop-in 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
}

@keyframes pop-in {
  from { transform: scale(0); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

.wf-node-breakpoint {
  position: absolute;
  top: 4px;
  left: 4px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f56c6c;
  box-shadow: 0 0 4px rgba(245, 108, 108, 0.6);
}

.handle {
  width: 10px;
  height: 10px;
  border: 2px solid #909399;
  background: white;
  transition: all 0.2s;
}

.wf-node:hover .handle {
  border-color: var(--node-color);
  background: color-mix(in srgb, var(--node-color) 10%, white);
}
</style>