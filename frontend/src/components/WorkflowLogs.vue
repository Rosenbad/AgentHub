<template>
  <div class="workflow-logs" ref="containerRef">
    <div class="logs-toolbar">
      <div class="toolbar-left">
        <span class="toolbar-title">
          <el-icon><Document /></el-icon>
          执行日志
        </span>
        <el-tag size="small" type="info">{{ filteredLogs.length }} 条</el-tag>
      </div>
      <div class="toolbar-right">
        <el-input
          v-model="searchKeyword"
          size="small"
          placeholder="搜索日志..."
          :prefix-icon="Search"
          clearable
          class="search-input"
        />
        <el-select
          v-model="levelFilter"
          size="small"
          placeholder="日志级别"
          class="level-select"
          multiple
          collapse-tags
          collapse-tags-tooltip
        >
          <el-option label="DEBUG" value="debug" />
          <el-option label="INFO" value="info" />
          <el-option label="WARN" value="warn" />
          <el-option label="ERROR" value="error" />
          <el-option label="SUCCESS" value="success" />
        </el-select>
        <el-tooltip content="清空日志" placement="top">
          <el-button size="small" text @click="clearLogs" :icon="Delete" />
        </el-tooltip>
        <el-tooltip content="导出日志" placement="top">
          <el-button size="small" text @click="exportLogs" :icon="Download" />
        </el-tooltip>
        <el-tooltip :content="autoScroll ? '暂停自动滚动' : '开启自动滚动'" placement="top">
          <el-button
            size="small"
            text
            @click="toggleAutoScroll"
            :icon="Bottom"
            :type="autoScroll ? 'primary' : ''"
          />
        </el-tooltip>
      </div>
    </div>

    <div class="logs-container" ref="logsContainerRef">
      <div
        v-for="(log, index) in filteredLogs"
        :key="index"
        class="log-line"
        :class="`log-${log.level}`"
      >
        <span class="log-line-number">{{ index + 1 }}</span>
        <span class="log-timestamp">{{ formatTimestamp(log.timestamp) }}</span>
        <span class="log-level-badge">{{ log.level.toUpperCase() }}</span>
        <span class="log-source" v-if="log.source">[{{ log.source }}]</span>
        <span class="log-message" v-html="highlightKeyword(log.message)"></span>
      </div>

      <div v-if="filteredLogs.length === 0" class="logs-empty">
        <el-empty
          v-if="searchKeyword || levelFilter.length > 0"
          description="没有匹配的日志"
          :image-size="60"
        />
        <el-empty v-else description="暂无日志输出" :image-size="60">
          <template #image>
            <div class="empty-icon">
              <el-icon><Document /></el-icon>
            </div>
          </template>
        </el-empty>
      </div>
    </div>

    <div class="logs-footer">
      <div class="footer-left">
        <span class="footer-info">
          共 {{ filteredLogs.length }} 条日志
          <span v-if="searchKeyword || levelFilter.length > 0">
            (已过滤)
          </span>
        </span>
      </div>
      <div class="footer-right">
        <span class="scroll-status">
          <el-icon v-if="autoScroll"><Bottom /></el-icon>
          <el-icon v-else><Top /></el-icon>
          {{ autoScroll ? '自动滚动' : '已暂停' }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted } from 'vue'
import { Search, Delete, Download, Bottom, Top, Document } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

export interface LogEntry {
  timestamp: Date | string
  level: 'debug' | 'info' | 'warn' | 'error' | 'success'
  message: string
  source?: string
}

const props = withDefaults(defineProps<{
  logs?: LogEntry[]
  autoScroll?: boolean
  maxLogs?: number
}>(), {
  logs: () => [],
  autoScroll: true,
  maxLogs: 5000,
})

const emit = defineEmits<{
  'update:autoScroll': [value: boolean]
  'clear': []
  'export': [content: string]
}>()

const containerRef = ref<HTMLElement | null>(null)
const logsContainerRef = ref<HTMLElement | null>(null)

const searchKeyword = ref('')
const levelFilter = ref<string[]>([])
const autoScroll = ref(props.autoScroll)

const filteredLogs = computed(() => {
  let result = [...props.logs]

  if (levelFilter.value.length > 0) {
    result = result.filter(log => levelFilter.value.includes(log.level))
  }

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase()
    result = result.filter(log =>
      log.message.toLowerCase().includes(keyword) ||
      (log.source && log.source.toLowerCase().includes(keyword))
    )
  }

  return result.slice(-props.maxLogs)
})

