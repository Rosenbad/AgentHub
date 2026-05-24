<template>
  <div class="review-panel">
    <!-- 审查模式选择 -->
    <div class="review-modes">
      <div class="panel-header">
        <span class="header-title">🔍 代码审查</span>
        <el-tag v-if="currentResult" size="small" :type="getScoreType(currentResult.scores)">
          {{ getOverallScore(currentResult.scores) }}分
        </el-tag>
      </div>

      <div class="mode-checkboxes">
        <el-checkbox-group v-model="selectedModes" :disabled="isReviewing">
          <el-checkbox
            v-for="mode in reviewModes"
            :key="mode.value"
            :value="mode.value"
          >
            <span :class="'mode-icon ' + mode.icon">{{ mode.icon }}</span>
            {{ mode.label }}
          </el-checkbox>
        </el-checkbox-group>
      </div>

      <div class="mode-actions">
        <el-select
          v-model="language"
          size="small"
          placeholder="选择语言"
          style="width: 120px"
          :disabled="isReviewing"
        >
          <el-option
            v-for="lang in languages"
            :key="lang.value"
            :label="lang.label"
            :value="lang.value"
          />
        </el-select>

        <el-button
          type="primary"
          size="small"
          :loading="isReviewing"
          @click="startReview"
        >
          {{ isReviewing ? '审查中...' : '开始审查' }}
        </el-button>
      </div>
    </div>

    <!-- 代码输入区 -->
    <div class="code-input-section" v-if="showCodeInput">
      <div class="section-title">📝 待审查代码</div>
      <el-input
        v-model="codeInput"
        type="textarea"
        :rows="8"
        placeholder="粘贴待审查的代码，或输入文件路径..."
        class="code-textarea"
      />
    </div>

    <!-- 审查进度 -->
    <div class="review-progress" v-if="isReviewing">
      <el-progress
        :percentage="progressPercent"
        :status="progressStatus"
        :stroke-width="8"
      />
      <div class="progress-info">
        <span v-for="reviewer in completedReviewers" :key="reviewer" class="reviewer-badge">
          ✓ {{ reviewer }}
        </span>
        <span v-if="currentReviewer" class="reviewer-badge active">
          ⟳ {{ currentReviewer }}
        </span>
      </div>
    </div>

    <!-- 审查结果 -->
    <div class="review-results" v-if="currentResult && !isReviewing">
      <!-- 评分雷达图 -->
      <div class="scores-section">
        <div class="section-title">📊 质量评分</div>
        <div class="scores-grid">
          <div
            v-for="(score, key) in currentResult.scores"
            :key="key"
            class="score-item"
          >
            <el-progress
              type="circle"
              :percentage="score"
              :color="getScoreColor(score)"
              :width="60"
              :stroke-width="6"
            >
              <template #default>
                <span class="score-value">{{ Math.round(score) }}</span>
              </template>
            </el-progress>
            <span class="score-label">{{ getModeLabel(key) }}</span>
          </div>
        </div>
      </div>

      <!-- 问题统计 -->
      <div class="issues-stats" v-if="totalIssues > 0">
        <div class="stat-row">
          <span class="stat-label">发现问题：</span>
          <span class="stat-value">{{ totalIssues }} 个</span>
        </div>
        <div class="severity-bars">
          <div
            v-for="sev in severityLevels"
            :key="sev.value"
            class="severity-bar"
            :class="'severity-' + sev.value"
          >
            <span class="sev-label">{{ sev.label }}</span>
            <div class="bar-container">
              <div
                class="bar-fill"
                :style="{ width: getSeverityPercent(sev.value) + '%', backgroundColor: sev.color }"
              />
            </div>
            <span class="sev-count">{{ getSeverityCount(sev.value) }}</span>
          </div>
        </div>
      </div>

      <!-- 问题列表 -->
      <div class="issues-list" v-if="allIssues.length > 0">
        <div class="section-title">
          🔴 问题详情
          <el-tag size="small" type="danger">{{ allIssues.length }}</el-tag>
        </div>

        <!-- 按严重级别分组 -->
        <el-collapse v-model="activeSeverities" class="issues-collapse">
          <el-collapse-item
            v-for="sev in severityLevels"
            :key="sev.value"
            :name="sev.value"
            v-if="getIssuesBySeverity(sev.value).length > 0"
          >
            <template #title>
              <div class="collapse-title">
                <span class="sev-indicator" :style="{ backgroundColor: sev.color }"></span>
                {{ sev.label }}
                <el-tag size="small" :type="sev.tagType">{{ getIssuesBySeverity(sev.value).length }}</el-tag>
              </div>
            </template>

            <div
              v-for="issue in getIssuesBySeverity(sev.value)"
              :key="issue.id"
              class="issue-card"
              @click="selectIssue(issue)"
            >
              <div class="issue-header">
                <span class="issue-category">[{{ issue.category }}]</span>
                <span class="issue-title">{{ issue.title }}</span>
                <el-tag
                  v-if="issue.auto_fixable"
                  size="small"
                  type="success"
                  class="fixable-tag"
                >
                  可自动修复
                </el-tag>
              </div>

              <div class="issue-location">
                <span class="location-text">
                  📍 {{ issue.file_path || '未指定' }}:{{ issue.line_start }}
                  <template v-if="issue.line_end > issue.line_start">-{{ issue.line_end }}</template>
                </span>
              </div>

              <div class="issue-description">
                {{ issue.description }}
              </div>

              <div class="issue-code" v-if="issue.code_snippet">
                <pre><code>{{ issue.code_snippet }}</code></pre>
              </div>

              <div class="issue-suggestion" v-if="issue.suggestion">
                <div class="suggestion-label">💡 修复建议：</div>
                <div class="suggestion-text">{{ issue.suggestion }}</div>
              </div>

              <div class="issue-footer">
                <el-tag size="small" :type="sev.tagType" :color="sev.color">
                  {{ sev.label }}
                </el-tag>
                <el-tag v-if="issue.cwe_id" size="small">{{ issue.cwe_id }}</el-tag>
                <el-tag v-if="issue.owasp_category" size="small" type="warning">
                  {{ issue.owasp_category }}
                </el-tag>
                <span class="rule-id">{{ issue.rule_id }}</span>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>

      <!-- 通过提示 -->
      <div class="pass-state" v-else>
        <el-result
          icon="success"
          title="审查通过"
          sub-title="代码未发现问题，继续保持！"
        />
      </div>
    </div>

    <!-- 一键修复 -->
    <div class="fix-section" v-if="autoFixableIssues.length > 0 && !isReviewing">
      <el-divider content-position="left">
        <span class="fix-divider">🔧 自动修复</span>
      </el-divider>

      <div class="fix-info">
        <span class="fix-count">{{ autoFixableIssues.length }} 个问题可自动修复</span>
        <el-checkbox
          v-model="selectAllFixable"
          :indeterminate="isIndeterminate"
          @change="toggleSelectAll"
        >
          全选
        </el-checkbox>
      </div>

      <div class="fix-actions">
        <el-button
          type="warning"
          size="small"
          :loading="isFixing"
          :disabled="selectedFixableIssues.length === 0"
          @click="autoFix"
        >
          🔧 修复选中问题
        </el-button>

        <el-button
          type="success"
          size="small"
          :loading="isFixing"
          @click="autoFixAll"
        >
          🚀 一键修复全部
        </el-button>
      </div>

      <div class="fixable-issues" v-if="showFixableIssues">
        <el-checkbox-group v-model="selectedFixableIssues">
          <div
            v-for="issue in autoFixableIssues"
            :key="issue.id"
            class="fixable-issue-item"
          >
            <el-checkbox :value="issue.id">
              <span class="fixable-sev" :style="{ color: getSeverityColor(issue.severity) }">
                {{ getSeverityLabel(issue.severity) }}
              </span>
              <span class="fixable-title">{{ issue.title }}</span>
            </el-checkbox>
          </div>
        </el-checkbox-group>
      </div>
    </div>

    <!-- 修复 Diff 预览 -->
    <div class="fix-preview" v-if="fixResult && !isFixing">
      <el-divider content-position="left">修复预览</el-divider>

      <div class="preview-header">
        <el-tag type="success" size="small">已修复 {{ fixResult.fixed_count }} 个问题</el-tag>
        <el-tag v-if="fixResult.model_used" size="small" type="info">
          使用模型: {{ fixResult.model_used }}
        </el-tag>
      </div>

      <div class="diff-preview">
        <CodeDiffView
          v-if="fixResult.fixed_code !== originalCode"
          :original="originalCode"
          :modified="fixResult.fixed_code"
          language="python"
        />
        <div v-else class="no-changes">
          <el-alert type="info" :closable="false">
            代码未发生实际变更（模拟模式）
          </el-alert>
        </div>
      </div>

      <div class="preview-actions">
        <el-button type="primary" @click="applyFix">
          ✓ 应用修复
        </el-button>
        <el-button @click="rejectFix">
          ✗ 拒绝
        </el-button>
      </div>
    </div>

    <!-- 审查历史 -->
    <div class="history-section">
      <el-divider content-position="left">
        <span @click="showHistory = !showHistory" class="history-toggle">
          📜 历史记录 {{ showHistory ? '▲' : '▼' }}
        </span>
      </el-divider>

      <div class="history-list" v-if="showHistory">
        <div
          v-for="item in reviewHistory"
          :key="item.id"
          class="history-item"
          @click="loadHistoryItem(item)"
        >
          <div class="history-info">
            <span class="history-file">{{ item.file_path || '未命名' }}</span>
            <span class="history-time">{{ formatTime(item.created_at) }}</span>
          </div>
          <div class="history-meta">
            <el-tag size="small">{{ item.language }}</el-tag>
            <span class="history-score">{{ getOverallScore(item.scores) }}分</span>
          </div>
        </div>

        <el-empty v-if="reviewHistory.length === 0" description="暂无历史记录" :image-size="60" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadProps } from 'element-plus'
