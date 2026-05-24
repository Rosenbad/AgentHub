<template>
  <div class="negotiation-panel">
    <div class="panel-header">
      <el-icon><ChatDotRound /></el-icon>
      <span>多 Agent 协商</span>
      <el-tag v-if="selectedTaskType" size="small" type="info" closable @close="selectedTaskType = null" class="header-tag">
        {{ taskTypeLabels[selectedTaskType] || selectedTaskType }}
      </el-tag>
    </div>

    <!-- 任务类型选择 -->
    <div class="task-type-bar">
      <div
        v-for="(agents, type) in presets"
        :key="type"
        class="task-type-chip"
        :class="{ active: selectedTaskType === type }"
        @click="handleTaskTypeSelect(type as string)"
      >
        <span class="chip-label">{{ taskTypeLabels[type as string] || type }}</span>
      </div>
    </div>

    <!-- 配置区：可滚动 -->
    <div class="config-scroll">
      <div class="config-body">
        <el-form label-position="top" size="small">
          <el-form-item label="任务描述">
            <el-input
              v-model="taskInput"
              type="textarea"
              :rows="2"
              placeholder="输入需要多个 Agent 协商完成的任务..."
              resize="none"
            />
          </el-form-item>

          <div class="config-row">
            <el-form-item label="参与 Agent" class="flex-1">
              <el-select v-model="selectedAgents" multiple placeholder="选择 Agent" style="width: 100%">
                <el-option v-for="agent in availableAgents" :key="agent" :label="agent" :value="agent" />
              </el-select>
            </el-form-item>
          </div>

          <div class="config-row">
            <el-form-item label="协商策略" class="flex-1">
              <el-select v-model="strategy" style="width: 100%">
                <el-option label="N选1最优" value="best_of_n" />
                <el-option label="方案融合" value="merge" />
                <el-option label="多轮辩论" value="debate" />
                <el-option label="链式调用" value="chain" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="strategy === 'debate'" label="轮次" class="rounds-field">
              <el-input-number v-model="maxRounds" :min="1" :max="5" size="small" />
            </el-form-item>
          </div>
        </el-form>

        <el-button
          type="primary"
          @click="handleNegotiate"
          :loading="negotiating"
          :disabled="!canStart"
          class="start-btn"
        >
          开始协商
        </el-button>
      </div>
    </div>

    <!-- 实时流程区：协商中显示 -->
    <div class="progress-area" v-if="negotiating || progressEvents.length > 0">
      <div class="progress-header">
        <el-icon v-if="negotiating" class="is-loading"><Loading /></el-icon>
        <el-icon v-else><CircleCheck /></el-icon>
        <span>{{ negotiating ? '协商进行中...' : '协商完成' }}</span>
        <span class="progress-step" v-if="currentStep">{{ currentStep }}</span>
      </div>

      <div class="progress-scroll" ref="progressContainer">
        <!-- 时间轴样式进度 -->
        <div class="timeline">
          <div
            v-for="(event, idx) in progressEvents"
            :key="idx"
            class="timeline-item"
            :class="`timeline-${event.event}`"
          >
            <div class="timeline-dot"></div>
            <div class="timeline-content">
              <div class="timeline-label">{{ eventLabel(event) }}</div>
              <div class="timeline-message" v-if="event.data?.message">{{ event.data.message }}</div>
              <div class="timeline-detail" v-if="event.event === 'agent_done'">
                输出 {{ event.data.output_length }} 字符
              </div>
              <div class="timeline-score" v-if="event.event === 'scored'">
                <span class="score-badge" :class="scoreClass(event.data.score)">{{ event.data.score?.toFixed(1) }}</span>
                <span v-if="event.data.reasoning" class="score-reason">{{ event.data.reasoning }}</span>
              </div>
            </div>
            <span class="timeline-time">{{ formatEventTime(event.time) }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 结果区：占满剩余空间 -->
    <div class="result-area" v-if="result">
      <div class="result-header">
        <el-tag :type="strategyTagType" effect="dark" size="small">{{ strategyLabel }}</el-tag>
        <span class="result-stats">
          {{ result.proposals.length }} 个方案 | {{ result.duration_ms.toFixed(0) }}ms
        </span>
      </div>

      <div class="result-scroll">
        <!-- 各方案对比 -->
        <div
          v-for="proposal in result.proposals"
          :key="proposal.id"
          class="proposal-card"
          :class="{ 'proposal-winner': result.winner?.id === proposal.id }"
        >
          <div class="proposal-header">
            <span class="proposal-agent">{{ proposal.agent_type }}</span>
            <span class="proposal-score" :class="scoreClass(proposal.score)">
              {{ proposal.score.toFixed(1) }}
            </span>
            <el-tag v-if="result.winner?.id === proposal.id" size="small" type="success" effect="dark">最优</el-tag>
          </div>
          <div class="proposal-output">{{ proposal.output.slice(0, 200) }}{{ proposal.output.length > 200 ? '...' : '' }}</div>
          <div v-if="proposal.score_details?.reasoning" class="proposal-reasoning">
            {{ proposal.score_details.reasoning }}
          </div>
        </div>

        <!-- 融合结果 -->
        <div v-if="result.merged_output && strategy === 'merge'" class="merged-output">
          <div class="section-title">融合方案</div>
          <div class="merged-content">{{ result.merged_output }}</div>
        </div>

        <!-- 冲突检测 -->
        <div v-if="result.conflict_files.length > 0" class="conflict-section">
          <div class="section-title conflict-title">
            <el-icon><Warning /></el-icon> 检测到文件冲突
          </div>
          <div v-for="conflict in result.conflict_files" :key="conflict.file_path" class="conflict-item">
            <span class="conflict-file">{{ conflict.file_path }}</span>
            <span class="conflict-agents">冲突 Agent: {{ conflict.agents.join(', ') }}</span>
            <span class="conflict-desc">{{ conflict.description }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!negotiating" class="empty-state">
      <el-icon :size="32" color="#c0c4cc"><ChatDotRound /></el-icon>
      <p>选择任务类型，输入需求，开始多 Agent 协商</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { ChatDotRound, Warning, Loading, CircleCheck } from '@element-plus/icons-vue'
import { fetchAgents, fetchNegotiationPresets } from '@/api'
import { useWorkPanelStore } from '@/stores/workPanel'
import type { NegotiationResult, NegotiationStrategy } from '@/types'

interface ProgressEvent {
  event: string
  data: any
  time: number
}

const panel = useWorkPanelStore()

const taskInput = ref('')
const selectedAgents = ref<string[]>([])
const selectedTaskType = ref<string | null>(null)
const strategy = ref<NegotiationStrategy>('best_of_n')
const maxRounds = ref(2)
const negotiating = ref(false)
const result = ref<NegotiationResult | null>(null)
const availableAgents = ref<string[]>([])
const presets = ref<Record<string, string[]>>({})
const progressEvents = ref<ProgressEvent[]>([])
const currentStep = ref('')
const progressContainer = ref<HTMLElement | null>(null)

const taskTypeLabels: Record<string, string> = {
  frontend: '前端',
  backend: '后端',
  fullstack: '全栈',
  research: '调研',
  content: '内容',
  data: '数据',
  translate: '翻译',
  deploy: '部署',
}

const canStart = computed(() => {
  return taskInput.value.trim() && selectedAgents.value.length >= 2
})

const strategyLabel = computed(() => {
  const labels: Record<string, string> = {
    best_of_n: 'N选1最优',
    merge: '方案融合',
    debate: '多轮辩论',
    chain: '链式调用',
  }
  return labels[strategy.value] || strategy.value
})

const strategyTagType = computed(() => {
  const types: Record<string, string> = {
    best_of_n: 'primary',
    merge: 'success',
    debate: 'warning',
    chain: 'info',
  }
  return types[strategy.value] || ''
})

function scoreClass(score: number): string {
  if (score >= 8) return 'score-high'
  if (score >= 6) return 'score-medium'
  return 'score-low'
}

function eventLabel(event: ProgressEvent): string {
  const labels: Record<string, string> = {
    start: '开始',
    phase: '阶段',
    agent_start: 'Agent',
    agent_done: 'Agent',
    agent_error: 'Agent',
    agent_content: '输出',
    scored: '评分',
    winner: '择优',
    merged: '融合',
    merge_error: '融合',
    conflicts: '冲突',
    debate_round: '辩论',
    debate_agent: '辩论',
    debate_response: '回应',
    chain_step: '链式',
    complete: '完成',
    error: '错误',
  }
  return labels[event.event] || event.event
}

function formatEventTime(time: number): string {
  return new Date(time).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function scrollToBottom() {
  nextTick(() => {
    if (progressContainer.value) {
      progressContainer.value.scrollTop = progressContainer.value.scrollHeight
    }
  })
}

async function handleNegotiate() {
  if (!canStart.value) return

  negotiating.value = true
  result.value = null
  progressEvents.value = []
  currentStep.value = ''

  // 同步到 store，让右侧预览面板可以显示
  panel.startNegotiation()
  panel.switchTab('negotiation')

  try {
    // 使用 SSE 流式接口
    const response = await fetch('/api/negotiation/negotiate/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task: taskInput.value,
        agent_types: selectedAgents.value,
        task_type: selectedTaskType.value,
        strategy: strategy.value,
        max_rounds: maxRounds.value,
      }),
    })

    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || '协商失败')
    }

    const reader = response.body?.getReader()
    if (!reader) throw new Error('无法读取流')

    const decoder = new TextDecoder()
    let buffer = ''
    let currentEventType = ''
    let currentDataLines: string[] = []
    let chunkIdx = 0

    function flushEvent() {
      if (currentEventType && currentDataLines.length > 0) {
        const rawData = currentDataLines.join('\n')
        try {
          const data = JSON.parse(rawData)
          const event: ProgressEvent = {
            event: currentEventType || data.event || 'unknown',
            data,
            time: Date.now(),
          }

          // 调试：记录所有事件
          if (event.event !== 'agent_content' && event.event !== 'heartbeat') {
            console.log('[SSE Event]', event.event, event.data?.agent_type, event.data?.round)
          }

          progressEvents.value.push(event)
          currentStep.value = data.message || ''
          scrollToBottom()

          panel.pushNegotiationEvent(event)

          if (event.event === 'complete') {
            result.value = data as NegotiationResult
            panel.finishNegotiation(data)
          }
        } catch (e) {
          console.warn('[SSE] JSON parse error for event:', currentEventType, rawData.slice(0, 100))
        }
      }
      currentEventType = ''
      currentDataLines = []
    }

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      chunkIdx++
      const decoded = decoder.decode(value, { stream: true })
      buffer += decoded

      // 按 \n\n 分割 SSE 事件块（SSE 规范）
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''

      for (const part of parts) {
        // 解析一个完整的 SSE 事件块
        for (const line of part.split('\n')) {
          if (line.startsWith('event: ')) {
            currentEventType = line.slice(7).trim()
          } else if (line.startsWith('data: ')) {
            currentDataLines.push(line.slice(6))
          } else if (line.startsWith('data:') && line.length > 5) {
            currentDataLines.push(line.slice(5))
          }
        }
        flushEvent()
      }
    }
    // 处理 buffer 中残留的最后一个事件
    if (buffer.trim()) {
      for (const line of buffer.split('\n')) {
        if (line.startsWith('event: ')) {
          currentEventType = line.slice(7).trim()
        } else if (line.startsWith('data: ')) {
          currentDataLines.push(line.slice(6))
        }
      }
      flushEvent()
    }

    if (!result.value) {
      const completeEvent = progressEvents.value.find(e => e.event === 'complete')
      if (completeEvent) {
        result.value = completeEvent.data as NegotiationResult
        panel.finishNegotiation(completeEvent.data)
      }
    }

    ElMessage.success('协商完成')
  } catch (e: any) {
    ElMessage.error(e.message || '协商失败')
    progressEvents.value.push({
      event: 'error',
      data: { message: e.message },
      time: Date.now(),
    })
    panel.failNegotiation(e.message || '协商失败')
  } finally {
    negotiating.value = false
  }
}