function formatTimestamp(timestamp: Date | string): string {
  const date = timestamp instanceof Date ? timestamp : new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

function escapeHtml(text: string): string {
  const map: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;',
  }
  return text.replace(/[&<>"']/g, m => map[m])
}

function highlightKeyword(message: string): string {
  const escaped = escapeHtml(message)

  if (!searchKeyword.value.trim()) {
    return escaped
  }

  const keyword = searchKeyword.value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const regex = new RegExp(`(${keyword})`, 'gi')
  return escaped.replace(regex, '<mark class="log-highlight">$1</mark>')
}

function toggleAutoScroll() {
  autoScroll.value = !autoScroll.value
  emit('update:autoScroll', autoScroll.value)
}

function scrollToBottom() {
  if (!logsContainerRef.value || !autoScroll.value) return

  nextTick(() => {
    if (logsContainerRef.value) {
      logsContainerRef.value.scrollTop = logsContainerRef.value.scrollHeight
    }
  })
}

function clearLogs() {
  emit('clear')
  ElMessage.success('日志已清空')
}

function exportLogs() {
  const content = filteredLogs.value
    .map(log => {
      const time = formatTimestamp(log.timestamp)
      const level = log.level.toUpperCase().padEnd(5)
      const source = log.source ? `[${log.source}] ` : ''
      return `[${time}] ${level} ${source}${log.message}`
    })
    .join('\n')

  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `workflow-logs-${new Date().toISOString().slice(0, 10)}.txt`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)

  ElMessage.success('日志已导出')
  emit('export', content)
}

watch(() => props.logs.length, () => {
  scrollToBottom()
})

watch(autoScroll, (val) => {
  if (val) {
    scrollToBottom()
  }
})

onMounted(() => {
  scrollToBottom()
})
</script>

<style scoped>
.workflow-logs {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #1e1e1e;
  border-radius: 8px;
  overflow: hidden;
}

.logs-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #252526;
  border-bottom: 1px solid #3c3c3c;
  flex-shrink: 0;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.toolbar-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #cccccc;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-input {
  width: 150px;
}

.search-input :deep(.el-input__wrapper) {
  background: #3c3c3c;
  border: none;
  box-shadow: none;
}

.search-input :deep(.el-input__inner) {
  color: #cccccc;
}

.search-input :deep(.el-input__prefix) {
  color: #808080;
}

.level-select {
  width: 120px;
}

.level-select :deep(.el-select__wrapper) {
  background: #3c3c3c;
  border: none;
  box-shadow: none;
  min-height: 28px;
}

.level-select :deep(.el-select__tags) {
  max-width: 80px !important;
}

.level-select :deep(.el-select__tags-text) {
  color: #cccccc;
  font-size: 11px;
}

.logs-container {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.log-line {
  display: flex;
  align-items: flex-start;
  padding: 2px 12px;
  transition: background 0.1s;
}

.log-line:hover {
  background: rgba(255, 255, 255, 0.04);
}

.log-line-number {
  width: 40px;
  min-width: 40px;
  color: #6e7681;
  text-align: right;
  padding-right: 12px;
  user-select: none;
  font-size: 11px;
}

.log-timestamp {
  width: 70px;
  min-width: 70px;
  color: #808080;
  margin-right: 8px;
}

.log-level-badge {
  width: 50px;
  min-width: 50px;
  font-weight: 600;
  margin-right: 8px;
}

.log-info .log-level-badge { color: #c9d1d9; }
.log-warn .log-level-badge { color: #e6a23c; }
.log-error .log-level-badge { color: #f85149; }
.log-success .log-level-badge { color: #7ee787; }
.log-debug .log-level-badge { color: #8b949e; }

.log-source {
  color: #9c27b0;
  margin-right: 8px;
  font-size: 11px;
}

.log-message {
  flex: 1;
  color: #c9d1d9;
  word-break: break-all;
  white-space: pre-wrap;
}

.log-info .log-message { color: #c9d1d9; }
.log-warn .log-message { color: #e6a23c; }
.log-error .log-message { color: #f85149; }
.log-success .log-message { color: #7ee787; }
.log-debug .log-message { color: #8b949e; }

:deep(.log-highlight) {
  background: #ffd54f;
  color: #1e1e1e;
  border-radius: 2px;
  padding: 0 2px;
}

.logs-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 40px;
}

.empty-icon {
  font-size: 40px;
  color: #4a4a4a;
}

.logs-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 12px;
  background: #252526;
  border-top: 1px solid #3c3c3c;
  flex-shrink: 0;
}

.footer-info {
  font-size: 11px;
  color: #808080;
}

.scroll-status {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #808080;
}

.scroll-status .el-icon {
  font-size: 12px;
}
</style>
