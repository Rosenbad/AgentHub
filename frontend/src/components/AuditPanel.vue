<template>
  <div class="audit-panel">
    <div class="panel-header">
      <div class="header-title">
        <el-icon><Document /></el-icon>
        <span>决策历史与回放</span>
      </div>
      <el-button size="small" text @click="$emit('close')">
        <el-icon><Close /></el-icon>
      </el-button>
    </div>

    <el-tabs v-model="activeTab" class="audit-tabs">
      <!-- Tab 1: 决策历史 -->
      <el-tab-pane name="decisions">
        <template #label>
          <span class="tab-label">
            <el-icon><List /></el-icon>
            <span>决策历史</span>
          </span>
        </template>

        <div class="tab-content">
          <!-- 筛选器 -->
          <div class="filter-bar">
            <el-select v-model="filterStage" placeholder="阶段筛选" size="small" clearable style="width: 120px">
              <el-option label="全部阶段" value="" />
              <el-option label="需求分析" value="analyze" />
              <el-option label="任务规划" value="plan" />
              <el-option label="架构设计" value="design" />
              <el-option label="执行实现" value="execute" />
              <el-option label="测试验证" value="test" />
              <el-option label="代码审查" value="review" />
              <el-option label="交付部署" value="deliver" />
            </el-select>
            <el-select v-model="filterType" placeholder="类型筛选" size="small" clearable style="width: 140px">
              <el-option label="全部类型" value="" />
              <el-option label="任务拆解" value="task_decomposition" />
              <el-option label="Agent选择" value="agent_selection" />
              <el-option label="代码生成" value="code_generation" />
              <el-option label="审查判断" value="review_judgment" />
              <el-option label="升级决策" value="escalation" />
            </el-select>
            <el-input
              v-model="searchKeyword"
              placeholder="搜索决策内容"
              size="small"
              clearable
              style="width: 180px"
            />
            <span class="decision-count">{{ filteredDecisions.length }} 条决策</span>
          </div>

          <!-- 决策时间线 -->
          <div v-if="loading" class="loading-state">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>加载中...</span>
          </div>

          <div v-else-if="decisions.length === 0" class="empty-state">
            <el-icon class="empty-icon"><Document /></el-icon>
            <p>暂无决策记录</p>
            <p class="empty-hint">Agent 在执行过程中产生的决策将显示在这里</p>
          </div>

          <div v-else class="decision-timeline">
            <div
              v-for="decision in filteredDecisions"
              :key="decision.id"
              class="decision-card"
              :class="{ 'decision-expanded': expandedId === decision.id }"
            >
              <div class="decision-header" @click="toggleExpand(decision.id)">
                <div class="decision-left">
                  <div class="decision-avatar" :style="{ background: agentColor(decision.agent_type) }">
                    {{ (decision.agent_type || 'A')[0].toUpperCase() }}
                  </div>
                  <div class="decision-info">
                    <div class="decision-meta">
                      <el-tag size="small" :type="decisionTypeTag(decision.decision_type)" effect="plain">
                        {{ decisionTypeLabel(decision.decision_type) }}
                      </el-tag>
                      <el-tag size="small" type="info">{{ stageLabel(decision.stage) }}</el-tag>
                      <span class="decision-time">{{ formatTime(decision.timestamp) }}</span>
                    </div>
                    <div class="decision-summary">{{ decision.chosen_option.slice(0, 80) }}{{ decision.chosen_option.length > 80 ? '...' : '' }}</div>
                  </div>
                </div>
                <div class="decision-right">
                  <div v-if="decision.confidence !== null" class="confidence-badge" :class="confidenceClass(decision.confidence)">
                    {{ (decision.confidence * 100).toFixed(0) }}%
                  </div>
                  <el-icon class="expand-icon" :class="{ rotated: expandedId === decision.id }">
                    <ArrowDown />
                  </el-icon>
                </div>
              </div>

              <el-collapse-transition>
                <div v-show="expandedId === decision.id" class="decision-detail">
                  <div class="detail-section">
                    <div class="section-label">触发输入</div>
                    <div class="section-content trigger-input">{{ decision.trigger_input }}</div>
                  </div>

                  <div class="detail-section">
                    <div class="section-label">推理过程</div>
                    <div class="section-content reasoning">{{ decision.reasoning }}</div>
                  </div>

                  <div v-if="decision.alternatives && decision.alternatives.length > 0" class="detail-section">
                    <div class="section-label">备选方案</div>
                    <div class="alternatives-list">
                      <div
                        v-for="(alt, idx) in decision.alternatives"
                        :key="idx"
                        class="alternative-item"
                        :class="{ 'alternative-chosen': alt === decision.chosen_option }"
                      >
                        <el-icon v-if="alt === decision.chosen_option"><CircleCheck /></el-icon>
                        <el-icon v-else><Close /></el-icon>
                        <span>{{ alt }}</span>
                      </div>
                    </div>
                  </div>

                  <div v-if="decision.evidence && decision.evidence.length > 0" class="detail-section">
                    <div class="section-label">决策证据</div>
                    <div class="evidence-list">
                      <el-tag v-for="(ev, idx) in decision.evidence" :key="idx" size="small" class="evidence-tag">
                        {{ ev }}
                      </el-tag>
                    </div>
                  </div>

                  <div v-if="decision.rules_applied && decision.rules_applied.length > 0" class="detail-section">
                    <div class="section-label">应用规则</div>
                    <div class="rules-list">
                      <code v-for="(rule, idx) in decision.rules_applied" :key="idx" class="rule-code">
                        {{ rule }}
                      </code>
                    </div>
                  </div>

                  <div v-if="decision.artifacts && decision.artifacts.length > 0" class="detail-section">
                    <div class="section-label">关联产物</div>
                    <div class="artifacts-list">
                      <div
                        v-for="artifact in decision.artifacts"
                        :key="artifact.id"
                        class="artifact-item"
                      >
                        <el-icon><Document /></el-icon>
                        <span class="artifact-name">{{ artifact.title || artifact.artifact_type }}</span>
                        <el-tag size="small" :type="artifact.reviewed ? (artifact.approved ? 'success' : 'danger') : 'info'">
                          {{ artifact.reviewed ? (artifact.approved ? '已批准' : '已拒绝') : '待审查' }}
                        </el-tag>
                      </div>
                    </div>
                  </div>
                </div>
              </el-collapse-transition>
            </div>
          </div>

          <!-- 分页 -->
          <div v-if="decisions.length > pageSize" class="pagination">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total="decisions.length"
              layout="prev, pager, next"
              small
            />
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 2: 执行报告 -->
      <el-tab-pane name="reports">
        <template #label>
          <span class="tab-label">
            <el-icon><DataAnalysis /></el-icon>
            <span>执行报告</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="report-header">
            <el-button type="primary" size="small" @click="handleGenerateReport" :loading="generatingReport">
              <el-icon><Plus /></el-icon> 生成报告
            </el-button>
          </div>

          <div v-if="loadingReports" class="loading-state">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>加载中...</span>
          </div>

          <div v-else-if="reports.length === 0" class="empty-state">
            <el-icon class="empty-icon"><Document /></el-icon>
            <p>暂无执行报告</p>
            <p class="empty-hint">点击上方按钮生成当前会话的执行报告</p>
          </div>

          <div v-else class="reports-list">
            <div v-for="report in reports" :key="report.id" class="report-card">
              <div class="report-card-header">
                <div class="report-title">{{ report.title }}</div>
                <el-tag size="small" type="success">已完成</el-tag>
              </div>

              <div class="report-summary">{{ report.summary || '暂无摘要' }}</div>

              <div class="report-stats">
                <div class="stat-item">
                  <span class="stat-value">{{ report.total_tasks }}</span>
                  <span class="stat-label">总任务</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ report.completed_tasks }}</span>
                  <span class="stat-label">已完成</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ report.failed_tasks }}</span>
                  <span class="stat-label">失败</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ formatDuration(report.total_duration_seconds) }}</span>
                  <span class="stat-label">耗时</span>
                </div>
                <div class="stat-item">
                  <span class="stat-value">{{ report.avg_confidence ? (report.avg_confidence * 100).toFixed(0) + '%' : 'N/A' }}</span>
                  <span class="stat-label">置信度</span>
                </div>
              </div>

              <div class="report-actions">
                <el-button size="small" text type="primary" @click="viewReport(report)">
                  <el-icon><View /></el-icon> 查看详情
                </el-button>
                <el-button size="small" text @click="exportReportMarkdown(report)">
                  <el-icon><Download /></el-icon> 导出 Markdown
                </el-button>
              </div>

              <div class="report-time">
                生成于 {{ formatTime(report.created_at) }}
              </div>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 3: 会话回放 -->
      <el-tab-pane name="replay">
        <template #label>
          <span class="tab-label">
            <el-icon><VideoPlay /></el-icon>
            <span>会话回放</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="replay-header">
            <el-button type="primary" size="small" @click="handleSaveReplay" :loading="savingReplay">
              <el-icon><VideoPlay /></el-icon> 保存快照
            </el-button>
            <el-button size="small" @click="handleExportReplay" :disabled="!currentReplay">
              <el-icon><Download /></el-icon> 导出 JSON
            </el-button>
          </div>

          <div v-if="loadingReplay" class="loading-state">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>加载回放数据...</span>
          </div>

          <div v-else-if="!replayData" class="empty-state">
            <el-icon class="empty-icon"><VideoPlay /></el-icon>
            <p>暂无回放数据</p>
            <p class="empty-hint">点击上方按钮保存当前会话的快照</p>
          </div>

          <div v-else class="replay-container">
            <!-- 播放控制栏 -->
            <div class="replay-controls">
              <el-button size="small" text @click="togglePlay" :disabled="!replayData">
                <el-icon v-if="isPlaying"><VideoPause /></el-icon>
                <el-icon v-else><VideoPlay /></el-icon>
              </el-button>
              <el-slider
                v-model="playbackPosition"
                :min="0"
                :max="totalFrames"
                :show-tooltip="false"
                class="playback-slider"
                @change="seekTo"
              />
              <span class="playback-time">
                {{ formatPlaybackTime(currentFrameTime) }} / {{ formatPlaybackTime(totalDuration) }}
              </span>
              <el-select v-model="playbackSpeed" size="small" style="width: 80px">
                <el-option label="1x" :value="1" />
                <el-option label="2x" :value="2" />
                <el-option label="4x" :value="4" />
              </el-select>
            </div>

            <!-- 回放时间轴 -->
            <div class="replay-timeline">
              <div
                v-for="(frame, idx) in visibleFrames"
                :key="idx"
                class="timeline-frame"
                :class="{ 'frame-active': idx === currentFrameIndex }"
                @click="jumpToFrame(idx)"
              >
                <div class="frame-time">{{ formatFrameTime(frame.timestamp) }}</div>
                <div class="frame-content">
                  <span v-if="frame.type === 'message'" class="frame-badge message-badge">
                    {{ frame.role }}
                  </span>
                  <span v-else-if="frame.type === 'decision'" class="frame-badge decision-badge">
                    决策
                  </span>
                  <span v-else-if="frame.type === 'event'" class="frame-badge event-badge">
                    事件
                  </span>
                  <span class="frame-summary">{{ frame.summary }}</span>
                </div>
              </div>
            </div>

            <!-- 当前帧详情 -->
            <div v-if="currentFrame" class="frame-detail">
              <div class="frame-detail-header">
                <span class="frame-type">{{ currentFrame.type }}</span>
                <span class="frame-timestamp">{{ formatTime(currentFrame.timestamp) }}</span>
              </div>
              <div class="frame-detail-content">
                <template v-if="currentFrame.type === 'message'">
                  <div class="message-role">{{ currentFrame.role }}: {{ currentFrame.sender }}</div>
                  <div class="message-content">{{ currentFrame.content }}</div>
                </template>
                <template v-else-if="currentFrame.type === 'decision'">
                  <div class="decision-detail-item">
                    <span class="detail-label">类型:</span>
                    <span>{{ currentFrame.decision_type }}</span>
                  </div>
                  <div class="decision-detail-item">
                    <span class="detail-label">选择:</span>
                    <span>{{ currentFrame.chosen_option }}</span>
                  </div>
                  <div class="decision-detail-item">
                    <span class="detail-label">置信度:</span>
                    <span>{{ currentFrame.confidence ? (currentFrame.confidence * 100).toFixed(0) + '%' : 'N/A' }}</span>
                  </div>
                </template>
                <template v-else-if="currentFrame.type === 'event'">
                  <div class="event-content">{{ currentFrame.content }}</div>
                </template>
              </div>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 报告详情弹窗 -->
    <el-dialog v-model="showReportDialog" :title="selectedReport?.title" width="800px">
      <div v-if="selectedReport?.report_content" class="report-content markdown-body" v-html="renderMarkdown(selectedReport.report_content)" />
      <div v-else class="report-no-content">暂无报告内容</div>
      <template #footer>
        <el-button @click="showReportDialog = false">关闭</el-button>
        <el-button type="primary" @click="exportReportMarkdown(selectedReport!)">
          <el-icon><Download /></el-icon> 导出 Markdown
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Document, Close, List, DataAnalysis, VideoPlay, VideoPause, ArrowDown,
  CircleCheck, Loading, Plus, View, Download,
} from '@element-plus/icons-vue'
import * as api from '@/api'
import type { AuditDecisionRecord, AuditReport, ReplayData } from '@/types'

