<template>
  <div class="pipeline-progress-card">
    <div class="pipeline-header">
      <div class="pipeline-info">
        <el-icon class="pipeline-icon"><Operation /></el-icon>
        <span class="pipeline-title">自主流水线</span>
        <el-tag size="small" :type="modeType" effect="dark">{{ modeName }}</el-tag>
        <el-tag size="small" :type="stageType" effect="plain">{{ currentStageLabel }}</el-tag>
        <el-tag v-if="debugMode" size="small" type="warning" effect="dark">
          <el-icon><Warning /></el-icon> 调试模式
        </el-tag>
      </div>
      <div class="pipeline-actions">
        <el-button size="small" text @click="$emit('refresh')" :loading="refreshing">
          <el-icon><Refresh /></el-icon>
        </el-button>
        <el-button v-if="!debugMode" size="small" text type="warning" @click="handleStartDebug">
          <el-icon><Promotion /></el-icon> 调试
        </el-button>
        <el-button size="small" text type="warning" @click="$emit('skip-stage')" :disabled="!canSkip">
          <el-icon><DArrowRight /></el-icon> 跳过
        </el-button>
        <el-button size="small" text type="danger" @click="$emit('abort')">
          <el-icon><Close /></el-icon> 中止
        </el-button>
      </div>
    </div>

    <!-- 调试工具栏 -->
    <div v-if="debugMode" class="debug-toolbar">
      <el-button-group size="small">
        <el-button @click="handleStep" :loading="debugLoading">
          <el-icon><CaretRight /></el-icon> 单步
        </el-button>
        <el-button @click="handleContinue" :loading="debugLoading">
          <el-icon><VideoPlay /></el-icon> 继续
        </el-button>
      </el-button-group>
      <span class="debug-pointer" v-if="variables">
        执行位置: 阶段 {{ variables.execution_pointer.stage_idx + 1 }}, 任务 {{ variables.execution_pointer.subtask_idx + 1 }}
      </span>
    </div>

    <!-- 阶段进度指示器 -->
    <div class="stage-indicator">
      <div
        v-for="(stage, index) in stages"
        :key="stage"
        class="stage-step"
        :class="{
          'stage-completed': isStageCompleted(stage),
          'stage-running': isStageRunning(stage),
          'stage-pending': isStagePending(stage),
          'stage-breakpoint': hasBreakpoint(stage),
        }"
        @click="debugMode && toggleBreakpoint(stage)"
      >
        <div class="stage-dot" :class="{ 'dot-breakpoint': hasBreakpoint(stage) }">
          <el-icon v-if="hasBreakpoint(stage)" class="breakpoint-icon"><Warning /></el-icon>
          <el-icon v-else-if="isStageCompleted(stage)"><CircleCheck /></el-icon>
          <el-icon v-else-if="isStageRunning(stage)" class="is-loading"><Loading /></el-icon>
          <el-icon v-else><Clock /></el-icon>
        </div>
        <div class="stage-name">{{ getStageLabel(stage) }}</div>
        <div v-if="index < stages.length - 1" class="stage-line" :class="{ 'line-completed': isStageCompleted(stages[index + 1]) || isStageRunning(stages[index + 1]) }"></div>
      </div>
    </div>

    <!-- 总体进度 -->
    <div class="progress-section">
      <div class="progress-label">
        <span>执行进度</span>
        <span class="progress-percentage">{{ progress }}%</span>
      </div>
      <el-progress
        :percentage="progress"
        :stroke-width="8"
        :status="progressStatus"
        :show-text="false"
      />
    </div>

    <!-- 当前阶段子任务 -->
    <div v-if="stageTasks.length > 0" class="stage-tasks">
      <div class="tasks-header">当前阶段任务</div>
      <div class="task-list">
        <div
          v-for="task in stageTasks"
          :key="task.id"
          class="task-item"
          :class="[`task-${task.status}`, { 'task-breakpoint': hasBreakpoint(task.id) }]"
          @click="debugMode && toggleBreakpoint(task.id)"
        >
          <div class="task-icon">
            <el-icon v-if="hasBreakpoint(task.id)" class="breakpoint-icon"><Warning /></el-icon>
            <el-icon v-else-if="task.status === 'completed'"><CircleCheck /></el-icon>
            <el-icon v-else-if="task.status === 'running'" class="is-loading"><Loading /></el-icon>
            <el-icon v-else-if="task.status === 'failed'"><CircleClose /></el-icon>
            <el-icon v-else-if="task.status === 'escalated'"><Warning /></el-icon>
            <el-icon v-else><Clock /></el-icon>
          </div>
          <div class="task-content">
            <div class="task-description">{{ task.description }}</div>
            <div class="task-meta">
              <el-tag size="small" type="info">{{ (task.assignedAgents || []).join(', ') }}</el-tag>
              <span v-if="task.score !== null" class="task-score">评分: {{ task.score.toFixed(1) }}</span>
              <span v-if="(task.retryCount || 0) > 0" class="task-retry">重试: {{ task.retryCount }}</span>
            </div>
          </div>
          <div class="task-status-tag">
            <el-tag size="small" :type="taskStatusType(task.status)">
              {{ taskStatusLabel(task.status) }}
            </el-tag>
          </div>
        </div>
      </div>
    </div>

    <!-- 变量检查器 -->
    <div v-if="debugMode && variables" class="variable-inspector">
      <div class="inspector-header">
        <span class="inspector-title">变量检查</span>
        <el-button size="small" text @click="loadVariables">
          <el-icon><Refresh /></el-icon>
        </el-button>
      </div>
      <div v-if="variables.current_subtask" class="inspector-section">
        <div class="inspector-label">当前子任务</div>
        <div class="inspector-kv">
          <span class="kv-key">ID</span>
          <span class="kv-val">{{ variables.current_subtask.id }}</span>
        </div>
        <div class="inspector-kv">
          <span class="kv-key">阶段</span>
          <span class="kv-val">{{ variables.current_subtask.stage }}</span>
        </div>
        <div class="inspector-kv">
          <span class="kv-key">描述</span>
          <span class="kv-val">{{ variables.current_subtask.description }}</span>
        </div>
        <div class="inspector-kv">
          <span class="kv-key">状态</span>
          <el-tag size="small" :type="taskStatusType(variables.current_subtask.status)">{{ variables.current_subtask.status }}</el-tag>
        </div>
        <div v-if="variables.current_subtask.score !== null" class="inspector-kv">
          <span class="kv-key">评分</span>
          <span class="kv-val">{{ variables.current_subtask.score?.toFixed(1) }}</span>
        </div>
        <div v-if="variables.current_subtask.artifacts?.length" class="inspector-kv">
          <span class="kv-key">产物</span>
          <span class="kv-val">{{ variables.current_subtask.artifacts.length }} 项</span>
        </div>
      </div>
      <div v-else class="inspector-empty">无活跃子任务</div>
      <div v-if="variables.breakpoints?.length" class="inspector-section">
        <div class="inspector-label">断点列表</div>
        <div v-for="bp in variables.breakpoints" :key="bp" class="breakpoint-tag">
          <el-tag size="small" closable @close="toggleBreakpoint(bp)">{{ bp }}</el-tag>
        </div>
      </div>
    </div>

    <!-- 状态信息 -->
    <div class="pipeline-footer">
      <span class="pipeline-status" :class="`status-${pipeline.status}`">
        {{ statusLabel }}
      </span>
      <div class="footer-actions">
        <span class="pipeline-score" v-if="pipeline.totalScore > 0">
          总评分: {{ pipeline.totalScore.toFixed(1) }}
        </span>
        <el-button size="small" text type="primary" @click="$emit('open-audit')">
          <el-icon><Clock /></el-icon> 审计
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  Operation, Refresh, DArrowRight, Close, CircleCheck, CircleClose,
  Clock, Loading, Warning, Promotion, CaretRight, VideoPlay,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { PipelineState, SubTask, PipelineStage } from '@/types'
