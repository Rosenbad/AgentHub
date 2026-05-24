<template>
  <div class="agent-dashboard" ref="dashboardRef">
    <div class="dashboard-trigger" @click="toggleDashboard">
      <el-icon class="trigger-icon" :class="{ active: isOpen }"><DataAnalysis /></el-icon>
      <span class="trigger-label">仪表盘</span>
      <el-icon class="trigger-arrow" :class="{ rotated: isOpen }"><ArrowDown /></el-icon>
    </div>

    <transition name="dropdown">
      <div v-if="isOpen" class="dashboard-panel" @click.stop>
        <div class="panel-header">
          <h3>Agent 状态仪表盘</h3>
          <el-button size="small" text @click="isOpen = false">
            <el-icon><Close /></el-icon>
          </el-button>
        </div>

        <div class="panel-metrics">
          <div class="metric-card">
            <div class="metric-icon" style="background: #ecf5ff; color: #409eff;">
              <el-icon><UserFilled /></el-icon>
            </div>
            <div class="metric-content">
              <div class="metric-value">{{ activeAgentsCount }}<span class="metric-total">/{{ totalAgentsCount }}</span></div>
              <div class="metric-label">活跃 Agent</div>
            </div>
          </div>

          <div class="metric-card">
            <div class="metric-icon" style="background: #f0f9eb; color: #67c23a;">
              <el-icon><CircleCheck /></el-icon>
            </div>
            <div class="metric-content">
              <div class="metric-value">{{ todayTasksCompleted }}</div>
              <div class="metric-label">今日完成</div>
            </div>
          </div>

          <div class="metric-card">
            <div class="metric-icon" style="background: #fef0f0; color: #f56c6c;">
              <el-icon><Coin /></el-icon>
            </div>
            <div class="metric-content">
              <div class="metric-value">{{ formattedTokenUsage }}</div>
              <div class="metric-label">Token 消耗</div>
            </div>
          </div>

          <div class="metric-card">
            <div class="metric-icon" style="background: #fdf6ec; color: #e6a23c;">
              <el-icon><Timer /></el-icon>
            </div>
            <div class="metric-content">
              <div class="metric-value">{{ avgTaskDuration }}</div>
              <div class="metric-label">平均耗时</div>
            </div>
          </div>
        </div>

        <div class="panel-section">
          <div class="section-header">
            <h4>Agent 状态</h4>
            <span class="section-count">{{ agents.length }} 个</span>
          </div>
          <div class="agent-list">
            <div
              v-for="agent in agents"
              :key="agent.id"
              class="agent-item"
              :class="`agent-${agent.status}`"
            >
              <div class="agent-avatar" :style="{ background: getAgentColor(agent.type) }">
                {{ agent.name?.charAt(0).toUpperCase() || 'A' }}
              </div>
              <div class="agent-info">
                <div class="agent-name">{{ agent.name || agent.id }}</div>
                <div class="agent-task" v-if="agent.currentTask">
                  {{ truncateTask(agent.currentTask) }}
                </div>
                <div class="agent-activity" v-else>
                  {{ getActivityText(agent) }}
                </div>
              </div>
              <div class="agent-status">
                <span class="status-dot"></span>
                <span class="status-label">{{ getStatusLabel(agent.status) }}</span>
              </div>
            </div>

            <div v-if="!agents.length" class="agent-empty">
              <el-empty description="暂无 Agent 数据" :image-size="40" />
            </div>
          </div>
        </div>

        <div class="panel-section">
          <div class="section-header">
            <h4>今日任务趋势</h4>
          </div>
          <div class="trend-chart">
            <div class="chart-container">
              <svg :viewBox="`0 0 ${chartWidth} ${chartHeight}`" class="chart-svg">
                <defs>
                  <linearGradient id="chartGradient" x1="0%" y1="0%" x2="0%" y2="100%">
                    <stop offset="0%" style="stop-color:#409eff;stop-opacity:0.3" />
                    <stop offset="100%" style="stop-color:#409eff;stop-opacity:0" />
                  </linearGradient>
                </defs>

                <path
                  :d="areaPath"
                  fill="url(#chartGradient)"
                />

                <path
                  :d="linePath"
                  fill="none"
                  stroke="#409eff"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />

                <circle
                  v-for="(point, i) in chartPoints"
                  :key="i"
                  :cx="point.x"
                  :cy="point.y"
                  r="3"
                  fill="#409eff"
                  class="chart-dot"
                />

                <text
                  v-for="(point, i) in chartPoints"
                  :key="`label-${i}`"
                  :x="point.x"
                  :y="chartHeight - 5"
                  class="chart-label"
                  text-anchor="middle"
                >
                  {{ point.label }}
                </text>
              </svg>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import {
  DataAnalysis, ArrowDown, Close, UserFilled, CircleCheck, Coin, Timer
} from '@element-plus/icons-vue'