const props = defineProps<{
  sessionId: string
}>()

const emit = defineEmits<{
  close: []
}>()

// 状态
const activeTab = ref('decisions')
const loading = ref(false)
const loadingReports = ref(false)
const loadingReplay = ref(false)
const generatingReport = ref(false)
const savingReplay = ref(false)

// 决策历史
const decisions = ref<AuditDecisionRecord[]>([])
const expandedId = ref<string | null>(null)
const filterStage = ref('')
const filterType = ref('')
const searchKeyword = ref('')
const currentPage = ref(1)
const pageSize = 20

// 报告
const reports = ref<AuditReport[]>([])
const showReportDialog = ref(false)
const selectedReport = ref<AuditReport | null>(null)

// 回放
const replayData = ref<ReplayData | null>(null)
const currentReplay = ref<any>(null)
const isPlaying = ref(false)
const playbackPosition = ref(0)
const playbackSpeed = ref(1)
let playbackTimer: ReturnType<typeof setInterval> | null = null

// 计算属性
const filteredDecisions = computed(() => {
  let result = decisions.value

  if (filterStage.value) {
    result = result.filter(d => d.stage === filterStage.value)
  }

  if (filterType.value) {
    result = result.filter(d => d.decision_type === filterType.value)
  }

  if (searchKeyword.value) {
    const keyword = searchKeyword.value.toLowerCase()
    result = result.filter(d =>
      d.chosen_option.toLowerCase().includes(keyword) ||
      d.reasoning.toLowerCase().includes(keyword) ||
      d.trigger_input.toLowerCase().includes(keyword)
    )
  }

  return result
})