import {
  debugStartPipeline,
  setPipelineBreakpoint,
  stepPipeline,
  continuePipeline,
  getPipelineVariables,
  type PipelineVariablesResponse,
} from '@/api'

const props = defineProps<{
  pipeline: PipelineState
  stageTasks: SubTask[]
  progress: number
}>()

const emit = defineEmits<{
  abort: []
  'skip-stage': []
  refresh: []
  'open-audit': []
}>()

const refreshing = ref(false)
const debugMode = ref(false)
const debugLoading = ref(false)
const variables = ref<PipelineVariablesResponse | null>(null)
const breakpoints = ref<Set<string>>(new Set())

const stageLabels: Record<PipelineStage, string> = {
  analyze: '需求分析',
  plan: '任务规划',
  design: '架构设计',
  execute: '执行实现',
  test: '测试验证',
  review: '代码审查',
  deliver: '交付部署',
}

const stages = computed(() => {
  const modeStages: Record<string, PipelineStage[]> = {
    flash: ['execute'],
    standard: ['analyze', 'plan', 'execute', 'review'],
    enterprise: ['analyze', 'plan', 'design', 'execute', 'test', 'review'],
  }
  return modeStages[props.pipeline.mode] || modeStages.standard
})

const currentStageLabel = computed(() => {
  return stageLabels[props.pipeline.stage] || props.pipeline.stage
})

const modeName = computed(() => {
  const names: Record<string, string> = {
    flash: '快速修复',
    standard: '标准开发',
    enterprise: '企业关键',
  }
  return names[props.pipeline.mode] || props.pipeline.mode
})