export interface AgentInfo {
  id: string
  name?: string
  type: string
  status: 'online' | 'offline' | 'busy'
  currentTask?: string
  lastActivity?: Date
  tasksCompleted?: number
}

const props = withDefaults(defineProps<{
  agents?: AgentInfo[]
  tokenUsage?: number
  todayTasks?: number[]
}>(), {
  agents: () => [],
  tokenUsage: 0,
  todayTasks: () => [3, 5, 8, 6, 12, 7, 10],
})

const emit = defineEmits<{
  'update:visible': [visible: boolean]
}>()

const dashboardRef = ref<HTMLElement | null>(null)
const isOpen = ref(false)

const chartWidth = 280
const chartHeight = 80
const chartPadding = 30

const activeAgentsCount = computed(() =>
  props.agents.filter(a => a.status === 'online' || a.status === 'busy').length
)

const totalAgentsCount = computed(() => props.agents.length)

const todayTasksCompleted = computed(() => {
  const today = new Date().getDate()
  return props.todayTasks[today % 7] || 0
})

const formattedTokenUsage = computed(() => {
  const tokens = props.tokenUsage
  if (tokens >= 1000000) return `${(tokens / 1000000).toFixed(1)}M`
  if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}K`
  return String(tokens)
})

const avgTaskDuration = computed(() => {
  const times = [45, 120, 90, 60, 180, 75]
  const avg = times.reduce((a, b) => a + b, 0) / times.length
  if (avg < 60) return `${Math.round(avg)}s`
  return `${Math.floor(avg / 60)}m ${Math.round(avg % 60)}s`
})

const chartPoints = computed(() => {
  const data = props.todayTasks.length >= 7 ? props.todayTasks.slice(-7) : [
    0, 0, 0, 0, 0, 0, 0
  ].map((_, i) => props.todayTasks[i] || Math.floor(Math.random() * 10) + 2)

  const days = ['一', '二', '三', '四', '五', '六', '日']
  const maxVal = Math.max(...data, 1)
  const minVal = 0
  const range = maxVal - minVal || 1

  const chartAreaWidth = chartWidth - chartPadding * 2
  const chartAreaHeight = chartHeight - chartPadding * 2

  return data.map((val, i) => {
    const x = chartPadding + (i / (data.length - 1)) * chartAreaWidth
    const y = chartHeight - chartPadding - ((val - minVal) / range) * chartAreaHeight
    return {
      x,
      y,
      value: val,
      label: days[i] || String(i + 1),
    }
  })
})

const linePath = computed(() => {
  if (chartPoints.value.length === 0) return ''
  const points = chartPoints.value
  return points.map((p, i) =>
    i === 0 ? `M ${p.x} ${p.y}` : `L ${p.x} ${p.y}`
  ).join(' ')
})

const areaPath = computed(() => {
  if (chartPoints.value.length === 0) return ''
  const points = chartPoints.value
  const line = points.map((p, i) =>
    i === 0 ? `M ${p.x} ${p.y}` : `L ${p.x} ${p.y}`
  ).join(' ')

  const bottomLeft = `L ${points[0].x} ${chartHeight - chartPadding}`
  const bottomRight = `L ${points[points.length - 1].x} ${chartHeight - chartPadding}`
  const close = 'Z'

  return `${line} ${bottomRight} ${bottomLeft} ${close}`
})

function toggleDashboard() {
  isOpen.value = !isOpen.value
  emit('update:visible', isOpen.value)
}

function getAgentColor(type: string): string {
  const colors: Record<string, string> = {
    llm: '#e6a23c',
    search: '#409eff',
    print: '#67c23a',
    code: '#f56c6c',
    save: '#909399',
    default: '#409eff',
  }
  return colors[type] || colors.default
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    online: '在线',
    offline: '离线',
    busy: '忙碌',
  }
  return labels[status] || status
}

function truncateTask(task: string): string {
  if (task.length <= 20) return task
  return task.substring(0, 20) + '...'
}

function getActivityText(agent: AgentInfo): string {
  if (agent.lastActivity) {
    const diff = Date.now() - new Date(agent.lastActivity).getTime()
    const minutes = Math.floor(diff / 60000)
    if (minutes < 1) return '刚刚活动'
    if (minutes < 60) return `${minutes} 分钟前`
    const hours = Math.floor(minutes / 60)
    if (hours < 24) return `${hours} 小时前`
    return `${Math.floor(hours / 24)} 天前`
  }
  return '暂无活动'
}

function handleClickOutside(e: MouseEvent) {
  if (dashboardRef.value && !dashboardRef.value.contains(e.target as Node)) {
    isOpen.value = false
  }
}

onMounted(() => {
  document.addEventListener('click', handleClickOutside)
})

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
})
</script>

<style scoped>
.agent-dashboard {
  position: relative;
}

.dashboard-trigger {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
  font-size: 13px;
  color: #606266;
}

.dashboard-trigger:hover {
  background: #f0f2f5;
}

.trigger-icon {
  font-size: 16px;
  transition: color 0.2s;
}

.trigger-icon.active {
  color: #409eff;
}

.trigger-label {
  font-weight: 500;
}

.trigger-arrow {
  font-size: 12px;
  transition: transform 0.2s;
}

.trigger-arrow.rotated {
  transform: rotate(180deg);
}

.dashboard-panel {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  width: 360px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12), 0 0 0 1px rgba(0, 0, 0, 0.05);
  z-index: 1000;
  overflow: hidden;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
  background: #fafbfc;
}

.panel-header h3 {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.panel-metrics {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  padding: 16px;
}

.metric-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  background: #fafafa;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}

.metric-icon {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.metric-icon .el-icon {
  font-size: 18px;
}

.metric-content {
  flex: 1;
  min-width: 0;
}

.metric-value {
  font-size: 18px;
  font-weight: 700;
  color: #303133;
  line-height: 1.2;
}

.metric-total {
  font-size: 14px;
  font-weight: 500;
  color: #909399;
}

.metric-label {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
}

.panel-section {
  padding: 0 16px 16px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.section-header h4 {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.section-count {
  font-size: 11px;
  color: #909399;
}

.agent-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 200px;
  overflow-y: auto;
}

.agent-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  background: #fafafa;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  transition: all 0.2s;
}

.agent-item:hover {
  background: #f5f7fa;
  border-color: #dcdfe6;
}

.agent-online {
  border-left: 3px solid #67c23a;
}

.agent-busy {
  border-left: 3px solid #e6a23c;
}

.agent-offline {
  border-left: 3px solid #909399;
  opacity: 0.6;
}

.agent-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  flex-shrink: 0;
}

.agent-info {
  flex: 1;
  min-width: 0;
}

.agent-name {
  font-size: 13px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.agent-task,
.agent-activity {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.agent-status {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #909399;
}

.agent-online .status-dot {
  background: #67c23a;
}

.agent-busy .status-dot {
  background: #e6a23c;
  animation: pulse-dot 1.5s infinite;
}

@keyframes pulse-dot {
  0%, 100% { box-shadow: 0 0 0 0 rgba(230, 162, 60, 0.4); }
  50% { box-shadow: 0 0 0 4px rgba(230, 162, 60, 0); }
}

.status-label {
  font-size: 11px;
  color: #909399;
}

.agent-empty {
  padding: 20px;
  text-align: center;
}

.trend-chart {
  background: #fafafa;
  border-radius: 8px;
  padding: 12px;
}

.chart-container {
  width: 100%;
}

.chart-svg {
  width: 100%;
  height: auto;
  display: block;
}

.chart-dot {
  transition: r 0.2s;
}

.chart-dot:hover {
  r: 5;
}

.chart-label {
  font-size: 9px;
  fill: #909399;
}

.dropdown-enter-active,
.dropdown-leave-active {
  transition: all 0.2s ease;
}

.dropdown-enter-from,
.dropdown-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