const totalFrames = computed(() => {
  if (!replayData.value) return 0
  const msgCount = replayData.value.messages?.length || 0
  const decCount = replayData.value.decisions?.length || 0
  const evtCount = replayData.value.events?.length || 0
  return msgCount + decCount + evtCount
})

const visibleFrames = computed(() => {
  if (!replayData.value) return []
  const frames: any[] = []

  replayData.value.messages?.forEach((m: any) => {
    frames.push({
      type: 'message',
      role: m.role,
      sender: m.sender,
      content: m.content,
      timestamp: m.timestamp,
      summary: m.content?.slice(0, 50) + (m.content?.length > 50 ? '...' : ''),
    })
  })

  replayData.value.decisions?.forEach((d: any) => {
    frames.push({
      type: 'decision',
      decision_type: d.type,
      chosen_option: d.chosen_option,
      confidence: d.confidence,
      timestamp: d.timestamp,
      summary: d.chosen_option?.slice(0, 50) + (d.chosen_option?.length > 50 ? '...' : ''),
    })
  })

  replayData.value.events?.forEach((e: any) => {
    frames.push({
      type: 'event',
      content: e.content,
      timestamp: e.timestamp,
      summary: e.content?.slice(0, 50) + (e.content?.length > 50 ? '...' : ''),
    })
  })

  frames.sort((a, b) => {
    const timeA = new Date(a.timestamp).getTime()
    const timeB = new Date(b.timestamp).getTime()
    return timeA - timeB
  })

  return frames
})

