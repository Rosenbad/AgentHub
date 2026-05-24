<template>
  <div class="diff-panel">
    <!-- 协商方案对比模式 -->
    <template v-if="store.negotiationDiff">
      <div class="negotiate-header">
        <div class="negotiate-header-info">
          <el-icon :size="16"><DataAnalysis /></el-icon>
          <span class="negotiate-title">方案对比</span>
          <el-tag size="small" :type="strategyTagType" effect="dark">{{ strategyLabel }}</el-tag>
          <el-tag size="small" type="info" effect="plain">{{ store.negotiationDiff.proposals.length }} 个方案</el-tag>
        </div>
        <div class="negotiate-task">{{ store.negotiationDiff.task }}</div>
      </div>

      <!-- 评分对比表 -->
      <div class="score-table-wrapper">
        <table class="score-table">
          <thead>
            <tr>
              <th>Agent</th>
              <th>正确性</th>
              <th>完整性</th>
              <th>质量</th>
              <th>效率</th>
              <th>总分</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in sortedProposals"
              :key="p.id"
              :class="{ 'score-row-winner': store.negotiationDiff.winner?.id === p.id }"
            >
              <td class="score-agent">
                <span class="agent-dot" :style="{ background: agentColors[p.agent_type] || agentColors.default }"></span>
                {{ p.agent_type }}
              </td>
              <td>{{ p.score_details?.correctness?.toFixed(1) ?? '-' }}</td>
              <td>{{ p.score_details?.completeness?.toFixed(1) ?? '-' }}</td>
              <td>{{ p.score_details?.quality?.toFixed(1) ?? '-' }}</td>
              <td>{{ p.score_details?.efficiency?.toFixed(1) ?? '-' }}</td>
              <td class="score-overall">
                <span class="score-badge" :class="scoreClass(p.score)">{{ p.score.toFixed(1) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 方案卡片列表 -->
      <div class="proposal-list">
        <div
          v-for="p in sortedProposals"
          :key="p.id"
          class="proposal-card"
          :class="{ 'proposal-card--selected': selectedProposalId === p.id, 'proposal-card--winner': store.negotiationDiff.winner?.id === p.id }"
          @click="selectedProposalId = p.id"
        >
          <div class="proposal-card-header">
            <span class="agent-dot" :style="{ background: agentColors[p.agent_type] || agentColors.default }"></span>
            <span class="proposal-agent">{{ p.agent_type }}</span>
            <span class="score-badge score-badge--sm" :class="scoreClass(p.score)">{{ p.score.toFixed(1) }}</span>
            <el-tag v-if="store.negotiationDiff.winner?.id === p.id" size="small" type="success" effect="dark">最优</el-tag>
          </div>
          <div class="proposal-output" :class="{ 'proposal-output--expanded': expandedProposalId === p.id }">
            <pre>{{ p.output }}</pre>
          </div>
          <div class="proposal-card-actions">
            <el-button size="small" text @click.stop="toggleExpand(p.id)">
              {{ expandedProposalId === p.id ? '收起' : '展开全部' }}
            </el-button>
            <el-button
              size="small"
              :type="store.negotiationDiff.winner?.id === p.id ? 'success' : 'primary'"
              :plain="store.negotiationDiff.winner?.id !== p.id"
              @click.stop="handleSelectProposal(p)"
            >
              {{ store.negotiationDiff.winner?.id === p.id ? '已选用' : '选用此方案' }}
            </el-button>
          </div>
          <div v-if="p.score_details?.reasoning" class="proposal-reasoning">
            <span class="reasoning-label">评分理由:</span> {{ p.score_details.reasoning }}
          </div>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="diff-actions">
        <el-button type="primary" size="small" @click="handlePreviewWinner">
          <el-icon><View /></el-icon> 预览最优方案
        </el-button>
        <el-button size="small" @click="handleCloseNegotiationDiff">
          <el-icon><Close /></el-icon> 关闭对比
        </el-button>
      </div>
    </template>

    <template v-else-if="store.diffData">
      <!-- 头部：文件名 + 变更摘要 -->
      <div class="diff-panel-header">
        <div class="diff-file-info">
          <el-icon :size="16"><Document /></el-icon>
          <span class="diff-filename">{{ store.diffData.filename }}</span>
        </div>
        <div class="diff-stats">
          <span v-if="totalAdditions > 0" class="stat-add">+{{ totalAdditions }}</span>
          <span v-if="totalDeletions > 0" class="stat-del">-{{ totalDeletions }}</span>
          <el-tag v-if="store.diffData.summary" size="small" type="info" effect="plain" class="diff-summary-tag">
            {{ store.diffData.summary }}
          </el-tag>
        </div>
        <div class="diff-search">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索差异内容..."
            size="small"
            clearable
            :prefix-icon="Search"
            style="width: 200px"
          />
        </div>
      </div>

      <!-- 双栏对比视图 -->
      <div class="diff-dual-view" v-if="diffPairs.length > 0">
        <div class="diff-column diff-column--old">
          <div class="diff-column-header">
            <el-tag size="small" type="danger" effect="plain">旧版本</el-tag>
          </div>
          <div class="diff-column-body">
            <div
              v-for="(pair, idx) in filteredPairs"
              :key="'old-' + idx"
              class="diff-row"
              :class="{ 'diff-row--empty': !pair.left }"
              @mouseenter="hoveredIdx = idx"
              @mouseleave="hoveredIdx = null"
            >
              <template v-if="pair.left">
                <span class="diff-line-num">{{ pair.left.num }}</span>
                <span class="diff-line-type" :class="{ 'type-remove': pair.type === 'remove' }">{{ pair.type === 'remove' ? '-' : ' ' }}</span>
                <span class="diff-line-text" :class="{ 'text-remove': pair.type === 'remove' }" v-html="highlightText(pair.left.text)"></span>
              </template>
              <template v-else>
                <span class="diff-line-num"></span>
                <span class="diff-line-type"></span>
                <span class="diff-line-text diff-line-text--empty"></span>
              </template>
              <button
                v-if="hoveredIdx === idx && pair.left"
                class="diff-comment-btn"
                title="添加行内评论"
                @click.stop="addComment(idx, 'left')"
              >+</button>
              <div v-if="comments[idx + '-left']" class="diff-inline-comment">
                <el-input v-model="comments[idx + '-left']" size="small" placeholder="输入评论..." />
              </div>
            </div>
          </div>
        </div>
        <div class="diff-column diff-column--new">
          <div class="diff-column-header">
            <el-tag size="small" type="success" effect="plain">新版本</el-tag>
          </div>
          <div class="diff-column-body">
            <div
              v-for="(pair, idx) in filteredPairs"
              :key="'new-' + idx"
              class="diff-row"
              :class="{ 'diff-row--empty': !pair.right }"
              @mouseenter="hoveredIdx = idx"
              @mouseleave="hoveredIdx = null"
            >
              <template v-if="pair.right">
                <span class="diff-line-num">{{ pair.right.num }}</span>
                <span class="diff-line-type" :class="{ 'type-add': pair.type === 'add' }">{{ pair.type === 'add' ? '+' : ' ' }}</span>
                <span class="diff-line-text" :class="{ 'text-add': pair.type === 'add' }" v-html="highlightText(pair.right.text)"></span>
              </template>
              <template v-else>
                <span class="diff-line-num"></span>
                <span class="diff-line-type"></span>
                <span class="diff-line-text diff-line-text--empty"></span>
              </template>
              <button
                v-if="hoveredIdx === idx && pair.right"
                class="diff-comment-btn"
                title="添加行内评论"
                @click.stop="addComment(idx, 'right')"
              >+</button>
              <div v-if="comments[idx + '-right']" class="diff-inline-comment">
                <el-input v-model="comments[idx + '-right']" size="small" placeholder="输入评论..." />
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 纯文本 diff 回退 -->
      <div v-else-if="store.diffData.rawDiff" class="diff-raw">
        <pre><code>{{ store.diffData.rawDiff }}</code></pre>
      </div>

      <!-- 底部操作栏 -->
      <div class="diff-actions">
        <el-button type="primary" size="small" @click="handleAcceptAll">
          <el-icon><Check /></el-icon> 接受全部变更
        </el-button>
        <el-button type="danger" size="small" plain @click="handleReject">
          <el-icon><Close /></el-icon> 拒绝
        </el-button>
        <el-button size="small" @click="handleSendFeedback">
          <el-icon><ChatDotRound /></el-icon> 发送修改意见
        </el-button>
      </div>
    </template>

    <!-- 空状态 -->
    <div v-else class="diff-empty">
      <el-empty description="暂无 Diff 数据" :image-size="80">
        <template #description>
          <p style="color: #909399; font-size: 13px; margin: 0;">当前没有代码差异内容</p>
          <p style="color: #c0c4cc; font-size: 12px; margin: 4px 0 0;">请先执行代码生成或修改操作</p>
        </template>
      </el-empty>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, Check, Close, ChatDotRound, Search, DataAnalysis, View } from '@element-plus/icons-vue'
import { useWorkPanelStore } from '@/stores/workPanel'
import type { FileDiff, AgentProposal } from '@/types'

const store = useWorkPanelStore()

const emit = defineEmits<{
  select: [agentType: string]
  close: []
}>()

const searchKeyword = ref('')
const hoveredIdx = ref<number | null>(null)
const comments = ref<Record<string, string>>({})

const agentColors: Record<string, string> = {
  llm: '#409eff',
  search: '#67c23a',
  print: '#e6a23c',
  code: '#f56c6c',
  default: '#909399',
}

// ===== 协商方案对比 =====

const selectedProposalId = ref<string>('')
const expandedProposalId = ref<string>('')

const sortedProposals = computed(() => {
  const nd = store.negotiationDiff
  if (!nd) return []
  return [...nd.proposals].sort((a, b) => b.score - a.score)
})

const strategyLabel = computed(() => {
  const map: Record<string, string> = { best_of_n: '最优选择', merge: '方案融合', debate: '多轮辩论', chain: '链式执行' }
  return map[store.negotiationDiff?.strategy || ''] || store.negotiationDiff?.strategy || ''
})

const strategyTagType = computed(() => {
  const map: Record<string, string> = { best_of_n: 'primary', merge: 'success', debate: 'warning', chain: 'info' }
  return (map[store.negotiationDiff?.strategy || ''] || 'info') as any
})

function scoreClass(score: number): string {
  if (score >= 8) return 'score-high'
  if (score >= 6) return 'score-medium'
  return 'score-low'
}

function toggleExpand(id: string) {
  expandedProposalId.value = expandedProposalId.value === id ? '' : id
}

function handleSelectProposal(proposal: AgentProposal) {
  store.selectProposalWinner(proposal)
  ElMessage.success(`已选用 ${proposal.agent_type} 的方案`)
}

function handlePreviewWinner() {
  const nd = store.negotiationDiff
  if (!nd?.winner) {
    ElMessage.warning('请先选用一个方案')
    return
  }
  // Clear negotiation diff so DeployWorkbench's watcher triggers web preview
  store.negotiationDiff = null
}

function handleCloseNegotiationDiff() {
  store.negotiationDiff = null
}

// ===== Diff 解析 =====

interface DiffPair {
  type: 'context' | 'add' | 'remove' | 'header'
  left: { num: number; text: string } | null
  right: { num: number; text: string } | null
}

const totalAdditions = computed(() => {
  if (!store.diffData?.diffBlocks) return 0
  return store.diffData.diffBlocks.reduce((sum, b) => sum + b.additions, 0)
})

const totalDeletions = computed(() => {
  if (!store.diffData?.diffBlocks) return 0
  return store.diffData.diffBlocks.reduce((sum, b) => sum + b.deletions, 0)
})

function parseUnifiedDiff(lines: string[]): DiffPair[] {
  const pairs: DiffPair[] = []
  let oldNum = 1
  let newNum = 1

  for (const line of lines) {
    if (line.startsWith('@@')) {
      const match = line.match(/@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/)
      if (match) {
        oldNum = parseInt(match[1])
        newNum = parseInt(match[2])
      }
      pairs.push({
        type: 'header',
        left: { num: 0, text: line },
        right: { num: 0, text: line },
      })
    } else if (line.startsWith('-')) {
      pairs.push({
        type: 'remove',
        left: { num: oldNum++, text: line.substring(1) },
        right: null,
      })
    } else if (line.startsWith('+')) {
      pairs.push({
        type: 'add',
        left: null,
        right: { num: newNum++, text: line.substring(1) },
      })
    } else if (line.startsWith(' ')) {
      pairs.push({
        type: 'context',
        left: { num: oldNum++, text: line.substring(1) },
        right: { num: newNum++, text: line.substring(1) },
      })
    } else if (line.startsWith('---') || line.startsWith('+++')) {
      pairs.push({
        type: 'header',
        left: { num: 0, text: line },
        right: { num: 0, text: line },
      })
    } else {
      pairs.push({
        type: 'context',
        left: { num: oldNum++, text: line },
        right: { num: newNum++, text: line },
      })
    }
  }
  return pairs
}

const allDiffPairs = computed<DiffPair[]>(() => {
  const blocks = store.diffData?.diffBlocks
  if (!blocks || blocks.length === 0) return []
  const allLines: string[] = []
  for (const block of blocks) {
    allLines.push(...block.lines)
  }
  return parseUnifiedDiff(allLines)
})

const diffPairs = computed(() => {
  // Filter out header pairs for display
  return allDiffPairs.value.filter(p => p.type !== 'header')
})

const filteredPairs = computed(() => {
  if (!searchKeyword.value) return diffPairs.value
  const kw = searchKeyword.value.toLowerCase()
  return diffPairs.value.filter(p => {
    const leftText = p.left?.text?.toLowerCase() || ''
    const rightText = p.right?.text?.toLowerCase() || ''
    return leftText.includes(kw) || rightText.includes(kw)
  })
})

function escapeHtml(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function highlightText(text: string): string {
  const escaped = escapeHtml(text)
  if (!searchKeyword.value) return escaped
  const kw = searchKeyword.value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return escaped.replace(new RegExp(`(${kw})`, 'gi'), '<mark>$1</mark>')
}

// ===== 行内评论 =====
function addComment(idx: number, side: string) {
  const key = `${idx}-${side}`
  if (!(key in comments.value)) {
    comments.value[key] = ''
  }
}

// ===== 操作 =====
function handleAcceptAll() {
  ElMessageBox.confirm('确认接受所有代码变更？', '接受变更', {
    confirmButtonText: '确认接受',
    cancelButtonText: '取消',
    type: 'success',
  }).then(() => {
    ElMessage.success('已接受全部变更')
    emit('select', 'accept')
  }).catch(() => {})
}

function handleReject() {
  ElMessageBox.confirm('确认拒绝所有代码变更？此操作不可撤销。', '拒绝变更', {
    confirmButtonText: '确认拒绝',
    cancelButtonText: '取消',
    type: 'warning',
  }).then(() => {
    ElMessage.warning('已拒绝所有变更')
    emit('select', 'reject')
  }).catch(() => {})
}

function handleSendFeedback() {
  ElMessageBox.prompt('请输入修改意见', '发送修改意见', {
    confirmButtonText: '发送',
    cancelButtonText: '取消',
    inputType: 'textarea',
    inputPlaceholder: '请描述需要修改的内容...',
  }).then(({ value }) => {
    if (value) {
      ElMessage.success('修改意见已发送')
      emit('select', 'feedback:' + value)
    }
  }).catch(() => {})
}
</script>

<style scoped>
.diff-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

/* ===== Header ===== */
.diff-panel-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #e4e7ed;
  background: #fafafa;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.diff-file-info {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #303133;
}

.diff-filename {
  font-size: 14px;
  font-weight: 600;
}

.diff-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-family: 'Consolas', 'Monaco', monospace;
}