import CodeDiffView from './CodeDiffView.vue'
import { useWorkPanelStore } from '@/stores/workPanel'
import { useChatStore } from '@/stores/chat'
import { reviewApi } from '@/api/review'

interface ReviewIssue {
  id: string
  severity: number
  severity_label: string
  severity_color: string
  category: string
  title: string
  description: string
  file_path: string
  line_start: number
  line_end: number
  code_snippet: string
  suggestion: string
  auto_fixable: boolean
  rule_id: string
  cwe_id: string
  owasp_category: string
}

interface ReviewResult {
  scores: Record<string, number>
  results: Array<{
    reviewer_name: string
    issues: ReviewIssue[]
    stats: Record<string, number>
  }>
  summary: string
}

interface FixResult {
  success: boolean
  original_code: string
  fixed_code: string
  fixed_count: number
  failed_count: number
  model_used: string
}

interface HistoryItem {
  id: string
  session_id: string | null
  file_path: string
  language: string
  scores: Record<string, number>
  modes: string[]
  status: string
  execution_time_ms: number
  created_at: string
  issue_count: number
}

const store = useWorkPanelStore()
const chatStore = useChatStore()

const selectedModes = ref(['security', 'performance', 'style', 'coverage'])
const language = ref('python')
const codeInput = ref('')
const showCodeInput = ref(true)
const isReviewing = ref(false)
const isFixing = ref(false)
const progressPercent = ref(0)
const progressStatus = ref<'' | 'success' | 'exception'>('exception')
const completedReviewers = ref<string[]>([])
const currentReviewer = ref('')
const activeSeverities = ref<string[]>(['critical', 'high', 'medium', 'low', 'info'])
const showHistory = ref(false)
const reviewHistory = ref<HistoryItem[]>([])
const currentResult = ref<ReviewResult | null>(null)
const fixResult = ref<FixResult | null>(null)
const originalCode = ref('')
const selectedFixableIssues = ref<string[]>([])
const showFixableIssues = ref(true)