const currentFrameIndex = computed(() => {
  return Math.floor(playbackPosition.value)
})

const currentFrame = computed(() => {
  return visibleFrames.value[currentFrameIndex.value] || null
})

const currentFrameTime = computed(() => {
  if (!currentFrame.value) return 0
  return new Date(currentFrame.value.timestamp).getTime()
})

const totalDuration = computed(() => {
  if (!visibleFrames.value.length) return 0
  const first = visibleFrames.value[0]
  const last = visibleFrames.value[visibleFrames.value.length - 1]
  if (!first || !last) return 0
  return new Date(last.timestamp).getTime() - new Date(first.timestamp).getTime()
})

// 方法
async function loadDecisions() {
  loading.value = true
  try {
    const options: any = { page: currentPage.value, pageSize }
    if (filterStage.value) options.stage = filterStage.value
    if (filterType.value) options.decisionType = filterType.value
    decisions.value = await api.fetchDecisionHistory(props.sessionId, options)
  } catch (err) {
    console.error('加载决策历史失败:', err)
  } finally {
    loading.value = false
  }
}

async function loadReports() {
  loadingReports.value = true
  try {
    reports.value = await api.fetchSessionReports(props.sessionId)
  } catch (err) {
    console.error('加载报告失败:', err)
  } finally {
    loadingReports.value = false
  }
}