function handleTaskTypeSelect(type: string) {
  if (selectedTaskType.value === type) {
    selectedTaskType.value = null
    return
  }
  selectedTaskType.value = type
  const agents = presets.value[type]
  if (agents) {
    selectedAgents.value = [...agents]
  }
}

onMounted(async () => {
  try {
    const agents = await fetchAgents()
    availableAgents.value = Object.keys(agents).filter(k => k !== 'orchestrator')
  } catch {
    availableAgents.value = ['llm', 'code', 'frontend', 'backend', 'devops', 'test']
  }

  try {
    presets.value = await fetchNegotiationPresets()
  } catch {
    presets.value = {
      frontend: ['code', 'llm'],
      backend: ['code', 'llm'],
      fullstack: ['code', 'llm', 'research'],
      research: ['research', 'llm', 'summarizer'],
      content: ['contentwriter', 'llm', 'translator'],
      data: ['dataanalysis', 'llm'],
      translate: ['translator', 'llm'],
      deploy: ['deploy', 'code'],
    }
  }
})
</script>

<style scoped>
.negotiation-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

/* ── 顶部标题栏 ── */
.panel-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid #e4e7ed;
  font-size: 13px;
  font-weight: 600;
  flex-shrink: 0;
}

.header-tag { margin-left: auto; }

