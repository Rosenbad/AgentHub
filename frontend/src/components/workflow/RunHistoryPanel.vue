<template>
  <div class="run-history-panel">
    <div v-if="runs.length === 0" class="rh-empty">
      <el-empty description="暂无运行记录" />
    </div>
    <div v-else class="rh-timeline">
      <div
        v-for="run in runs"
        :key="run.id"
        class="rh-item"
        :class="`rh-${run.status}`"
      >
        <div class="rh-item-header">
          <span class="rh-status-icon">{{ statusIcon(run.status) }}</span>
          <span class="rh-time">{{ formatTime(run.startTime) }}</span>
          <el-tag :type="statusType(run.status)" size="small">{{ statusLabel(run.status) }}</el-tag>
        </div>
        <div class="rh-item-body">
          <div class="rh-item-info">
            <span>触发方式：{{ triggerLabel(run.trigger) }}</span>
            <span>耗时：{{ formatDuration(run.duration) }}</span>
          </div>
          <div class="rh-item-progress">
            <span>{{ run.completedNodes }}/{{ run.totalNodes }} 节点</span>
            <el-progress
              :percentage="Math.round((run.completedNodes / run.totalNodes) * 100)"
              :status="run.status === 'failed' ? 'exception' : undefined"
              :stroke-width="6"
            />
          </div>
          <div
            v-if="expandedRunId === run.id"
            class="rh-node-details"
          >
            <div class="rh-node-title">节点执行详情</div>
            <div
              v-for="node in run.nodes || []"
              :key="node.id"
              class="rh-node-row"
              :class="`node-${node.status}`"
            >
              <span class="rh-node-icon">{{ nodeStatusIcon(node.status) }}</span>
              <span class="rh-node-label">{{ node.label }}</span>
              <span class="rh-node-time">{{ node.duration }}ms</span>
            </div>
          </div>
        </div>
        <div class="rh-item-actions">
          <el-button size="small" text type="primary" @click="toggleExpand(run.id)">
            {{ expandedRunId === run.id ? '收起' : '展开' }}节点详情
          </el-button>
          <el-button size="small" text type="primary" @click="$emit('replay', run.id)">
            查看详情
          </el-button>
          <el-button v-if="run.status === 'failed'" size="small" text type="warning" @click="handleRetry(run.id)">
            重试
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

interface NodeDetail {
  id: string
  label: string
  status: 'completed' | 'failed' | 'running' | 'pending'
  duration: number
}

interface RunRecord {
  id: string
  status: 'completed' | 'failed' | 'paused'
  startTime: string
  duration: number
  trigger: 'manual' | 'webhook' | 'cron'
  completedNodes: number
  totalNodes: number
  nodes?: NodeDetail[]
}

defineProps<{
  workflowId: string | null
}>()

defineEmits<{
  replay: [runId: string]
}>()

const expandedRunId = ref<string | null>(null)

const runs = ref<RunRecord[]>([
  {
    id: 'run-1', status: 'completed', startTime: '2026-05-14T14:30:00', duration: 45000,
    trigger: 'manual', completedNodes: 4, totalNodes: 4,
    nodes: [
      { id: 'n1', label: '手动触发', status: 'completed', duration: 120 },
      { id: 'n2', label: '代码生成', status: 'completed', duration: 18500 },
      { id: 'n3', label: '代码审查', status: 'completed', duration: 15200 },
      { id: 'n4', label: '结束', status: 'completed', duration: 80 },
    ],
  },
  {
    id: 'run-2', status: 'failed', startTime: '2026-05-14T13:15:00', duration: 32000,
    trigger: 'webhook', completedNodes: 2, totalNodes: 5,
    nodes: [
      { id: 'n1', label: 'Webhook', status: 'completed', duration: 200 },
      { id: 'n2', label: '安全扫描', status: 'completed', duration: 12500 },
      { id: 'n3', label: '部署上线', status: 'failed', duration: 30100 },
      { id: 'n4', label: '通知', status: 'pending', duration: 0 },
      { id: 'n5', label: '结束', status: 'pending', duration: 0 },
    ],
  },
  {
    id: 'run-3', status: 'completed', startTime: '2026-05-14T11:00:00', duration: 28000,
    trigger: 'cron', completedNodes: 3, totalNodes: 3,
    nodes: [
      { id: 'n1', label: '定时触发', status: 'completed', duration: 50 },
      { id: 'n2', label: '文档生成', status: 'completed', duration: 22000 },
      { id: 'n3', label: '结束', status: 'completed', duration: 60 },
    ],
  },
  {
    id: 'run-4', status: 'completed', startTime: '2026-05-13T18:20:00', duration: 52000,
    trigger: 'manual', completedNodes: 6, totalNodes: 6,
    nodes: [
      { id: 'n1', label: '手动触发', status: 'completed', duration: 100 },
      { id: 'n2', label: '安全审查', status: 'completed', duration: 14200 },
      { id: 'n3', label: '性能审查', status: 'completed', duration: 16800 },
      { id: 'n4', label: '风格审查', status: 'completed', duration: 13200 },
      { id: 'n5', label: '报告生成', status: 'completed', duration: 7200 },
      { id: 'n6', label: '结束', status: 'completed', duration: 70 },
    ],
  },
  {
    id: 'run-5', status: 'failed', startTime: '2026-05-13T15:45:00', duration: 12000,
    trigger: 'manual', completedNodes: 1, totalNodes: 4,
    nodes: [
      { id: 'n1', label: '手动触发', status: 'completed', duration: 100 },
      { id: 'n2', label: '根因分析', status: 'failed', duration: 30200 },
      { id: 'n3', label: '代码修复', status: 'pending', duration: 0 },
      { id: 'n4', label: '结束', status: 'pending', duration: 0 },
    ],
  },
  {
    id: 'run-6', status: 'completed', startTime: '2026-05-13T09:10:00', duration: 38000,
    trigger: 'manual', completedNodes: 5, totalNodes: 5,
    nodes: [
      { id: 'n1', label: '手动触发', status: 'completed', duration: 80 },
      { id: 'n2', label: '测试用例', status: 'completed', duration: 12500 },
      { id: 'n3', label: '执行测试', status: 'completed', duration: 18000 },
      { id: 'n4', label: '报告生成', status: 'completed', duration: 6800 },
      { id: 'n5', label: '结束', status: 'completed', duration: 60 },
    ],
  },
])