const reviewModes = [
  { value: 'security', label: '安全审查', icon: '🔒' },
  { value: 'performance', label: '性能审查', icon: '⚡' },
  { value: 'style', label: '风格审查', icon: '🎨' },
  { value: 'coverage', label: '测试覆盖', icon: '🧪' },
]

const languages = [
  { value: 'python', label: 'Python' },
  { value: 'javascript', label: 'JavaScript' },
  { value: 'typescript', label: 'TypeScript' },
  { value: 'java', label: 'Java' },
  { value: 'go', label: 'Go' },
  { value: 'rust', label: 'Rust' },
  { value: 'php', label: 'PHP' },
  { value: 'c', label: 'C' },
  { value: 'cpp', label: 'C++' },
  { value: 'csharp', label: 'C#' },
]

const severityLevels = [
  { value: 'critical', label: '致命', color: '#d03050', tagType: 'danger' },
  { value: 'high', label: '高危', color: '#e66a20', tagType: 'warning' },
  { value: 'medium', label: '中等', color: '#e8c547', tagType: '' },
  { value: 'low', label: '低', color: '#50a8e0', tagType: 'info' },
  { value: 'info', label: '建议', color: '#909399', tagType: 'info' },
]

const allIssues = computed(() => {
  if (!currentResult.value) return []
  const issues: ReviewIssue[] = []
  for (const result of currentResult.value.results) {
    issues.push(...result.issues)
  }
  return issues.sort((a, b) => a.severity - b.severity)
})

