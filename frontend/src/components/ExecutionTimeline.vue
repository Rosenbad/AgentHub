<template>
  <div class="execution-timeline">
    <div class="timeline-header">
      <div class="header-title">
        <el-icon><Clock /></el-icon>
        <span>执行时间轴</span>
      </div>
      <el-button size="small" text @click="loadTimeline" :loading="loading">
        <el-icon><Refresh /></el-icon>
      </el-button>
    </div>

    <div v-if="loading" class="timeline-loading">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>加载时间线...</span>
    </div>

    <div v-else-if="!timeline" class="timeline-empty">
      <el-empty description="暂无执行数据" :image-size="48" />
    </div>

    <div v-else class="timeline-body">
      <!-- 总览 -->
      <div class="timeline-summary">
        <div class="summary-item">
          <span class="summary-label">总时长</span>
          <span class="summary-value">{{ formatDuration(timeline.total_duration) }}</span>
        </div>
        <div class="summary-item">
          <span class="summary-label">阶段数</span>
          <span class="summary-value">{{ timeline.stages.length }}</span>
        </div>
      </div>

      <!-- 泳道图 -->
      <div class="swimlane-chart">
        <!-- 时间刻度 -->
        <div class="time-axis">
          <div class="time-label" v-for="tick in timeTicks" :key="tick" :style="{ left: tick.percent + '%' }">
            {{ tick.label }}
          </div>
        </div>

        <!-- 阶段泳道 -->
        <div
          v-for="(stage, idx) in normalizedStages"
          :key="stage.name"
          class="stage-lane"
          :class="{ 'stage-active': stage.status === 'running', 'stage-completed': stage.status === 'completed', 'stage-failed': stage.status === 'failed' }"
          @click="selectedStage = selectedStage === stage.name ? null : stage.name"
        >
          <div class="lane-label">
            <span class="lane-icon">{{ stageIcon(stage.name) }}</span>
            <span class="lane-name">{{ stageLabel(stage.name) }}</span>
          </div>
          <div class="lane-track">
            <div
              class="lane-bar"
              :style="{
                left: stage.startPercent + '%',
                width: stage.widthPercent + '%',
              }"
            >
              <span class="bar-duration">{{ formatDuration(stage.duration_seconds) }}</span>
            </div>
            <!-- 决策标记点 -->
            <div
              v-for="d in stage.decisions"
              :key="d.id"
              class="decision-dot"
              :style="{ left: decisionPosition(d, stage) + '%' }"
              :title="`${d.decision_type}: ${d.chosen_option?.slice(0, 40)}`"
              @click.stop="selectedDecision = d"
            />
            <!-- 事件标记点 -->
            <div
              v-for="e in stage.events"
              :key="e.id"
              class="event-dot"
              :class="`event-${e.event_type}`"
              :style="{ left: eventPosition(e, stage) + '%' }"
              :title="e.content?.slice(0, 60)"
            />
          </div>
        </div>
      </div>

      <!-- 选中阶段详情 -->
      <div v-if="selectedStageData" class="stage-detail">
        <div class="detail-header">
          <span class="detail-title">{{ stageLabel(selectedStageData.name) }} 阶段详情</span>
          <el-tag size="small" :type="statusTagType(selectedStageData.status)">{{ selectedStageData.status }}</el-tag>
        </div>
        <div class="detail-stats">
          <span>决策: {{ selectedStageData.decisions.length }}</span>
          <span>产物: {{ selectedStageData.artifacts.length }}</span>
          <span>事件: {{ selectedStageData.events.length }}</span>
        </div>

        <!-- 决策列表 -->
        <div v-if="selectedStageData.decisions.length" class="detail-section">
          <div class="section-title">决策记录</div>
          <div v-for="d in selectedStageData.decisions" :key="d.id" class="detail-card decision-card" :class="{ 'card-selected': selectedDecision?.id === d.id }" @click="selectedDecision = d">
            <div class="card-header">
              <el-tag size="small" type="warning" effect="plain">{{ decisionTypeLabel(d.decision_type) }}</el-tag>
              <span v-if="d.agent_type" class="card-agent">{{ d.agent_type }}</span>
              <span class="card-time">{{ formatTime(d.timestamp) }}</span>
              <span v-if="d.confidence != null" class="card-confidence" :class="confidenceClass(d.confidence)">
                {{ (d.confidence * 100).toFixed(0) }}%
              </span>
            </div>
            <div class="card-body">{{ d.chosen_option?.slice(0, 120) }}</div>
          </div>
        </div>

        <!-- 产物列表 -->
        <div v-if="selectedStageData.artifacts.length" class="detail-section">
          <div class="section-title">执行产物</div>
          <div v-for="a in selectedStageData.artifacts" :key="a.id" class="detail-card artifact-card">
            <div class="card-header">
              <el-tag size="small" effect="plain">{{ a.artifact_type }}</el-tag>
              <span class="card-title">{{ a.title || '未命名' }}</span>
            </div>
            <div v-if="a.summary" class="card-body">{{ a.summary.slice(0, 100) }}</div>
          </div>
        </div>

        <!-- 事件列表 -->
        <div v-if="selectedStageData.events.length" class="detail-section">
          <div class="section-title">阶段事件</div>
          <div v-for="e in selectedStageData.events" :key="e.id" class="detail-card event-card">
            <div class="card-header">
              <el-tag size="small" :type="eventTypeTag(e.event_type)" effect="plain">{{ e.event_type }}</el-tag>
              <span v-if="e.agent_type" class="card-agent">{{ e.agent_type }}</span>
              <span class="card-time">{{ formatTime(e.timestamp) }}</span>
            </div>
            <div class="card-body">{{ e.content?.slice(0, 120) }}</div>
          </div>
        </div>
      </div>

      <!-- 选中决策详情弹出 -->
      <div v-if="selectedDecision" class="decision-detail-popup">
        <div class="popup-header">
          <span>决策详情</span>
          <el-button size="small" text @click="selectedDecision = null"><el-icon><Close /></el-icon></el-button>
        </div>
        <div class="popup-body">
          <div class="popup-field">
            <span class="field-label">类型</span>
            <el-tag size="small" type="warning">{{ decisionTypeLabel(selectedDecision.decision_type) }}</el-tag>
          </div>
          <div class="popup-field">
            <span class="field-label">阶段</span>
            <span>{{ stageLabel(selectedDecision.stage) }}</span>
          </div>
          <div v-if="selectedDecision.agent_type" class="popup-field">
            <span class="field-label">Agent</span>
            <span>{{ selectedDecision.agent_type }}</span>
          </div>
          <div v-if="selectedDecision.confidence != null" class="popup-field">
            <span class="field-label">置信度</span>
            <span :class="confidenceClass(selectedDecision.confidence)">{{ (selectedDecision.confidence * 100).toFixed(1) }}%</span>
          </div>
          <div class="popup-field">
            <span class="field-label">选择</span>
            <div class="field-text">{{ selectedDecision.chosen_option }}</div>
          </div>
          <div v-if="selectedDecision.reasoning" class="popup-field">
            <span class="field-label">推理</span>
            <div class="field-text">{{ selectedDecision.reasoning }}</div>
          </div>
          <div v-if="selectedDecision.alternatives?.length" class="popup-field">
            <span class="field-label">备选方案</span>
            <div v-for="(alt, i) in selectedDecision.alternatives" :key="i" class="alt-item">{{ alt }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { Clock, Refresh, Loading, Close } from '@element-plus/icons-vue'
import { fetchExecutionTimeline } from '@/api'
import type { ExecutionTimeline as TimelineData, TimelineStage, AuditDecisionRecord } from '@/types'

const props = defineProps<{ sessionId: string }>()

const loading = ref(false)
const timeline = ref<TimelineData | null>(null)
const selectedStage = ref<string | null>(null)
const selectedDecision = ref<AuditDecisionRecord | null>(null)

const STAGE_ORDER = ['analyze', 'plan', 'design', 'execute', 'test', 'review', 'deliver']

async function loadTimeline() {
  if (!props.sessionId) return
  loading.value = true
  try {
    timeline.value = await fetchExecutionTimeline(props.sessionId)
  } catch {
    timeline.value = null
  } finally {
    loading.value = false
  }
}

watch(() => props.sessionId, loadTimeline, { immediate: true })

// Normalize stages: compute percent positions for Gantt bars
const normalizedStages = computed(() => {
  if (!timeline.value?.stages?.length) return []
  const stages = timeline.value.stages
  // Find global start/end
  const starts = stages.map(s => new Date(s.start_time || 0).getTime()).filter(t => t > 0)
  const ends = stages.map(s => new Date(s.end_time || 0).getTime()).filter(t => t > 0)
  if (!starts.length) return stages.map(s => ({ ...s, startPercent: 0, widthPercent: 100 / stages.length }))

  const globalStart = Math.min(...starts)
  const globalEnd = Math.max(...ends, globalStart + 1)
  const totalMs = globalEnd - globalStart || 1

  return stages.map(s => {
    const st = s.start_time ? new Date(s.start_time).getTime() : globalStart
    const et = s.end_time ? new Date(s.end_time).getTime() : st + (s.duration_seconds * 1000)
    return {
      ...s,
      startPercent: ((st - globalStart) / totalMs) * 100,
      widthPercent: Math.max(2, ((et - st) / totalMs) * 100),
    }
  })
})

// Time axis ticks
const timeTicks = computed(() => {
  if (!timeline.value?.stages?.length) return []
  const stages = timeline.value.stages
  const starts = stages.map(s => new Date(s.start_time || 0).getTime()).filter(t => t > 0)
  const ends = stages.map(s => new Date(s.end_time || 0).getTime()).filter(t => t > 0)
  if (!starts.length) return []
  const globalStart = Math.min(...starts)
  const globalEnd = Math.max(...ends)
  const totalMs = globalEnd - globalStart || 1

  const tickCount = 5
  const ticks = []
  for (let i = 0; i <= tickCount; i++) {
    const ms = globalStart + (totalMs * i) / tickCount
    const d = new Date(ms)
    ticks.push({
      percent: (i / tickCount) * 100,
      label: `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}:${d.getSeconds().toString().padStart(2, '0')}`,
    })
  }
  return ticks
})

const selectedStageData = computed(() => {
  if (!selectedStage.value || !timeline.value?.stages) return null
  return timeline.value.stages.find(s => s.name === selectedStage.value) || null
})

function decisionPosition(d: any, stage: any): number {
  if (!stage.start_time || !stage.end_time) return 50
  const st = new Date(stage.start_time).getTime()
  const et = new Date(stage.end_time).getTime()
  const dt = new Date(d.timestamp).getTime()
  const dur = et - st || 1
  return Math.max(0, Math.min(100, ((dt - st) / dur) * 100))
}

function eventPosition(e: any, stage: any): number {
  if (!stage.start_time || !stage.end_time) return 50
  const st = new Date(stage.start_time).getTime()
  const et = new Date(stage.end_time).getTime()
  const et2 = new Date(e.timestamp).getTime()
  const dur = et - st || 1
  return Math.max(0, Math.min(100, ((et2 - st) / dur) * 100))
}

function stageIcon(name: string): string {
  const map: Record<string, string> = { analyze: ' ', plan: ' ', design: ' ', execute: ' ', test: ' ', review: ' ', deliver: ' ' }
  return map[name] || ' '
}

function stageLabel(name: string): string {
  const map: Record<string, string> = { analyze: '需求分析', plan: '任务规划', design: '架构设计', execute: '执行实现', test: '测试验证', review: '代码审查', deliver: '交付部署' }
  return map[name] || name
}

function decisionTypeLabel(type: string): string {
  const map: Record<string, string> = { task_decomposition: '任务拆解', agent_selection: 'Agent选择', code_generation: '代码生成', review_judgment: '审查判断', escalation: '升级决策' }
  return map[type] || type
}

function formatDuration(seconds: number): string {
  if (!seconds) return '0s'
  if (seconds < 60) return `${seconds.toFixed(1)}s`
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  return `${m}m ${s}s`
}

function formatTime(ts: string | null): string {
  if (!ts) return ''
  const d = new Date(ts)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function confidenceClass(c: number): string {
  if (c >= 0.8) return 'confidence-high'
  if (c >= 0.5) return 'confidence-medium'
  return 'confidence-low'
}

function statusTagType(status: string): '' | 'success' | 'warning' | 'danger' {
  if (status === 'completed') return 'success'
  if (status === 'running') return 'warning'
  if (status === 'failed') return 'danger'
  return ''
}

function eventTypeTag(type: string): '' | 'success' | 'warning' | 'danger' {
  if (type === 'error') return 'danger'
  if (type === 'warning') return 'warning'
  return ''
}
</script>

<style scoped>
.execution-timeline {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.timeline-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
}

.timeline-loading, .timeline-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 40px;
  color: #909399;
}

.timeline-body {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

/* Summary */
.timeline-summary {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}

.summary-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
}

.summary-label {
  color: #909399;
}

.summary-value {
  font-weight: 600;
  color: #303133;
}

/* Swimlane Chart */
.swimlane-chart {
  margin-bottom: 16px;
}

.time-axis {
  position: relative;
  height: 24px;
  margin-bottom: 8px;
  border-bottom: 1px solid #e4e7ed;
}

.time-label {
  position: absolute;
  transform: translateX(-50%);
  font-size: 10px;
  color: #909399;
  top: 4px;
}

.stage-lane {
  display: flex;
  align-items: center;
  margin-bottom: 6px;
  cursor: pointer;
  transition: background 0.15s;
  border-radius: 4px;
  padding: 2px 0;
}

.stage-lane:hover {
  background: #f5f7fa;
}

.lane-label {
  width: 90px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #606266;
  padding-right: 8px;
}

.lane-icon {
  font-size: 14px;
}

.lane-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.lane-track {
  flex: 1;
  position: relative;
  height: 28px;
  background: #f0f2f5;
  border-radius: 4px;
  overflow: visible;
}

.lane-bar {
  position: absolute;
  top: 2px;
  height: 24px;
  border-radius: 4px;
  background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  transition: all 0.2s;
}

.stage-completed .lane-bar {
  background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
}

.stage-active .lane-bar {
  background: linear-gradient(135deg, #e6a23c 0%, #ebb563 100%);
  animation: pulse-bar 1.5s ease-in-out infinite;
}

.stage-failed .lane-bar {
  background: linear-gradient(135deg, #f56c6c 0%, #f89898 100%);
}

@keyframes pulse-bar {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.7; }
}

.bar-duration {
  font-size: 10px;
  color: #fff;
  font-weight: 600;
  white-space: nowrap;
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
}

/* Decision/Event dots */
.decision-dot {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #e6a23c;
  border: 2px solid #fff;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
  cursor: pointer;
  z-index: 2;
  transition: transform 0.15s;
}

.decision-dot:hover {
  transform: translate(-50%, -50%) scale(1.4);
}

.event-dot {
  position: absolute;
  bottom: 2px;
  transform: translateX(-50%);
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #909399;
  z-index: 1;
}

.event-dot.event-error {
  background: #f56c6c;
}

.event-dot.event-warning {
  background: #e6a23c;
}

/* Stage Detail */
.stage-detail {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  margin-bottom: 12px;
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.detail-title {
  font-size: 14px;
  font-weight: 600;
}

.detail-stats {
  display: flex;
  gap: 16px;
  padding: 8px 12px;
  font-size: 12px;
  color: #909399;
  border-bottom: 1px solid #f0f2f5;
}

.detail-section {
  padding: 8px 12px;
}

.section-title {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 6px;
}

.detail-card {
  padding: 8px 10px;
  border: 1px solid #f0f2f5;
  border-radius: 6px;
  margin-bottom: 6px;
  cursor: pointer;
  transition: border-color 0.15s;
}

.detail-card:hover {
  border-color: #c0c4cc;
}

.detail-card.card-selected {
  border-color: #409eff;
  background: #ecf5ff;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.card-agent {
  font-size: 11px;
  color: #909399;
}

.card-time {
  font-size: 11px;
  color: #c0c4cc;
  margin-left: auto;
}

.card-confidence {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 8px;
}

.confidence-high { background: #dcfce7; color: #16a34a; }
.confidence-medium { background: #fef9c3; color: #ca8a04; }
.confidence-low { background: #fee2e2; color: #dc2626; }

.card-title {
  font-size: 13px;
  font-weight: 500;
}

.card-body {
  font-size: 12px;
  color: #606266;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
}

/* Decision Detail Popup */
.decision-detail-popup {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  margin-top: 12px;
  background: #fff;
}

.popup-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #fdf6ec;
  border-bottom: 1px solid #e4e7ed;
  font-size: 13px;
  font-weight: 600;
}

.popup-body {
  padding: 12px;
}

.popup-field {
  margin-bottom: 10px;
}

.field-label {
  font-size: 11px;
  color: #909399;
  margin-bottom: 2px;
  display: block;
}

.field-text {
  font-size: 13px;
  color: #303133;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
}

.alt-item {
  font-size: 12px;
  color: #606266;
  padding: 4px 8px;
  background: #f5f7fa;
  border-radius: 4px;
  margin-bottom: 4px;
}
</style>