.stat-add {
  color: #67c23a;
  font-weight: 600;
}

.stat-del {
  color: #f56c6c;
  font-weight: 600;
}

.diff-summary-tag {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.diff-search {
  margin-left: auto;
}

/* ===== 双栏对比视图 ===== */
.diff-dual-view {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.diff-column {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.diff-column--old {
  border-right: 1px solid #ebeef5;
}

.diff-column-header {
  padding: 6px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #ebeef5;
  flex-shrink: 0;
}

.diff-column-body {
  flex: 1;
  overflow-y: auto;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.diff-row {
  display: flex;
  align-items: flex-start;
  position: relative;
  min-height: 22px;
  border-bottom: 1px solid #f5f5f5;
}

.diff-row:hover {
  background: #f5f7fa;
}

.diff-row--empty {
  background: #fafafa;
}

.diff-line-num {
  width: 44px;
  min-width: 44px;
  text-align: right;
  padding: 2px 8px 2px 4px;
  color: #c0c4cc;
  user-select: none;
  font-size: 11px;
}

.diff-line-type {
  width: 16px;
  min-width: 16px;
  text-align: center;
  padding: 2px 0;
  color: #909399;
  font-weight: 600;
  user-select: none;
}

.type-remove {
  color: #f56c6c;
}

.type-add {
  color: #67c23a;
}

.diff-line-text {
  flex: 1;
  padding: 2px 4px;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
}

.diff-line-text--empty {
  min-height: 22px;
}

.text-remove {
  background: #fef0f0;
  color: #c0392b;
}

.text-add {
  background: #f0f9eb;
  color: #1a7a1a;
}

/* ===== 行内评论按钮 ===== */
.diff-comment-btn {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
  width: 20px;
  height: 20px;
  border: none;
  background: #409eff;
  color: #fff;
  border-radius: 50%;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0.85;
  transition: opacity 0.15s;
  padding: 0;
}

.diff-comment-btn:hover {
  opacity: 1;
}

.diff-inline-comment {
  position: absolute;
  right: 32px;
  top: 2px;
  width: 200px;
  z-index: 10;
}

/* ===== 搜索高亮 ===== */
:deep(mark) {
  background: #ffd54f;
  color: inherit;
  border-radius: 2px;
  padding: 0 2px;
}

/* ===== Raw diff ===== */
.diff-raw {
  flex: 1;
  overflow-y: auto;
  padding: 12px 16px;
}

.diff-raw pre {
  margin: 0;
  background: #1e1e1e;
  color: #d4d4d4;
  border-radius: 6px;
  padding: 12px 16px;
  font-size: 13px;
  line-height: 1.5;
  overflow-x: auto;
}

.diff-raw code {
  background: none;
  color: inherit;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
}

/* ===== 操作栏 ===== */
.diff-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-top: 1px solid #ebeef5;
  background: #fafafa;
  flex-shrink: 0;
}

/* ===== 空状态 ===== */
.diff-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* ===== 协商方案对比 ===== */
.negotiate-header {
  padding: 12px 16px;
  border-bottom: 1px solid #e4e7ed;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  flex-shrink: 0;
}

.negotiate-header-info {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.negotiate-title {
  font-size: 15px;
  font-weight: 600;
}

.negotiate-task {
  font-size: 12px;
  opacity: 0.85;
  line-height: 1.4;
  max-height: 2.8em;
  overflow: hidden;
}

/* 评分表 */
.score-table-wrapper {
  overflow-x: auto;
  border-bottom: 1px solid #ebeef5;
  flex-shrink: 0;
}

.score-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.score-table th {
  padding: 8px 12px;
  background: #f5f7fa;
  text-align: left;
  font-weight: 600;
  color: #606266;
  border-bottom: 1px solid #ebeef5;
  white-space: nowrap;
}

.score-table td {
  padding: 8px 12px;
  border-bottom: 1px solid #f0f0f0;
  color: #303133;
}

.score-row-winner {
  background: #f0f9eb;
}

.score-agent {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}

.agent-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.score-overall {
  text-align: center;
}

.score-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
}

.score-badge--sm {
  padding: 1px 6px;
  font-size: 11px;
}

.score-high {
  background: #67c23a;
}

.score-medium {
  background: #e6a23c;
}

.score-low {
  background: #f56c6c;
}

/* 方案卡片 */
.proposal-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.proposal-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 12px;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.proposal-card:hover {
  border-color: #c0c4cc;
}

.proposal-card--selected {
  border-color: #409eff;
  box-shadow: 0 0 0 1px #409eff33;
}

.proposal-card--winner {
  border-color: #67c23a;
  background: #f0f9eb;
  box-shadow: 0 0 0 1px #67c23a33;
}

.proposal-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.proposal-agent {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
}

.proposal-output {
  max-height: 120px;
  overflow: hidden;
  position: relative;
  margin-bottom: 8px;
}

.proposal-output--expanded {
  max-height: none;
}

.proposal-output pre {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
  background: #f8f9fa;
  padding: 8px 10px;
  border-radius: 4px;
  max-height: 120px;
  overflow-y: auto;
}

.proposal-output--expanded pre {
  max-height: none;
}

.proposal-card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.proposal-reasoning {
  margin-top: 8px;
  padding: 8px 10px;
  background: #fdf6ec;
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #909399;
}

.reasoning-label {
  font-weight: 600;
  color: #606266;
}
</style>