function toggleExpand(runId: string) {
  expandedRunId.value = expandedRunId.value === runId ? null : runId
}

function formatTime(startTime: string): string {
  const now = Date.now()
  const start = new Date(startTime).getTime()
  const diffMs = now - start
  const diffMin = Math.floor(diffMs / 60000)
  const diffHour = Math.floor(diffMs / 3600000)
  const diffDay = Math.floor(diffMs / 86400000)

  if (diffMin < 1) return '刚刚'
  if (diffMin < 60) return `${diffMin}分钟前`
  if (diffHour < 24) return `${diffHour}小时前`
  if (diffDay < 7) return `${diffDay}天前`
  return new Date(startTime).toLocaleDateString('zh-CN')
}

function formatDuration(ms: number): string {
  const seconds = Math.floor(ms / 1000)
  if (seconds < 60) return `${seconds}秒`
  const minutes = Math.floor(seconds / 60)
  const remainSeconds = seconds % 60
  if (remainSeconds === 0) return `${minutes}分钟`
  return `${minutes}分${remainSeconds}秒`
}

function statusIcon(status: string): string {
  const icons: Record<string, string> = { completed: '✅', failed: '❌', paused: '⏸' }
  return icons[status] || '❓'
}

function statusType(status: string): 'success' | 'danger' | 'warning' | 'info' {
  const types: Record<string, 'success' | 'danger' | 'warning' | 'info'> = {
    completed: 'success', failed: 'danger', paused: 'warning',
  }
  return types[status] || 'info'
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = { completed: '已完成', failed: '失败', paused: '已暂停' }
  return labels[status] || '未知'
}

function triggerLabel(trigger: string): string {
  const labels: Record<string, string> = { manual: '手动', cron: '定时', webhook: 'Webhook' }
  return labels[trigger] || trigger
}

function nodeStatusIcon(status: string): string {
  const icons: Record<string, string> = {
    completed: '✅', failed: '❌', running: '🔄', pending: '⏳',
  }
  return icons[status] || '❓'
}

function handleRetry(runId: string) {
  console.log('Retry run:', runId)
}
</script>

<style scoped>
.run-history-panel {
  height: 100%;
  overflow-y: auto;
}

.rh-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 20px;
}

.rh-timeline {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.rh-item {
  position: relative;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-left: 3px solid #67c23a;
  border-radius: 6px;
  padding: 14px 16px;
  transition: box-shadow 0.2s;
}

.rh-item:hover {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

.rh-item.rh-completed { border-left-color: #67c23a; }
.rh-item.rh-failed { border-left-color: #f56c6c; background: #fef0f0; }
.rh-item.rh-paused { border-left-color: #e6a23c; }

.rh-item-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.rh-status-icon { font-size: 16px; flex-shrink: 0; }
.rh-time { flex: 1; font-size: 13px; color: #909399; }

.rh-item-body { margin-bottom: 4px; }

.rh-item-info {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}

.rh-item-progress {
  display: flex;
  align-items: center;
  gap: 12px;
}

.rh-item-progress > span {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}

.rh-item-progress .el-progress { flex: 1; }

.rh-node-details {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid #ebeef5;
}

.rh-node-title {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 8px;
}

.rh-node-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 4px;
  font-size: 12px;
  transition: background 0.15s;
}

.rh-node-row:hover { background: #f5f7fa; }

.node-completed { color: #67c23a; }
.node-failed { color: #f56c6c; background: #fef0f0; }
.node-running { color: #409eff; }
.node-pending { color: #c0c4cc; }

.rh-node-icon { font-size: 12px; flex-shrink: 0; }
.rh-node-label { flex: 1; color: #303133; }
.rh-node-time { font-size: 11px; color: #909399; }

.rh-item-actions {
  display: flex;
  gap: 4px;
  justify-content: flex-end;
  padding-top: 8px;
  border-top: 1px solid #ebeef5;
}
</style>