async function loadReplay() {
  loadingReplay.value = true
  try {
    const data = await api.fetchReplayData(props.sessionId)
    replayData.value = data.replay_data
  } catch (err) {
    console.error('加载回放数据失败:', err)
  } finally {
    loadingReplay.value = false
  }
}

async function handleGenerateReport() {
  generatingReport.value = true
  try {
    const report = await api.generateAuditReport(props.sessionId)
    reports.value.unshift(report)
    ElMessage.success('报告已生成')
  } catch (err) {
    ElMessage.error('生成报告失败')
  } finally {
    generatingReport.value = false
  }
}

async function handleSaveReplay() {
  savingReplay.value = true
  try {
    currentReplay.value = await api.saveReplay(props.sessionId)
    await loadReplay()
    ElMessage.success('快照已保存')
  } catch (err) {
    ElMessage.error('保存快照失败')
  } finally {
    savingReplay.value = false
  }
}

function handleExportReplay() {
  if (currentReplay.value?.id) {
    api.exportReplay(currentReplay.value.id)
  }
}

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

function togglePlay() {
  isPlaying.value = !isPlaying.value
  if (isPlaying.value) {
    startPlayback()
  } else {
    stopPlayback()
  }
}

function startPlayback() {
  if (playbackTimer) clearInterval(playbackTimer)
  playbackTimer = setInterval(() => {
    if (playbackPosition.value >= totalFrames.value) {
      isPlaying.value = false
      stopPlayback()
      return
    }
    playbackPosition.value += 0.1 * playbackSpeed.value
  }, 100)
}

function stopPlayback() {
  if (playbackTimer) {
    clearInterval(playbackTimer)
    playbackTimer = null
  }
}

function seekTo(position: number) {
  playbackPosition.value = position
}

function jumpToFrame(index: number) {
  playbackPosition.value = index
}

function viewReport(report: AuditReport) {
  selectedReport.value = report
  showReportDialog.value = true
}