const totalIssues = computed(() => allIssues.value.length)

const autoFixableIssues = computed(() => {
  return allIssues.value.filter(issue =>
    issue.auto_fixable && issue.severity <= 3
  )
})

const selectAllFixable = ref(false)
const isIndeterminate = computed(() => {
  return selectedFixableIssues.value.length > 0 &&
    selectedFixableIssues.value.length < autoFixableIssues.value.length
})

function getOverallScore(scores: Record<string, number>): number {
  const values = Object.values(scores)
  if (values.length === 0) return 0
  return Math.round(values.reduce((a, b) => a + b, 0) / values.length)
}

function getScoreType(scores: Record<string, number>): string {
  const score = getOverallScore(scores)
  if (score >= 80) return 'success'
  if (score >= 60) return 'warning'
  return 'danger'
}

function getScoreColor(score: number): string {
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#e6a23c'
  return '#f56c6c'
}

function getModeLabel(key: string): string {
  const mode = reviewModes.find(m => m.value === key)
  return mode ? mode.label : key
}

function getSeverityCount(severity: string): number {
  const severityMap: Record<string, number> = {
    critical: 1,
    high: 2,
    medium: 3,
    low: 4,
    info: 5,
  }
  return allIssues.value.filter(i => i.severity === severityMap[severity]).length
}

function getSeverityPercent(severity: string): number {
  const count = getSeverityCount(severity)
  if (totalIssues.value === 0) return 0
  return (count / totalIssues.value) * 100
}

function getIssuesBySeverity(severity: string): ReviewIssue[] {
  const severityMap: Record<string, number> = {
    critical: 1,
    high: 2,
    medium: 3,
    low: 4,
    info: 5,
  }
  return allIssues.value.filter(i => i.severity === severityMap[severity])
}

function getSeverityColor(severity: number): string {
  const sev = severityLevels.find(s => {
    const map: Record<string, number> = { critical: 1, high: 2, medium: 3, low: 4, info: 5 }
    return map[s.value] === severity
  })
  return sev?.color || '#909399'
}

function getSeverityLabel(severity: number): string {
  const sev = severityLevels.find(s => {
    const map: Record<string, number> = { critical: 1, high: 2, medium: 3, low: 4, info: 5 }
    return map[s.value] === severity
  })
  return sev?.label || '未知'
}