const modeType = computed(() => {
  const types: Record<string, string> = {
    flash: 'success',
    standard: 'primary',
    enterprise: 'warning',
  }
  return types[props.pipeline.mode] || 'info'
})

const stageType = computed(() => {
  const types: Record<string, string> = {
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    paused: 'info',
    awaiting_review: 'warning',
  }
  return types[props.pipeline.status] || 'info'
})

const progressStatus = computed(() => {
  if (props.pipeline.status === 'failed') return 'exception'
  if (props.pipeline.status === 'completed') return 'success'
  return undefined
})

const statusLabel = computed(() => {
  const labels: Record<string, string> = {
    running: '执行中',
    paused: '已暂停',
    completed: '已完成',
    failed: '已失败',
    awaiting_review: '等待人工确认',
  }
  return labels[props.pipeline.status] || props.pipeline.status
})

const canSkip = computed(() => {
  return props.pipeline.status === 'running'
})

function getStageLabel(stage: string): string {
  return stageLabels[stage as PipelineStage] || stage
}

function isStageCompleted(stage: string): boolean {
  const currentIndex = stages.value.indexOf(props.pipeline.stage)
  const stageIndex = stages.value.indexOf(stage as PipelineStage)
  if (stageIndex < 0) return false
  if (stageIndex > currentIndex) return false

  const completedTasks = props.pipeline.subTasks.filter(
    st => st.stage === stage && (st.status === 'completed' || st.status === 'failed')
  )
  const stageTasksList = props.pipeline.subTasks.filter(st => st.stage === stage)
  return stageTasksList.length > 0 && completedTasks.length === stageTasksList.length
}

function isStageRunning(stage: string): boolean {
  return props.pipeline.stage === stage && props.pipeline.status === 'running'
}

function isStagePending(stage: string): boolean {
  const currentIndex = stages.value.indexOf(props.pipeline.stage)
  const stageIndex = stages.value.indexOf(stage as PipelineStage)
  return stageIndex > currentIndex
}

function taskStatusType(status: string): string {
  const map: Record<string, string> = {
    pending: 'info',
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    escalated: 'warning',
  }
  return map[status] || 'info'
}

function taskStatusLabel(status: string): string {
  const map: Record<string, string> = {
    pending: '等待中',
    running: '进行中',
    completed: '已完成',
    failed: '失败',
    escalated: '需人工确认',
  }
  return map[status] || status
}

// ========== Debug functions ==========

function hasBreakpoint(target: string): boolean {
  return breakpoints.value.has(target)
}

async function toggleBreakpoint(target: string) {
  const action = hasBreakpoint(target) ? 'remove' : 'set'
  try {
    const res = await setPipelineBreakpoint(props.pipeline.id, target, action)
    if (action === 'set') {
      breakpoints.value.add(target)
    } else {
      breakpoints.value.delete(target)
    }
    breakpoints.value = new Set(breakpoints.value)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '断点操作失败')
  }
}

async function handleStartDebug() {
  try {
    debugLoading.value = true
    await debugStartPipeline(props.pipeline.id)
    debugMode.value = true
    await loadVariables()
    ElMessage.success('已进入调试模式')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '启动调试失败')
  } finally {
    debugLoading.value = false
  }
}

async function handleStep() {
  try {
    debugLoading.value = true
    const res = await stepPipeline(props.pipeline.id)
    if (res.executed_subtask_id) {
      ElMessage.success(`已执行: ${res.executed_subtask_id.slice(0, 8)}`)
    } else {
      ElMessage.info('无更多任务可执行')
    }
    await loadVariables()
    emit('refresh')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '单步执行失败')
  } finally {
    debugLoading.value = false
  }
}

async function handleContinue() {
  try {
    debugLoading.value = true
    const res = await continuePipeline(props.pipeline.id)
    if (res.stopped_at) {
      ElMessage.warning(`命中断点: ${res.stopped_at}`)
    } else if (res.status === 'completed') {
      ElMessage.success('流水线已完成')
    } else {
      ElMessage.info(`执行了 ${res.executed_subtask_ids.length} 个任务`)
    }
    await loadVariables()
    emit('refresh')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '继续执行失败')
  } finally {
    debugLoading.value = false
  }
}

async function loadVariables() {
  try {
    variables.value = await getPipelineVariables(props.pipeline.id)
    breakpoints.value = new Set(variables.value.breakpoints || [])
    if (variables.value.debug_mode) {
      debugMode.value = true
    }
  } catch {
    // silently fail
  }
}

// Auto-detect debug mode on mount
watch(() => props.pipeline.id, () => {
  if (props.pipeline.status === 'paused') {
    loadVariables()
  }
}, { immediate: true })
</script>

