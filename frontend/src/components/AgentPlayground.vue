<template>
  <el-dialog
    v-model="dialogVisible"
    title="Agent Playground"
    width="900px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div class="playground-container">
      <div class="playground-main">
        <div class="control-bar">
          <div class="agent-selector">
            <span class="control-label">Agent</span>
            <el-select
              v-model="selectedAgent"
              placeholder="选择 Agent"
              size="default"
              style="width: 200px"
            >
              <el-option
                v-for="(desc, type) in agents"
                :key="type"
                :label="type"
                :value="type"
              >
                <span style="display: flex; align-items: center; gap: 8px">
                  <span
                    class="agent-dot"
                    :style="{ background: getAgentColor(type) }"
                  />
                  {{ type }}
                </span>
              </el-option>
            </el-select>
          </div>
        </div>

        <div class="prompt-section">
          <div class="section-label">提示词</div>
          <el-input
            v-model="prompt"
            type="textarea"
            :rows="4"
            placeholder="输入你的测试提示词..."
          />
        </div>

        <div class="config-section">
          <div class="config-header" @click="configExpanded = !configExpanded">
            <div class="section-label">
              <el-icon><Setting /></el-icon>
              配置参数
            </div>
            <el-icon class="expand-icon" :class="{ rotated: configExpanded }">
              <ArrowDown />
            </el-icon>
          </div>
          <el-collapse-transition>
            <div v-show="configExpanded" class="config-body">
              <div class="config-row">
                <span class="config-key">Temperature</span>
                <el-slider
                  v-model="config.temperature"
                  :min="0"
                  :max="2"
                  :step="0.1"
                  :show-input="true"
                  size="small"
                  style="width: 200px"
                />
              </div>
              <div class="config-row">
                <span class="config-key">Max Tokens</span>
                <el-input-number
                  v-model="config.max_tokens"
                  :min="1"
                  :max="32768"
                  :step="256"
                  size="small"
                />
              </div>
              <div class="config-row">
                <span class="config-key">Timeout (s)</span>
                <el-input-number
                  v-model="config.timeout"
                  :min="1"
                  :max="300"
                  :step="5"
                  size="small"
                />
              </div>
            </div>
          </el-collapse-transition>
        </div>

        <div class="action-bar">
          <el-button
            type="primary"
            :loading="running"
            :disabled="!selectedAgent || !prompt.trim()"
            @click="runPlayground"
          >
            <el-icon v-if="!running"><VideoPlay /></el-icon>
            运行
          </el-button>
          <el-button @click="clearInput" :disabled="running">清空</el-button>
        </div>

        <div v-if="response" class="response-section">
          <div class="response-header">
            <span class="section-label">响应结果</span>
            <div class="response-actions">
              <el-button size="small" text @click="copyResponse">
                <el-icon><CopyDocument /></el-icon>
                复制
              </el-button>
            </div>
          </div>

          <div class="response-meta">
            <div class="meta-item">
              <el-tag size="small" type="info">耗时</el-tag>
              <span>{{ formatDuration(response.execution_time_ms) }}</span>
            </div>
            <div v-if="response.token_usage" class="meta-item">
              <el-tag size="small" type="warning">Token</el-tag>
              <span>{{ formatTokens(response.token_usage) }}</span>
            </div>
          </div>

          <div class="response-content">
            <pre class="response-text">{{ response.response }}</pre>
          </div>
        </div>

        <div v-else-if="!running" class="response-placeholder">
          <el-empty description="运行 Agent 查看结果" :image-size="60" />
        </div>
      </div>

      <div class="playground-sidebar">
        <div class="sidebar-header">
          <span class="section-label">测试历史</span>
          <el-button size="small" text @click="clearHistory" :disabled="history.length === 0">
            清空
          </el-button>
        </div>

        <div class="history-list">
          <div
            v-for="item in history"
            :key="item.id"
            class="history-item"
            :class="{ active: activeHistoryId === item.id }"
            @click="selectHistory(item)"
          >
            <div class="history-header">
              <el-tag size="small" :color="getAgentColor(item.agentType)" effect="dark">
                {{ item.agentType }}
              </el-tag>
              <span class="history-time">{{ formatTime(item.timestamp) }}</span>
            </div>
            <div class="history-prompt">{{ truncate(item.prompt, 60) }}</div>
            <div class="history-meta">
              <span>{{ formatDuration(item.executionTimeMs) }}</span>
              <span v-if="item.tokenUsage">{{ formatTokens(item.tokenUsage) }}</span>
            </div>
          </div>

          <div v-if="history.length === 0" class="history-empty">
            <el-empty description="暂无测试记录" :image-size="40" />
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">关闭</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Setting, ArrowDown, VideoPlay, CopyDocument } from '@element-plus/icons-vue'
import * as api from '@/api'
import { agentColors } from '@/constants/agentColors'
import type { PlaygroundResult, PlaygroundHistoryItem, AgentType } from '@/types'