async function startReview() {
  if (!codeInput.value.trim()) {
    ElMessage.warning('请输入待审查的代码')
    return
  }

  if (selectedModes.value.length === 0) {
    ElMessage.warning('请至少选择一个审查模式')
    return
  }

  isReviewing.value = true
  progressPercent.value = 0
  completedReviewers.value = []
  currentReviewer.value = ''
  currentResult.value = null
  fixResult.value = null

  try {
    const response = await reviewApi.analyze({
      code: codeInput.value,
      language: language.value,
      modes: selectedModes.value,
    })

    currentResult.value = response.result
    progressPercent.value = 100
    progressStatus.value = 'success'
    completedReviewers.value = selectedModes.value

    ElMessage.success(`审查完成！发现 ${totalIssues.value} 个问题`)
  } catch (error: any) {
    progressStatus.value = 'exception'
    ElMessage.error('审查失败: ' + (error.message || '未知错误'))
  } finally {
    isReviewing.value = false
    currentReviewer.value = ''
  }
}

function selectIssue(issue: ReviewIssue) {
  if (issue.line_start > 0) {
    store.highlightLine(issue.line_start, issue.line_end)
  }
}

function toggleSelectAll(val: boolean) {
  if (val) {
    selectedFixableIssues.value = autoFixableIssues.value.map(i => i.id)
  } else {
    selectedFixableIssues.value = []
  }
}

async function autoFix(applyAll: boolean = false) {
  const issuesToFix = applyAll
    ? autoFixableIssues.value.map(i => i.id)
    : selectedFixableIssues.value

  if (issuesToFix.length === 0) {
    ElMessage.warning('请选择要修复的问题')
    return
  }

  isFixing.value = true

  try {
    const response = await reviewApi.autoFix({
      review_id: currentResult.value?.results[0]?.reviewer_name || '',
      issue_ids: issuesToFix,
      code: codeInput.value,
    })

    fixResult.value = {
      success: true,
      original_code: codeInput.value,
      fixed_code: response.fixed_code || codeInput.value,
      fixed_count: response.fixed_count || 0,
      failed_count: response.failed_count || 0,
      model_used: response.model_used || 'simulation',
    }
    originalCode.value = codeInput.value

    ElMessage.success(`修复完成！成功修复 ${response.fixed_count} 个问题`)
  } catch (error: any) {
    ElMessage.error('修复失败: ' + (error.message || '未知错误'))
  } finally {
    isFixing.value = false
  }
}

async function autoFixAll() {
  await autoFix(true)
}

function applyFix() {
  if (fixResult.value) {
    codeInput.value = fixResult.value.fixed_code
    ElMessage.success('修复已应用到代码')
    fixResult.value = null
  }
}

function rejectFix() {
  fixResult.value = null
  ElMessage.info('已拒绝修复')
}

async function loadHistory() {
  try {
    const sessionId = chatStore.currentSession?.id
    if (!sessionId) {
      reviewHistory.value = []
      return
    }
    reviewHistory.value = await reviewApi.getHistory(sessionId)
  } catch (error) {
    console.error('加载历史记录失败:', error)
  }
}

function loadHistoryItem(item: HistoryItem) {
  ElMessageBox.confirm(`加载审查记录 "${item.file_path}" 的结果？`, '加载历史', {
    confirmButtonText: '加载',
    cancelButtonText: '取消',
  }).then(() => {
    reviewApi.getDetail(item.id).then((detail: any) => {
      currentResult.value = detail.review_result
      codeInput.value = detail.original_code || ''
    })
  }).catch(() => {})
}

function formatTime(timestamp: string): string {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleString('zh-CN')
}

onMounted(() => {
  loadHistory()
})
</script>

<style scoped>
.review-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
  overflow-y: auto;
  padding: 12px 16px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.review-modes {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 12px;
}

.mode-checkboxes {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-bottom: 12px;
}

.mode-icon {
  margin-right: 4px;
}