<style scoped>
.pipeline-progress-card {
  margin: 8px 16px;
  padding: 16px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  max-width: 600px;
}

.pipeline-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.pipeline-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pipeline-icon {
  font-size: 18px;
  color: #409eff;
}

.pipeline-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.pipeline-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

/* Debug Toolbar */
.debug-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  margin-bottom: 12px;
  background: #fdf6ec;
  border: 1px solid #f5dab1;
  border-radius: 8px;
}

.debug-pointer {
  font-size: 12px;
  color: #909399;
}

/* 阶段指示器 */
.stage-indicator {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  padding: 0 8px;
}

.stage-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  position: relative;
  flex: 1;
}

.stage-step.stage-breakpoint {
  cursor: pointer;
}

.stage-dot {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;
  border: 2px solid #dcdfe6;
  color: #909399;
  transition: all 0.3s;
  position: relative;
}

.dot-breakpoint {
  border-color: #f56c6c !important;
  background: #fef0f0 !important;
}

.breakpoint-icon {
  color: #f56c6c !important;
  font-size: 16px;
}

.stage-completed .stage-dot {
  background: #f0f9eb;
  border-color: #67c23a;
  color: #67c23a;
}

.stage-running .stage-dot {
  background: #fdf6ec;
  border-color: #e6a23c;
  color: #e6a23c;
}

.stage-name {
  margin-top: 6px;
  font-size: 11px;
  color: #909399;
  text-align: center;
}

.stage-completed .stage-name {
  color: #67c23a;
}

.stage-running .stage-name {
  color: #e6a23c;
  font-weight: 600;
}

.stage-line {
  position: absolute;
  top: 14px;
  left: calc(50% + 16px);
  width: calc(100% - 32px);
  height: 2px;
  background: #dcdfe6;
}

.line-completed {
  background: #67c23a;
}

/* 进度条 */
.progress-section {
  margin-bottom: 16px;
}

.progress-label {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #606266;
  margin-bottom: 6px;
}

.progress-percentage {
  font-weight: 600;
  color: #409eff;
}

/* 子任务列表 */
.stage-tasks {
  margin-bottom: 12px;
}

.tasks-header {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.task-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #fafbfc;
  border: 1px solid #f0f0f0;
}

.task-pending {
  opacity: 0.7;
}

.task-running {
  background: #fef6ec;
  border-color: #f5dab1;
}

.task-completed {
  background: #f0f9eb;
  border-color: #c2e7b0;
}

.task-failed {
  background: #fef0f0;
  border-color: #fbc4c4;
}

.task-escalated {
  background: #fef9ec;
  border-color: #f6d860;
}

.task-breakpoint {
  border-left: 3px solid #f56c6c !important;
}

.task-icon {
  font-size: 16px;
  color: #909399;
  flex-shrink: 0;
  margin-top: 2px;
}

.task-completed .task-icon { color: #67c23a; }
.task-running .task-icon { color: #e6a23c; }
.task-failed .task-icon { color: #f56c6c; }
.task-escalated .task-icon { color: #e6a23c; }

.task-content {
  flex: 1;
  min-width: 0;
}

.task-description {
  font-size: 13px;
  color: #303133;
  margin-bottom: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.task-score {
  font-size: 11px;
  color: #67c23a;
}

.task-retry {
  font-size: 11px;
  color: #e6a23c;
}

.task-status-tag {
  flex-shrink: 0;
}

/* Variable Inspector */
.variable-inspector {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  margin-bottom: 12px;
  overflow: hidden;
}

.inspector-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.inspector-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.inspector-section {
  padding: 8px 12px;
  border-bottom: 1px solid #f0f2f5;
}

.inspector-section:last-child {
  border-bottom: none;
}

.inspector-label {
  font-size: 11px;
  color: #909399;
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.inspector-kv {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 3px 0;
  font-size: 12px;
}

.kv-key {
  color: #909399;
  min-width: 48px;
  flex-shrink: 0;
}

.kv-val {
  color: #303133;
  word-break: break-all;
}

.inspector-empty {
  padding: 12px;
  text-align: center;
  font-size: 12px;
  color: #c0c4cc;
}

.breakpoint-tag {
  display: inline-block;
  margin: 2px 4px 2px 0;
}

/* 底部状态 */
.pipeline-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 8px;
  border-top: 1px solid #f0f0f0;
}

.footer-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.pipeline-status {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
}

.status-running {
  color: #e6a23c;
  background: #fdf6ec;
}

.status-completed {
  color: #67c23a;
  background: #f0f9eb;
}

.status-failed {
  color: #f56c6c;
  background: #fef0f0;
}

.status-awaiting_review {
  color: #e6a23c;
  background: #fef9ec;
}

.pipeline-score {
  font-size: 12px;
  color: #67c23a;
  font-weight: 500;
}
</style>