const props = defineProps<{
  visible: boolean
  agentType?: string
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  close: []
}>()

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const agents = ref<AgentType>({})
const selectedAgent = ref('')
const prompt = ref('')
const running = ref(false)
const configExpanded = ref(false)
const response = ref<PlaygroundResult | null>(null)
const activeHistoryId = ref('')
const config = reactive({
  temperature: 0.7,
  max_tokens: 2048,
  timeout: 60,
})

const history = ref<PlaygroundHistoryItem[]>([])

watch(() => props.visible, (val) => {
  if (val) {
    loadAgents()
    if (props.agentType) {
      selectedAgent.value = props.agentType
    }
  }
})

function getAgentColor(type: string): string {
  return agentColors[type] || '#409eff'
}

function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2)
}

async function loadAgents() {
  try {
    agents.value = await api.fetchAgents()
  } catch {
    agents.value = {}
  }
}

async function runPlayground() {
  if (!selectedAgent.value || !prompt.value.trim()) return

  running.value = true
  response.value = null

  try {
    const result = await api.testAgentInPlayground(
      selectedAgent.value,
      prompt.value.trim(),
      { ...config },
    )
    response.value = result

    const historyItem: PlaygroundHistoryItem = {
      id: generateId(),
      agentType: selectedAgent.value,
      prompt: prompt.value.trim(),
      response: result.response,
      executionTimeMs: result.execution_time_ms,
      tokenUsage: result.token_usage,
      timestamp: new Date().toISOString(),
    }
    history.value.unshift(historyItem)
    activeHistoryId.value = historyItem.id
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '运行失败')
  } finally {
    running.value = false
  }
}

function clearInput() {
  prompt.value = ''
  response.value = null
}

function copyResponse() {
  if (response.value?.response) {
    navigator.clipboard.writeText(response.value.response).then(() => {
      ElMessage.success('已复制到剪贴板')
    })
  }
}

function clearHistory() {
  history.value = []
  activeHistoryId.value = ''
}

function selectHistory(item: PlaygroundHistoryItem) {
  selectedAgent.value = item.agentType
  prompt.value = item.prompt
  activeHistoryId.value = item.id
  response.value = {
    type: item.agentType,
    prompt: item.prompt,
    response: item.response,
    execution_time_ms: item.executionTimeMs,
    token_usage: item.tokenUsage,
  }
}

function handleClose() {
  emit('update:visible', false)
  emit('close')
}

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(2)}s`
}

function formatTokens(count: number): string {
  if (count >= 1000) return `${(count / 1000).toFixed(1)}K`
  return String(count)
}

function formatTime(iso: string): string {
  const d = new Date(iso)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function truncate(text: string, max: number): string {
  if (text.length <= max) return text
  return text.slice(0, max) + '...'
}
</script>

<style scoped>
.playground-container {
  display: flex;
  gap: 20px;
  min-height: 480px;
}

.playground-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.control-bar {
  display: flex;
  align-items: center;
  gap: 16px;
}

.agent-selector {
  display: flex;
  align-items: center;
  gap: 8px;
}

.control-label {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  white-space: nowrap;
}

.agent-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.section-label {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  display: flex;
  align-items: center;
  gap: 6px;
}

.prompt-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.config-section {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  overflow: hidden;
}

.config-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  cursor: pointer;
  background: #fafbfc;
  transition: background 0.2s;
}

.config-header:hover {
  background: #f0f2f5;
}

.expand-icon {
  font-size: 12px;
  transition: transform 0.2s;
  color: #909399;
}

.expand-icon.rotated {
  transform: rotate(180deg);
}

.config-body {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.config-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.config-key {
  font-size: 13px;
  color: #606266;
  white-space: nowrap;
}

.action-bar {
  display: flex;
  gap: 10px;
}

.response-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
  min-height: 0;
}

.response-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.response-actions {
  display: flex;
  gap: 4px;
}

.response-meta {
  display: flex;
  gap: 16px;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #606266;
}

.response-content {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background: #fafbfc;
  max-height: 250px;
  overflow-y: auto;
}

.response-text {
  margin: 0;
  padding: 14px;
  font-size: 13px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-word;
}

.response-placeholder {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.playground-sidebar {
  width: 240px;
  flex-shrink: 0;
  border-left: 1px solid #ebeef5;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  max-height: 380px;
}

.history-item {
  padding: 10px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.history-item:hover {
  border-color: #c6e2ff;
  background: #ecf5ff;
}

.history-item.active {
  border-color: #409eff;
  background: #ecf5ff;
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.history-time {
  font-size: 11px;
  color: #909399;
}

.history-prompt {
  font-size: 12px;
  color: #606266;
  line-height: 1.4;
  margin-bottom: 6px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.history-meta {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: #909399;
}

.history-empty {
  padding: 20px 0;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>