/* ── 任务类型选择条 ── */
.task-type-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 14px;
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
}

.task-type-chip {
  padding: 5px 12px;
  border: 1px solid #dcdfe6;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.15s;
  background: #fff;
  font-size: 12px;
}

.task-type-chip:hover {
  border-color: #409eff;
  color: #409eff;
}

.task-type-chip.active {
  border-color: #409eff;
  background: #ecf5ff;
  color: #409eff;
  font-weight: 600;
}

.chip-label {
  white-space: nowrap;
}

/* ── 配置区（可滚动） ── */
.config-scroll {
  overflow-y: auto;
  flex-shrink: 0;
  max-height: 280px;
}

.config-body {
  padding: 12px 14px;
}

.config-row {
  display: flex;
  gap: 12px;
}

.config-row .flex-1 {
  flex: 1;
}

.rounds-field {
  width: 80px;
}

.start-btn {
  width: 100%;
  margin-top: 4px;
}

/* ── 实时流程区 ── */
.progress-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-top: 1px solid #e4e7ed;
}

.progress-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.progress-header .is-loading {
  color: #409eff;
  animation: rotating 2s linear infinite;
}

@keyframes rotating {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.progress-step {
  margin-left: auto;
  font-size: 11px;
  color: #909399;
  font-weight: 400;
}

.progress-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 12px 14px;
}