.mode-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.code-input-section {
  margin-bottom: 12px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.code-textarea :deep(.el-textarea__inner) {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
}

.review-progress {
  background: #ecf5ff;
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 12px;
}

.progress-info {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.reviewer-badge {
  font-size: 12px;
  padding: 2px 8px;
  background: #f4f4f5;
  border-radius: 4px;
  color: #606266;
}

.reviewer-badge.active {
  background: #409eff;
  color: #fff;
}

.scores-section {
  margin-bottom: 16px;
}

.scores-grid {
  display: flex;
  justify-content: space-around;
  flex-wrap: wrap;
  gap: 12px;
}

.score-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.score-value {
  font-size: 16px;
  font-weight: 600;
}

.score-label {
  font-size: 12px;
  color: #606266;
}

.issues-stats {
  background: #fdf6ec;
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 16px;
}

.stat-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.stat-label {
  font-size: 14px;
  color: #606266;
}

.stat-value {
  font-size: 16px;
  font-weight: 600;
  color: #e6a23c;
}

.severity-bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.severity-bar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sev-label {
  width: 32px;
  font-size: 12px;
  color: #606266;
}

.bar-container {
  flex: 1;
  height: 8px;
  background: #f4f4f5;
  border-radius: 4px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.3s;
}

.sev-count {
  width: 24px;
  text-align: right;
  font-size: 12px;
  color: #606266;
}

.issues-list {
  margin-bottom: 16px;
}

.issues-collapse :deep(.el-collapse-item__header) {
  font-size: 14px;
}

.collapse-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sev-indicator {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.issue-card {
  background: #fafafa;
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 8px;
  cursor: pointer;
  transition: all 0.2s;
  border-left: 3px solid transparent;
}

.issue-card:hover {
  background: #f5f5f5;
  border-left-color: #409eff;
}

.issue-header {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-bottom: 6px;
}

.issue-category {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}

.issue-title {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
}

.fixable-tag {
  margin-left: auto;
}

.issue-location {
  margin-bottom: 6px;
}

.location-text {
  font-size: 12px;
  color: #909399;
  font-family: 'Consolas', monospace;
}

.issue-description {
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
  margin-bottom: 8px;
}

.issue-code {
  background: #1e1e1e;
  border-radius: 4px;
  padding: 8px;
  margin-bottom: 8px;
  overflow-x: auto;
}

.issue-code pre {
  margin: 0;
}

.issue-code code {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
  color: #d4d4d4;
  white-space: pre-wrap;
  word-break: break-all;
}

.issue-suggestion {
  background: #f0f9eb;
  border-radius: 4px;
  padding: 8px;
  margin-bottom: 8px;
}

.suggestion-label {
  font-size: 12px;
  font-weight: 600;
  color: #67c23a;
  margin-bottom: 4px;
}

.suggestion-text {
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
}

.issue-footer {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
}

.rule-id {
  margin-left: auto;
  font-size: 11px;
  color: #c0c4cc;
}

.pass-state {
  padding: 20px 0;
}

.fix-section {
  margin-bottom: 16px;
}

.fix-divider {
  cursor: pointer;
}

.fix-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.fix-count {
  font-size: 14px;
  color: #606266;
}

.fix-actions {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.fixable-issues {
  max-height: 200px;
  overflow-y: auto;
  background: #fafafa;
  border-radius: 8px;
  padding: 8px;
}

.fixable-issue-item {
  padding: 4px 0;
}

.fixable-sev {
  font-weight: 600;
  margin-right: 6px;
}

.fixable-title {
  font-size: 13px;
}

.fix-preview {
  margin-bottom: 16px;
}

.preview-header {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.diff-preview {
  background: #fafafa;
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 12px;
}

.no-changes {
  padding: 20px;
  text-align: center;
}

.preview-actions {
  display: flex;
  gap: 8px;
}

.history-section {
  margin-top: auto;
}

.history-toggle {
  cursor: pointer;
  color: #606266;
}

.history-toggle:hover {
  color: #409eff;
}

.history-list {
  max-height: 200px;
  overflow-y: auto;
}

.history-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.2s;
}

.history-item:hover {
  background: #f5f7fa;
}

.history-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.history-file {
  font-size: 13px;
  color: #303133;
}

.history-time {
  font-size: 11px;
  color: #c0c4cc;
}

.history-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.history-score {
  font-size: 14px;
  font-weight: 600;
  color: #67c23a;
}
</style>
