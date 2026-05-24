<template>
  <el-dialog
    v-model="visible"
    :title="cardData?.title || '操作预览'"
    width="720px"
    :close-on-click-modal="false"
    class="sandbox-preview-dialog"
    @close="handleClose"
  >
    <div v-if="loading" class="loading-container">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>正在分析代码...</span>
    </div>

    <div v-else-if="cardData" class="preview-content">
      <!-- 警告提示 -->
      <el-alert
        v-if="cardData.warnings?.length"
        type="warning"
        :closable="false"
        show-icon
        class="warnings-alert"
      >
        <template #title>
          <span>检测到 {{ cardData.warnings.length }} 条警告</span>
        </template>
        <ul class="warnings-list">
          <li v-for="(warning, idx) in cardData.warnings" :key="idx">{{ warning }}</li>
        </ul>
      </el-alert>

      <!-- 风险概述 -->
      <div class="risk-summary">
        <div class="summary-header">
          <span class="summary-title">{{ cardData.subtitle }}</span>
          <el-tag
            :style="{
              backgroundColor: riskBadge.bgColor,
              color: riskBadge.color,
              borderColor: riskBadge.color
            }"
          >
            {{ riskBadge.label }}
          </el-tag>
        </div>
        <div class="summary-stats">
          <div class="stat-item critical" v-if="cardData.summary.risk_breakdown.critical > 0">
            <span class="stat-value">{{ cardData.summary.risk_breakdown.critical }}</span>
            <span class="stat-label">致命</span>
          </div>
          <div class="stat-item high" v-if="cardData.summary.risk_breakdown.high > 0">
            <span class="stat-value">{{ cardData.summary.risk_breakdown.high }}</span>
            <span class="stat-label">高危</span>
          </div>
          <div class="stat-item medium" v-if="cardData.summary.risk_breakdown.medium > 0">
            <span class="stat-value">{{ cardData.summary.risk_breakdown.medium }}</span>
            <span class="stat-label">中等</span>
          </div>
          <div class="stat-item low" v-if="cardData.summary.risk_breakdown.low > 0">
            <span class="stat-value">{{ cardData.summary.risk_breakdown.low }}</span>
            <span class="stat-label">低风险</span>
          </div>
        </div>
        <div class="execution-summary">{{ cardData.execution_summary }}</div>
      </div>

      <!-- 操作列表 -->
      <div class="operations-list">
        <!-- 致命操作 -->
        <div v-if="cardData.operations.critical?.length" class="operation-group critical">
          <div class="group-header">
            <span class="group-icon">🔴</span>
            <span class="group-title">致命风险操作</span>
            <span class="group-count">{{ cardData.operations.critical.length }}</span>
          </div>
          <div class="group-items">
            <div
              v-for="op in cardData.operations.critical"
              :key="op.id"
              class="operation-item"
            >
              <div class="op-header">
                <span class="op-line">行 {{ op.line_number }}</span>
                <span class="op-type">{{ op.operation_type }}</span>
              </div>
              <pre class="op-code"><code v-html="highlightDangerous(op.code_snippet)"></code></pre>
              <div class="op-description">{{ op.description }}</div>
              <div v-if="op.safe_alternative" class="op-alternative">
                <el-icon><InfoFilled /></el-icon>
                <span>安全建议: {{ op.safe_alternative }}</span>
              </div>
              <div class="op-confirm">
                <el-checkbox
                  v-model="confirmedOps"
                  :label="op.id"
                  :true-value="op.id"
                >
                  我已了解风险，确认执行
                </el-checkbox>
              </div>
            </div>
          </div>
        </div>

        <!-- 高危操作 -->
        <div v-if="cardData.operations.high?.length" class="operation-group high">
          <div class="group-header">
            <span class="group-icon">🟠</span>
            <span class="group-title">高危操作</span>
            <span class="group-count">{{ cardData.operations.high.length }}</span>
          </div>
          <div class="group-items">
            <div
              v-for="op in cardData.operations.high"
              :key="op.id"
              class="operation-item"
            >
              <div class="op-header">
                <span class="op-line">行 {{ op.line_number }}</span>
                <span class="op-type">{{ op.operation_type }}</span>
              </div>
              <pre class="op-code"><code v-html="highlightDangerous(op.code_snippet)"></code></pre>
              <div class="op-description">{{ op.description }}</div>
              <div v-if="op.safe_alternative" class="op-alternative">
                <el-icon><InfoFilled /></el-icon>
                <span>安全建议: {{ op.safe_alternative }}</span>
              </div>
              <div class="op-confirm">
                <el-checkbox
                  v-model="confirmedOps"
                  :label="op.id"
                  :true-value="op.id"
                >
                  确认此操作
                </el-checkbox>
              </div>
            </div>
          </div>
        </div>

        <!-- 中等风险 -->
        <div v-if="cardData.operations.medium?.length" class="operation-group medium">
          <div class="group-header">
            <span class="group-icon">🟡</span>
            <span class="group-title">网络请求</span>
            <span class="group-count">{{ cardData.operations.medium.length }}</span>
          </div>
          <div class="group-items">
            <div
              v-for="op in cardData.operations.medium"
              :key="op.id"
              class="operation-item"
            >
              <div class="op-header">
                <span class="op-line">行 {{ op.line_number }}</span>
                <span class="op-type">{{ op.operation_type }}</span>
              </div>
              <pre class="op-code"><code>{{ op.code_snippet }}</code></pre>
              <div class="op-description">{{ op.description }}</div>
            </div>
          </div>
        </div>

        <!-- 低风险 -->
        <div v-if="cardData.operations.low?.length" class="operation-group low">
          <div class="group-header">
            <span class="group-icon">🟢</span>
            <span class="group-title">普通操作</span>
            <span class="group-count">{{ cardData.operations.low.length }}</span>
          </div>
          <div class="group-items compact">
            <div
              v-for="op in cardData.operations.low"
              :key="op.id"
              class="operation-item-compact"
            >
              <span class="op-line">行 {{ op.line_number }}</span>
              <span class="op-type">{{ op.operation_type }}</span>
              <code class="op-code-inline">{{ truncateCode(op.code_snippet) }}</code>
            </div>
          </div>
        </div>

        <!-- 无危险操作 -->
        <div v-if="cardData.summary.total_operations === 0" class="no-operations">
          <el-icon size="48"><CircleCheckFilled /></el-icon>
          <span>代码安全，未检测到危险操作</span>
        </div>
      </div>

      <!-- 执行状态 -->
      <div v-if="executing" class="execution-status">
        <el-divider />
        <div class="status-header">
          <el-icon class="is-loading"><Loading /></el-icon>
          <span>正在执行...</span>
        </div>
        <div class="output-container">
          <pre class="output">{{ executionOutput }}</pre>
        </div>
      </div>

      <!-- 执行结果 -->
      <div v-if="executionResult" class="execution-result">
        <el-divider />
        <div class="result-header" :class="executionResult.status">
          <el-icon v-if="executionResult.status === 'completed'" color="#67C23A">
            <CircleCheckFilled />
          </el-icon>
          <el-icon v-else color="#F56C6C">
            <CircleCloseFilled />
          </el-icon>
          <span>执行{{ executionResult.status === 'completed' ? '完成' : '失败' }}</span>
          <span class="execution-time">{{ executionResult.execution_time.toFixed(2) }}s</span>
        </div>
        <div v-if="executionResult.stdout" class="output-section">
          <div class="output-label">标准输出:</div>
          <pre class="output stdout">{{ executionResult.stdout }}</pre>
        </div>
        <div v-if="executionResult.stderr" class="output-section">
          <div class="output-label error">标准错误:</div>
          <pre class="output stderr">{{ executionResult.stderr }}</pre>
        </div>
        <div v-if="executionResult.error_message" class="error-message">
          {{ executionResult.error_message }}
        </div>
      </div>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <div class="footer-left">
          <el-checkbox
            v-if="cardData?.operations.critical?.length || cardData?.operations.high?.length"
            v-model="selectAllConfirmed"
            @change="handleSelectAll"
          >
            全选确认
          </el-checkbox>
        </div>
        <div class="footer-right">
          <el-button @click="handleClose">取消</el-button>
          <el-button
            v-if="!executionResult"
            type="primary"
            :loading="executing"
            :disabled="!canExecute"
            @click="handleExecute"
          >
            {{ cardData?.ui?.confirm_button_text || '执行' }}
          </el-button>
          <el-button v-else type="primary" @click="handleClose">
            关闭
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { Loading, InfoFilled, CircleCheckFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  analyzeOperations,
  generatePreviewCard,
  executeCode,
  executeCodeStream,
} from '@/api/sandbox'
import type {
  PreviewCardResponse,
  ExecutionResponse,
  AnalyzeResponse,
} from '@/types/sandbox'
import { RISK_LABELS } from '@/types/sandbox'