function exportReportMarkdown(report: AuditReport) {
  if (!report.report_content) {
    ElMessage.warning('暂无报告内容')
    return
  }
  const blob = new Blob([report.report_content], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${report.title.replace(/[\\/:*?"<>|]/g, '_')}.md`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('报告已导出')
}

function renderMarkdown(content: string): string {
  return content
    .replace(/^### (.*$)/gm, '<h3>$1</h3>')
    .replace(/^## (.*$)/gm, '<h2>$1</h2>')
    .replace(/^# (.*$)/gm, '<h1>$1</h1>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/^- (.*$)/gm, '<li>$1</li>')
    .replace(/\n/g, '<br>')
}

function formatTime(timestamp: string | null): string {
  if (!timestamp) return ''
  try {
    const d = new Date(timestamp)
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return ''
  }
}

function formatDuration(seconds: number | null): string {
  if (!seconds) return '0s'
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return mins > 0 ? `${mins}m ${secs}s` : `${secs}s`
}

function formatPlaybackTime(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000)
  const mins = Math.floor(totalSeconds / 60)
  const secs = totalSeconds % 60
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

function formatFrameTime(timestamp: string): string {
  if (!timestamp) return ''
  try {
    const d = new Date(timestamp)
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return ''
  }
}

function decisionTypeLabel(type: string): string {
  const map: Record<string, string> = {
    task_decomposition: '任务拆解',
    agent_selection: 'Agent选择',
    code_generation: '代码生成',
    review_judgment: '审查判断',
    escalation: '升级决策',
    unknown: '未知',
  }
  return map[type] || type
}

function decisionTypeTag(type: string): string {
  const map: Record<string, string> = {
    task_decomposition: 'primary',
    agent_selection: 'warning',
    code_generation: 'success',
    review_judgment: 'info',
    escalation: 'danger',
    unknown: '',
  }
  return map[type] || ''
}

function stageLabel(stage: string): string {
  const map: Record<string, string> = {
    analyze: '需求分析',
    plan: '任务规划',
    design: '架构设计',
    execute: '执行实现',
    test: '测试验证',
    review: '代码审查',
    deliver: '交付部署',
    unknown: '未知',
  }
  return map[stage] || stage
}

function agentColor(type: string | null): string {
  const colors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#c71585']
  if (!type) return colors[0]
  let hash = 0
  for (let i = 0; i < type.length; i++) {
    hash = ((hash << 5) - hash) + type.charCodeAt(i)
    hash = hash & hash
  }
  return colors[Math.abs(hash) % colors.length]
}

function confidenceClass(confidence: number | null): string {
  if (confidence === null) return ''
  if (confidence >= 0.8) return 'confidence-high'
  if (confidence >= 0.5) return 'confidence-medium'
  return 'confidence-low'
}

// 监听
watch(activeTab, (tab) => {
  if (tab === 'decisions' && decisions.value.length === 0) {
    loadDecisions()
  } else if (tab === 'reports' && reports.value.length === 0) {
    loadReports()
  } else if (tab === 'replay' && !replayData.value) {
    loadReplay()
  }
})

watch([filterStage, filterType, searchKeyword], () => {
  currentPage.value = 1
  loadDecisions()
})

// 生命周期
onMounted(() => {
  loadDecisions()
})

onBeforeUnmount(() => {
  stopPlayback()
})
</script>

<style scoped>
.audit-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--el-border-color-light);
}

.header-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.audit-tabs {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.audit-tabs :deep(.el-tabs__content) {
  flex: 1;
  overflow: hidden;
  padding: 0;
}

.audit-tabs :deep(.el-tab-pane) {
  height: 100%;
  overflow: hidden;
}

.tab-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tab-content {
  height: 100%;
  overflow-y: auto;
  padding: 16px;
}

/* 筛选器 */
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.decision-count {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-left: auto;
}

/* 加载和空状态 */
.loading-state,
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48px 24px;
  color: var(--el-text-color-secondary);
}

.empty-icon {
  font-size: 48px;
  color: var(--el-border-color);
  margin-bottom: 16px;
}

.empty-state p {
  margin: 0 0 8px;
}

.empty-hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

/* 决策时间线 */
.decision-timeline {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.decision-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  overflow: hidden;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.decision-card:hover {
  border-color: var(--el-color-primary-light-5);
}

.decision-card.decision-expanded {
  border-color: var(--el-color-primary);
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.1);
}

.decision-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  cursor: pointer;
  background: var(--el-fill-color-light);
}

.decision-left {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.decision-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 600;
  flex-shrink: 0;
}

.decision-info {
  flex: 1;
  min-width: 0;
}

.decision-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.decision-time {
  font-size: 11px;
  color: var(--el-text-color-placeholder);
}

.decision-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.decision-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.confidence-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 10px;
}

.confidence-high {
  background: #f0f9eb;
  color: #67c23a;
}

.confidence-medium {
  background: #fdf6ec;
  color: #e6a23c;
}

.confidence-low {
  background: #fef0f0;
  color: #f56c6c;
}

.expand-icon {
  color: var(--el-text-color-secondary);
  transition: transform 0.2s;
}

.expand-icon.rotated {
  transform: rotate(180deg);
}

/* 决策详情 */
.decision-detail {
  padding: 16px;
  background: #fff;
  border-top: 1px solid var(--el-border-color-lighter);
}

.detail-section {
  margin-bottom: 16px;
}

.detail-section:last-child {
  margin-bottom: 0;
}

.section-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.section-content {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.trigger-input {
  background: var(--el-fill-color-light);
  padding: 10px 12px;
  border-radius: 6px;
  border-left: 3px solid var(--el-color-primary);
}

.reasoning {
  background: var(--el-fill-color-light);
  padding: 10px 12px;
  border-radius: 6px;
}

.alternatives-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.alternative-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  font-size: 13px;
}

.alternative-chosen {
  background: #f0f9eb;
  border: 1px solid #c2e7b0;
  color: #67c23a;
}

.alternative-chosen .el-icon {
  color: #67c23a;
}

.alternatives-list .el-icon:not(.alternative-chosen .el-icon) {
  color: #f56c6c;
}

.evidence-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.evidence-tag {
  background: #ecf5ff;
  border-color: #b3d8fd;
  color: #409eff;
}

.rules-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.rule-code {
  font-size: 12px;
  background: var(--el-fill-color);
  padding: 4px 8px;
  border-radius: 4px;
  color: var(--el-text-color-regular);
  font-family: monospace;
}

.artifacts-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.artifact-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  font-size: 13px;
}

.artifact-name {
  flex: 1;
}

/* 分页 */
.pagination {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

/* 报告 */
.report-header,
.replay-header {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.reports-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.report-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  background: var(--el-fill-color-light);
}

.report-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.report-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.report-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
  margin-bottom: 16px;
  line-height: 1.5;
}

.report-stats {
  display: flex;
  gap: 24px;
  margin-bottom: 16px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.stat-value {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-color-primary);
}

.stat-label {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.report-actions {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.report-time {
  font-size: 11px;
  color: var(--el-text-color-placeholder);
}

.report-content {
  max-height: 60vh;
  overflow-y: auto;
  line-height: 1.6;
}

.report-no-content {
  color: var(--el-text-color-secondary);
  text-align: center;
  padding: 48px;
}

/* 回放 */
.replay-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.replay-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.playback-slider {
  flex: 1;
}

.playback-time {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-family: monospace;
  min-width: 80px;
}

.replay-timeline {
  max-height: 300px;
  overflow-y: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}

.timeline-frame {
  padding: 10px 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  cursor: pointer;
  transition: background 0.15s;
}

.timeline-frame:last-child {
  border-bottom: none;
}

.timeline-frame:hover {
  background: var(--el-fill-color-light);
}

.timeline-frame.frame-active {
  background: #ecf5ff;
  border-left: 3px solid var(--el-color-primary);
}

.frame-time {
  font-size: 11px;
  color: var(--el-text-color-placeholder);
  margin-bottom: 4px;
}

.frame-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.frame-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  text-transform: uppercase;
}

.message-badge {
  background: #ecf5ff;
  color: #409eff;
}

.decision-badge {
  background: #fdf6ec;
  color: #e6a23c;
}

.event-badge {
  background: #f0f9eb;
  color: #67c23a;
}

.frame-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.frame-detail {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  overflow: hidden;
}

.frame-detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.frame-type {
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  color: var(--el-text-color-secondary);
}

.frame-timestamp {
  font-size: 11px;
  color: var(--el-text-color-placeholder);
}

.frame-detail-content {
  padding: 14px;
  font-size: 13px;
  line-height: 1.6;
  max-height: 200px;
  overflow-y: auto;
}

.message-role {
  font-weight: 600;
  color: var(--el-color-primary);
  margin-bottom: 8px;
}

.message-content {
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--el-text-color-regular);
}

.decision-detail-item {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}

.detail-label {
  font-weight: 600;
  color: var(--el-text-color-secondary);
  min-width: 60px;
}

.event-content {
  white-space: pre-wrap;
  color: var(--el-text-color-regular);
}
</style>

<style>
.markdown-body h1 {
  font-size: 20px;
  margin: 16px 0 12px;
  color: var(--el-text-color-primary);
}

.markdown-body h2 {
  font-size: 16px;
  margin: 14px 0 10px;
  color: var(--el-text-color-primary);
}

.markdown-body h3 {
  font-size: 14px;
  margin: 12px 0 8px;
  color: var(--el-text-color-primary);
}

.markdown-body li {
  margin-left: 20px;
}
</style>