/* 时间轴样式 */
.timeline {
  position: relative;
  padding-left: 20px;
}

.timeline::before {
  content: '';
  position: absolute;
  left: 6px;
  top: 0;
  bottom: 0;
  width: 2px;
  background: #e4e7ed;
}

.timeline-item {
  position: relative;
  padding-bottom: 12px;
  padding-left: 12px;
}

.timeline-dot {
  position: absolute;
  left: -17px;
  top: 4px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #dcdfe6;
  border: 2px solid #fff;
}

.timeline-item.timeline-start .timeline-dot { background: #409eff; }
.timeline-item.timeline-agent_start .timeline-dot { background: #e6a23c; animation: pulse 1.5s infinite; }
.timeline-item.timeline-agent_done .timeline-dot { background: #67c23a; }
.timeline-item.timeline-agent_error .timeline-dot { background: #f56c6c; }
.timeline-item.timeline-agent_content .timeline-dot { background: #67c23a; }
.timeline-item.timeline-scored .timeline-dot { background: #9b59b6; }
.timeline-item.timeline-winner .timeline-dot { background: #27ae60; }
.timeline-item.timeline-merged .timeline-dot { background: #27ae60; }
.timeline-item.timeline-complete .timeline-dot { background: #67c23a; width: 12px; height: 12px; left: -18px; }
.timeline-item.timeline-error .timeline-dot { background: #f56c6c; }
.timeline-item.timeline-phase .timeline-dot { background: #909399; }
.timeline-item.timeline-debate_round .timeline-dot { background: #e6a23c; }
.timeline-item.timeline-debate_agent .timeline-dot { background: #e6a23c; animation: pulse 1.5s infinite; }
.timeline-item.timeline-debate_response .timeline-dot { background: #9b59b6; }
.timeline-item.timeline-chain_step .timeline-dot { background: #409eff; }
.timeline-item.timeline-conflicts .timeline-dot { background: #f56c6c; }

@keyframes pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(230, 162, 60, 0.4); }
  50% { box-shadow: 0 0 0 4px rgba(230, 162, 60, 0); }
}

.timeline-content {
  flex: 1;
}

.timeline-label {
  font-size: 11px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 2px;
}

.timeline-message {
  font-size: 12px;
  color: #303133;
  line-height: 1.4;
}

.timeline-detail {
  font-size: 11px;
  color: #909399;
  margin-top: 2px;
}

.timeline-score {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

.score-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 8px;
}

.score-reason {
  font-size: 10px;
  color: #909399;
  font-style: italic;
}

.timeline-time {
  font-size: 10px;
  color: #c0c4cc;
  position: absolute;
  right: 0;
  top: 4px;
}

/* ── 结果区 ── */
.result-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-top: 1px solid #e4e7ed;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
}

.result-stats {
  font-size: 11px;
  color: #909399;
}

.result-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 12px 14px;
}

/* ── 方案卡片 ── */
.proposal-card {
  padding: 10px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  margin-bottom: 8px;
}

.proposal-card.proposal-winner {
  border-color: #67c23a;
  background: #f0f9eb;
}

.proposal-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.proposal-agent {
  font-weight: 600;
  font-size: 12px;
  color: #303133;
}

.proposal-score {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 8px;
}

.score-high { background: #dcfce7; color: #16a34a; }
.score-medium { background: #fef9c3; color: #ca8a04; }
.score-low { background: #fee2e2; color: #dc2626; }

.proposal-output {
  font-size: 11px;
  color: #606266;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
}

.proposal-reasoning {
  margin-top: 6px;
  font-size: 10px;
  color: #909399;
  font-style: italic;
}

/* ── 融合 & 冲突 ── */
.section-title {
  font-size: 12px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}

.merged-content {
  padding: 10px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 11px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
}

.conflict-section { margin-top: 12px; }
.conflict-title { color: #f56c6c; display: flex; align-items: center; gap: 4px; }

.conflict-item {
  padding: 6px 10px;
  background: #fef0f0;
  border: 1px solid #fbc4c4;
  border-radius: 4px;
  margin-bottom: 6px;
  font-size: 11px;
}

.conflict-file { font-weight: 600; color: #303133; display: block; }
.conflict-agents { color: #909399; display: block; margin-top: 2px; }
.conflict-desc { color: #606266; display: block; margin-top: 2px; }

/* ── 空状态 ── */
.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #c0c4cc;
}

.empty-state p {
  font-size: 12px;
  margin: 0;
}
</style>