const props = defineProps<{
  modelValue: boolean
  code: string
  language?: string
  agentType?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'executed', result: ExecutionResponse): void
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const loading = ref(false)
const executing = ref(false)
const analyzing = ref<AnalyzeResponse | null>(null)
const cardData = ref<PreviewCardResponse | null>(null)
const confirmedOps = ref<string[]>([])
const selectAllConfirmed = ref(false)
const executionOutput = ref('')
const executionResult = ref<ExecutionResponse | null>(null)

const riskBadge = computed(() => {
  if (!cardData.value) return RISK_LABELS.LOW
  return RISK_LABELS[cardData.value.summary.overall_risk_level] || RISK_LABELS.LOW
})

const canExecute = computed(() => {
  if (!cardData.value) return false

  const criticalOps = cardData.value.operations.critical || []
  const highOps = cardData.value.operations.high || []

  const requiredConfirm = [...criticalOps, ...highOps]
  const allConfirmed = requiredConfirm.every((op) => confirmedOps.value.includes(op.id))

  return allConfirmed || cardData.value.summary.can_auto_execute
})

watch(
  () => props.modelValue,
  async (newVal) => {
    if (newVal && props.code) {
      await loadPreview()
    }
  }
)

async function loadPreview() {
  loading.value = true
  confirmedOps.value = []
  selectAllConfirmed.value = false
  executionResult.value = null
  executionOutput.value = ''

  try {
    analyzing.value = await analyzeOperations(
      props.code,
      props.language || 'python',
      props.agentType
    )

    cardData.value = await generatePreviewCard(analyzing.value.operations)

    const criticalOps = cardData.value.operations.critical || []
    const highOps = cardData.value.operations.high || []

    confirmedOps.value = [...criticalOps, ...highOps]
      .filter((op) => !op.requires_confirmation)
      .map((op) => op.id)

    selectAllConfirmed.value = [...criticalOps, ...highOps].every((op) =>
      confirmedOps.value.includes(op.id)
    )
  } catch (error) {
    console.error('加载预览失败:', error)
    ElMessage.error('加载预览失败')
    visible.value = false
  } finally {
    loading.value = false
  }
}

function handleSelectAll(val: boolean) {
  if (!cardData.value) return

  const criticalOps = cardData.value.operations.critical || []
  const highOps = cardData.value.operations.high || []

  if (val) {
    confirmedOps.value = [
      ...new Set([
        ...confirmedOps.value,
        ...criticalOps.map((op) => op.id),
        ...highOps.map((op) => op.id),
      ]),
    ]
  } else {
    confirmedOps.value = confirmedOps.value.filter((id) => {
      return ![...criticalOps, ...highOps].some((op) => op.id === id)
    })
  }
}

async function handleExecute() {
  executing.value = true
  executionResult.value = null
  executionOutput.value = ''

  try {
    await executeCodeStream(
      props.code,
      props.language || 'python',
      props.agentType || 'code',
      {
        onAnalysis: (data) => {
          executionOutput.value += `[分析] 风险级别: ${data.risk_level}, 操作数: ${data.total_operations}\n`
        },
        onExecutionStart: (data) => {
          executionOutput.value += `[执行] 使用 ${data.executor} 执行器\n`
        },
        onOutput: (line) => {
          executionOutput.value += line + '\n'
          // 自动滚底
          setTimeout(() => {
            const container = document.querySelector('.output-container pre')
            if (container) container.scrollTop = container.scrollHeight
          }, 0)
        },
        onStderr: (line) => {
          executionOutput.value += `[stderr] ${line}\n`
        },
        onExit: (data) => {
          executionResult.value = {
            status: data.exit_code === 0 ? 'completed' : 'failed',
            stdout: executionOutput.value,
            stderr: '',
            exit_code: data.exit_code,
            execution_time: data.execution_time,
            error_message: null,
            container_id: data.container_id || null,
            docker_available: true,
            metadata: { executor: data.executor },
          }
          if (data.exit_code === 0) {
            ElMessage.success('代码执行成功')
          } else {
            ElMessage.error(`执行失败，退出码: ${data.exit_code}`)
          }
          emit('executed', executionResult.value)
        },
        onError: (msg) => {
          executionOutput.value += `[错误] ${msg}\n`
          if (!executionResult.value) {
            executionResult.value = {
              status: 'failed',
              stdout: '',
              stderr: msg,
              exit_code: -1,
              execution_time: 0,
              error_message: msg,
              container_id: null,
              docker_available: true,
              metadata: {},
            }
          }
        },
        onDone: () => {
          executing.value = false
        },
      },
      { autoApproveSafe: true }
    )
  } catch (error: any) {
    console.error('执行失败:', error)
    ElMessage.error(error.message || '执行失败')
    executing.value = false
  }
}

function handleClose() {
  visible.value = false
}

function highlightDangerous(code: string): string {
  const dangerous = [
    'os.system', 'subprocess', 'eval', 'exec', '__import__',
    'open', 'shutil', 'requests', 'rm -rf', 'delete', 'drop',
  ]

  let result = code
  for (const keyword of dangerous) {
    const regex = new RegExp(`(${keyword})`, 'gi')
    result = result.replace(regex, '<span class="dangerous">$1</span>')
  }

  return result
}

function truncateCode(code: string, maxLen = 60): string {
  if (code.length <= maxLen) return code
  return code.substring(0, maxLen) + '...'
}
</script>

<style scoped>
.sandbox-preview-dialog :deep(.el-dialog__body) {
  padding: 16px 20px;
  max-height: 70vh;
  overflow-y: auto;
}

.loading-container {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px;
  color: var(--el-text-color-regular);
}

.preview-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.warnings-alert {
  margin-bottom: 0;
}

.warnings-list {
  margin: 8px 0 0 0;
  padding-left: 20px;
  font-size: 13px;
}

.warnings-list li {
  margin-bottom: 4px;
}

.risk-summary {
  background: var(--el-fill-color-light);
  border-radius: 8px;
  padding: 16px;
}

.summary-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.summary-title {
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.summary-stats {
  display: flex;
  gap: 16px;
  margin-bottom: 12px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 16px;
  font-size: 13px;
}

.stat-item.critical {
  background: #FEE2E2;
  color: #DC2626;
}

.stat-item.high {
  background: #FFEDD5;
  color: #EA580C;
}

.stat-item.medium {
  background: #FEF9C3;
  color: #CA8A04;
}

.stat-item.low {
  background: #DCFCE7;
  color: #16A34A;
}

.stat-value {
  font-weight: 600;
  font-size: 16px;
}

.execution-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.operations-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.operation-group {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  overflow: hidden;
}

.operation-group.critical {
  border-color: #FECACA;
}

.operation-group.high {
  border-color: #FED7AA;
}

.operation-group.medium {
  border-color: #FEF08A;
}

.group-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.group-icon {
  font-size: 16px;
}

.group-title {
  font-weight: 500;
  flex: 1;
}

.group-count {
  background: var(--el-fill-color);
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.group-items {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.group-items.compact {
  gap: 8px;
}

.operation-item {
  padding: 12px;
  background: white;
  border-radius: 6px;
  border: 1px solid var(--el-border-color-lighter);
}

.op-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 12px;
}

.op-line {
  color: var(--el-text-color-secondary);
}

.op-type {
  background: var(--el-fill-color);
  padding: 2px 6px;
  border-radius: 4px;
  color: var(--el-text-color-secondary);
}

.op-code {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 10px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-family: 'Consolas', 'Monaco', monospace;
  overflow-x: auto;
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
}

.op-code :deep(.dangerous) {
  color: #ff6b6b;
  font-weight: 600;
}

.op-description {
  margin-top: 8px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.op-alternative {
  margin-top: 8px;
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 8px;
  background: #EFF6FF;
  border-radius: 4px;
  font-size: 12px;
  color: #3B82F6;
}

.op-alternative .el-icon {
  margin-top: 2px;
}

.op-confirm {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--el-border-color-lighter);
}

.operation-item-compact {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 10px;
  background: var(--el-fill-color-light);
  border-radius: 4px;
  font-size: 12px;
}

.op-code-inline {
  flex: 1;
  font-family: 'Consolas', 'Monaco', monospace;
  color: var(--el-text-color-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.no-operations {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px;
  color: var(--el-color-success);
}

.execution-status,
.execution-result {
  margin-top: 16px;
}

.status-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.output-container {
  background: #1e1e1e;
  border-radius: 6px;
  padding: 12px;
  max-height: 200px;
  overflow-y: auto;
}

.output {
  margin: 0;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
  color: #d4d4d4;
  white-space: pre-wrap;
  word-break: break-all;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  font-weight: 500;
}

.result-header.completed {
  color: var(--el-color-success);
}

.result-header.failed,
.result-header.timeout {
  color: var(--el-color-danger);
}

.execution-time {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.output-section {
  margin-top: 12px;
}

.output-label {
  font-size: 12px;
  font-weight: 500;
  margin-bottom: 4px;
  color: var(--el-text-color-secondary);
}

.output-label.error {
  color: var(--el-color-danger);
}

.output.stdout {
  background: var(--el-fill-color-light);
  padding: 10px;
  border-radius: 4px;
  color: var(--el-text-color-regular);
}

.output.stderr {
  background: #FEF2F2;
  padding: 10px;
  border-radius: 4px;
  color: var(--el-color-danger);
}

.error-message {
  margin-top: 12px;
  padding: 10px;
  background: #FEF2F2;
  border-radius: 4px;
  color: var(--el-color-danger);
  font-size: 13px;
}

.dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.footer-left,
.footer-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
