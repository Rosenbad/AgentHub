<template>
  <div class="deploy-workbench">
    <!-- 左侧：控制台 -->
    <div class="workbench-left">
      <div class="left-tabs">
        <div class="left-tab" :class="{ active: leftTab === 'deploy' }" @click="leftTab = 'deploy'">
          <el-icon><Upload /></el-icon><span>部署控制台</span>
        </div>
        <div class="left-tab" :class="{ active: leftTab === 'negotiation' }" @click="leftTab = 'negotiation'">
          <el-icon><ChatDotRound /></el-icon><span>协商</span>
        </div>
      </div>

      <!-- 部署控制台 -->
      <div v-show="leftTab === 'deploy'" class="left-body">
        <div class="deploy-actions">
          <el-button type="primary" size="small" @click="handleDeploy"><el-icon><Upload /></el-icon> 新建部署</el-button>
          <el-button size="small" @click="refreshTasks"><el-icon><Refresh /></el-icon> 刷新</el-button>
        </div>

        <div class="task-list" v-if="deployTasks.length > 0">
          <div
            v-for="task in deployTasks"
            :key="task.id"
            class="task-card"
            :class="[`task--${task.status}`, { active: selectedTask?.id === task.id }]"
            @click="selectTask(task)"
          >
            <div class="task-card-header">
              <el-tag :type="envTagType(task.environment)" size="small" effect="dark">{{ task.environment }}</el-tag>
              <span class="task-id">{{ task.id }}</span>
              <span class="task-status">
                <el-icon v-if="task.status === 'success'" class="s-success"><CircleCheck /></el-icon>
                <el-icon v-else-if="task.status === 'failed'" class="s-failed"><CircleClose /></el-icon>
                <el-icon v-else-if="isRunning(task)" class="s-building is-loading"><Loading /></el-icon>
                <el-icon v-else class="s-queued"><Clock /></el-icon>
                {{ statusLabel(task.status) }}
              </span>
            </div>
            <div class="task-card-meta" v-if="task.startedAt">
              <span>{{ formatTime(task.startedAt) }}</span>
              <span v-if="task.finishedAt">耗时 {{ calcDuration(task.startedAt, task.finishedAt) }}</span>
            </div>
            <!-- 内联流程步骤 -->
            <div class="inline-steps" v-if="selectedTask?.id === task.id">
              <div class="mini-step" :class="stepClass(task, 'queued')"><div class="mini-dot"></div><span>排队</span></div>
              <div class="mini-step" :class="stepClass(task, 'building')"><div class="mini-dot"></div><span>构建</span></div>
              <div class="mini-step" :class="stepClass(task, 'deploying')"><div class="mini-dot"></div><span>部署</span></div>
              <div class="mini-step" :class="stepClass(task, 'success')"><div class="mini-dot"></div><span>完成</span></div>
            </div>
          </div>
        </div>

        <div v-else class="task-empty">
          <el-icon :size="36" color="#c0c4cc"><Upload /></el-icon>
          <p>暂无部署任务</p>
          <p class="hint">完成代码变更后可触发自动部署</p>
        </div>

        <!-- 日志区：选中任务时显示在左侧底部 -->
        <div v-if="selectedTask && leftTab === 'deploy'" class="deploy-logs">
          <div class="deploy-log-header">
            <el-icon><Document /></el-icon>
            <span>日志</span>
            <el-button v-if="selectedTask.accessUrl" size="small" text @click="copyUrl(selectedTask.accessUrl)">
              <el-icon><CopyDocument /></el-icon>
            </el-button>
            <el-button size="small" text @click="redeploy(selectedTask)" :disabled="isRunning(selectedTask)">
              <el-icon><Refresh /></el-icon>
            </el-button>
          </div>
          <div class="deploy-log-body" ref="logContainer">
            <div v-for="(line, i) in selectedTask.logs" :key="i" class="log-line" :class="{ 'log-error': line.toLowerCase().includes('error'), 'log-success': line.toLowerCase().includes('success') || line.toLowerCase().includes('done') }">
              <span class="log-idx">{{ i + 1 }}</span><span class="log-text">{{ line }}</span>
            </div>
            <div v-if="selectedTask.logs.length === 0" class="log-placeholder">等待日志输出...</div>
          </div>
        </div>
      </div>

      <!-- 协商面板 -->
      <div v-show="leftTab === 'negotiation'" class="left-body negotiation-body">
        <NegotiationPanel />
      </div>
    </div>

    <!-- 右侧：工具面板 -->
    <div class="workbench-right">
      <div class="right-tabs">
        <div class="right-tab" :class="{ active: rightTab === 'negotiation' }" @click="rightTab = 'negotiation'">
          <el-icon><ChatDotRound /></el-icon><span>协商</span>
          <el-icon v-if="panel.negotiationLive.negotiating" class="tab-loading is-loading"><Loading /></el-icon>
        </div>
        <div class="tab-divider"></div>
        <div class="right-tab" :class="{ active: rightTab === 'diff' }" @click="rightTab = 'diff'">
          <el-icon><Tickets /></el-icon><span>Diff</span>
        </div>
        <div class="right-tab" :class="{ active: rightTab === 'review' }" @click="rightTab = 'review'">
          <el-icon><Search /></el-icon><span>审查</span>
          <el-badge v-if="reviewBadgeCount > 0" :value="reviewBadgeCount" :max="99" class="tab-badge" />
        </div>
        <div class="tab-divider"></div>
        <div class="right-tab" :class="{ active: rightTab === 'audit' }" @click="rightTab = 'audit'">
          <el-icon><Clock /></el-icon><span>审计</span>
        </div>
        <div class="right-tab" :class="{ active: rightTab === 'timeline' }" @click="rightTab = 'timeline'">
          <el-icon><DataLine /></el-icon><span>时间轴</span>
        </div>
        <div class="tab-divider"></div>
        <div class="right-tab" :class="{ active: rightTab === 'web' }" @click="rightTab = 'web'">
          <el-icon><Monitor /></el-icon><span>网页预览</span>
        </div>
      </div>

      <div class="right-body">
        <!-- 协商预览 -->
        <div v-show="rightTab === 'negotiation'" class="panel-pane"><ErrorBoundary><NegotiationPreview /></ErrorBoundary></div>

        <!-- Diff -->
        <div v-show="rightTab === 'diff'" class="panel-pane"><ErrorBoundary><DiffPanel /></ErrorBoundary></div>

        <!-- 审查 -->
        <div v-show="rightTab === 'review'" class="panel-pane"><ErrorBoundary><ReviewPanel /></ErrorBoundary></div>

        <!-- 审计 -->
        <div v-show="rightTab === 'audit'" class="panel-pane">
          <ErrorBoundary>
            <AuditPanel v-if="currentSessionId" :sessionId="currentSessionId" />
            <div v-else class="pane-empty"><p>请先在聊天中选择一个会话</p></div>
          </ErrorBoundary>
        </div>

        <!-- 时间轴 -->
        <div v-show="rightTab === 'timeline'" class="panel-pane">
          <ErrorBoundary>
            <ExecutionTimeline v-if="currentSessionId" :sessionId="currentSessionId" />
            <div v-else class="pane-empty"><p>请先在聊天中选择一个会话</p></div>
          </ErrorBoundary>
        </div>

        <!-- 网页预览 -->
        <div v-show="rightTab === 'web'" class="panel-pane">
          <!-- 部署预览 -->
          <template v-if="selectedTask?.accessUrl && selectedTask.status === 'success'">
            <iframe :src="selectedTask.accessUrl" frameborder="0" class="preview-iframe"></iframe>
          </template>
          <!-- 协商结果预览 -->
          <template v-else-if="negotiationPreviewContent">
            <div class="negotiation-preview-pane">
              <div class="preview-pane-header">
                <el-tag size="small" type="success" effect="dark">协商结果</el-tag>
                <span class="preview-agent" v-if="negotiationResult?.winner">
                  {{ negotiationResult.winner.agent_type }} · {{ negotiationResult.winner.score?.toFixed(1) }}分
                </span>
                <!-- 预览/代码切换 -->
                <div class="preview-toggle" v-if="isHtmlContent">
                  <el-button-group size="small">
                    <el-button :type="previewMode === 'preview' ? 'primary' : ''" @click="previewMode = 'preview'">
                      <el-icon><Monitor /></el-icon> 预览
                    </el-button>
                    <el-button :type="previewMode === 'code' ? 'primary' : ''" @click="previewMode = 'code'">
                      <el-icon><Document /></el-icon> 代码
                    </el-button>
                  </el-button-group>
                </div>
              </div>
              <!-- HTML 内容：预览模式用 iframe，代码模式用 pre -->
              <iframe
                v-if="isHtmlContent && previewMode === 'preview'"
                :srcdoc="extractedHtml"
                frameborder="0"
                class="preview-iframe"
              ></iframe>
              <pre v-else-if="isHtmlContent && previewMode === 'code'" class="preview-code">{{ extractedHtml }}</pre>
              <!-- 非 HTML 内容用代码视图 -->
              <pre v-else class="preview-code">{{ negotiationPreviewContent }}</pre>
            </div>
          </template>
          <div v-else class="pane-empty">
            <el-icon :size="40" color="#c0c4cc"><Monitor /></el-icon>
            <p v-if="selectedTask">部署成功后可在此预览</p>
            <p v-else>协商完成或部署成功后可在此预览</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Upload, Refresh, Monitor, CopyDocument, CircleCheck, CircleClose,
  Loading, Clock, Document, ChatDotRound, DataLine, Tickets, Search,
} from '@element-plus/icons-vue'
import { useWorkPanelStore } from '@/stores/workPanel'
import { useChatStore } from '@/stores/chat'
import NegotiationPanel from '@/components/NegotiationPanel.vue'
import NegotiationPreview from '@/components/NegotiationPreview.vue'
import DiffPanel from '@/components/DiffPanel.vue'
import ReviewPanel from '@/components/ReviewPanel.vue'
import AuditPanel from '@/components/AuditPanel.vue'
import ExecutionTimeline from '@/components/ExecutionTimeline.vue'
import ErrorBoundary from '@/components/ErrorBoundary.vue'
import type { DeployTask } from '@/types'

const panel = useWorkPanelStore()
const chatStore = useChatStore()
const deployTasks = computed(() => panel.deployTasks)
const currentSessionId = computed(() => chatStore.currentSession?.id)

const leftTab = ref<'deploy' | 'negotiation'>('deploy')
const rightTab = ref<'negotiation' | 'diff' | 'review' | 'audit' | 'timeline' | 'web'>('negotiation')
const selectedTask = ref<DeployTask | null>(null)
const logContainer = ref<HTMLElement | null>(null)

const reviewBadgeCount = computed(() => {
  if (!panel.reviewResult) return 0
  let total = 0
  for (const r of panel.reviewResult.results || []) { total += r.issues?.length || 0 }
  return total
})

// 协商结果预览
const negotiationResult = computed(() => panel.negotiationLive.result)
const negotiationPreviewContent = computed(() => {
  const r = negotiationResult.value
  if (!r) return ''
  // 优先用融合方案，其次用最优方案
  if (r.merged_output) return r.merged_output
  if (r.winner?.output) return r.winner.output
  // 没有 winner 时取最高分方案
  if (r.proposals?.length) {
    const sorted = [...r.proposals].sort((a, b) => (b.score || 0) - (a.score || 0))
    return sorted[0]?.output || ''
  }
  return ''
})
// 从 markdown 代码块中提取 HTML
function extractHtmlFromMarkdown(text: string): string {
  if (!text) return ''
  // 尝试提取 ```html ... ``` 代码块
  const htmlBlockMatch = text.match(/```html\s*\n([\s\S]*?)```/)
  if (htmlBlockMatch) return htmlBlockMatch[1].trim()
  // 尝试提取 ``` ... ``` 中包含 HTML 标签的代码块
  const codeBlockMatch = text.match(/```\w*\s*\n([\s\S]*?)```/)
  if (codeBlockMatch) {
    const inner = codeBlockMatch[1].trim()
    if (/<[a-z][\s\S]*>/i.test(inner)) return inner
  }
  // 直接检查是否为裸 HTML
  if (/<[a-z][\s\S]*>/i.test(text) && (
    text.includes('<html') || text.includes('<!DOCTYPE') ||
    text.includes('<div') || text.includes('<body')
  )) return text
  return ''
}

const previewMode = ref<'preview' | 'code'>('preview')

const extractedHtml = computed(() => extractHtmlFromMarkdown(negotiationPreviewContent.value))
const isHtmlContent = computed(() => !!extractedHtml.value)

watch(deployTasks, (tasks) => {
  if (tasks.length > 0 && !selectedTask.value) selectedTask.value = tasks[0]
  if (selectedTask.value) {
    const updated = tasks.find(t => t.id === selectedTask.value!.id)
    if (updated) selectedTask.value = updated
  }
}, { immediate: true })

watch(() => selectedTask.value?.logs?.length, () => {
  nextTick(() => { if (logContainer.value) logContainer.value.scrollTop = logContainer.value.scrollHeight })
})

// 协商完成后自动切换到网页预览
watch(negotiationPreviewContent, (val) => {
  // 只在方案对比面板未激活时自动切换（即用户已选择方案后）
  if (val && !panel.negotiationDiff) {
    rightTab.value = 'web'
    previewMode.value = 'preview'
  }
})

// 协商评分完成后自动打开 Diff 面板进行方案对比
watch(() => panel.negotiationLive.result, (result) => {
  if (result?.proposals?.length && result.proposals.some((p: any) => p.score > 0)) {
    panel.openNegotiationDiff({
      proposals: result.proposals,
      winner: result.winner,
      task: result.task,
      strategy: result.strategy,
    })
  }
})

watch(() => panel.active, (val) => {
  if (val === 'diff') rightTab.value = 'diff'
  else if (val === 'review') rightTab.value = 'review'
  else if (val === 'audit') rightTab.value = 'audit'
  else if (val === 'timeline') rightTab.value = 'timeline'
  else if (val === 'deploy') leftTab.value = 'deploy'
  else if (val === 'negotiation') {
    leftTab.value = 'negotiation'
    rightTab.value = 'negotiation'
  }
  else if (val === 'preview') rightTab.value = 'web'
})

function selectTask(task: DeployTask) { selectedTask.value = task }
function handleDeploy() { ElMessage.info('请在聊天中输入部署需求，或使用工作流触发部署') }
function refreshTasks() { ElMessage.success('已刷新') }
function isRunning(task: DeployTask) { return ['building', 'deploying', 'queued'].includes(task.status) }

function stepClass(task: DeployTask, step: string) {
  const order = ['queued', 'building', 'deploying', 'success']
  const ci = order.indexOf(task.status), si = order.indexOf(step)
  if (task.status === 'failed' && si <= ci) return 'step-done'
  if (task.status === 'failed' && si === ci + 1) return 'step-failed'
  if (si < ci) return 'step-done'
  if (si === ci) return 'step-active'
  return ''
}

function envTagType(env: string) { return { production: 'danger', staging: 'warning', development: 'info', preview: 'success' }[env] || 'info' }
function statusLabel(s: string) { return { queued: '排队中', building: '构建中', deploying: '部署中', success: '成功', failed: '失败' }[s] || s }
function formatTime(iso: string) { return new Date(iso).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) }
function calcDuration(s: string, e: string) { const ms = new Date(e).getTime() - new Date(s).getTime(); return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s` }
function copyUrl(url: string) { navigator.clipboard.writeText(url); ElMessage.success('已复制链接') }
function redeploy(task: DeployTask) { ElMessage.info(`重新部署 ${task.id}...`) }
</script>

<style scoped>
.deploy-workbench { display: flex; height: 100%; overflow: hidden; }

/* ── 左侧 ── */
.workbench-left { width: 360px; min-width: 300px; border-right: 1px solid #e4e7ed; display: flex; flex-direction: column; overflow: hidden; }

.left-tabs { display: flex; border-bottom: 1px solid #e4e7ed; flex-shrink: 0; }
.left-tab { flex: 1; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 10px 0; font-size: 13px; color: #909399; cursor: pointer; border-bottom: 2px solid transparent; }
.left-tab:hover { color: #606266; background: #fafafa; }
.left-tab.active { color: #409eff; border-bottom-color: #409eff; font-weight: 600; }

.left-body { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.negotiation-body { overflow: hidden; }

.deploy-actions { display: flex; gap: 8px; padding: 10px 12px; border-bottom: 1px solid #f0f2f5; flex-shrink: 0; }
.task-list { flex: 1; overflow-y: auto; padding: 6px; }

.task-card { padding: 10px 12px; border: 1px solid #e4e7ed; border-radius: 6px; margin-bottom: 6px; cursor: pointer; }
.task-card:hover { border-color: #c0c4cc; background: #fafafa; }
.task-card.active { border-color: #409eff; background: #ecf5ff; }
.task-card.task--success { border-left: 3px solid #67c23a; }
.task-card.task--failed { border-left: 3px solid #f56c6c; }
.task-card.task--building, .task-card.task--deploying { border-left: 3px solid #e6a23c; }

.task-card-header { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }
.task-id { font-size: 12px; color: #606266; font-family: monospace; }
.task-status { margin-left: auto; display: flex; align-items: center; gap: 3px; font-size: 12px; color: #909399; }
.s-success { color: #67c23a; } .s-failed { color: #f56c6c; } .s-building { color: #e6a23c; } .s-queued { color: #909399; }
.task-card-meta { display: flex; gap: 12px; font-size: 11px; color: #c0c4cc; }

/* 内联流程步骤 */
.inline-steps { display: flex; gap: 4px; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f0f2f5; }
.mini-step { display: flex; align-items: center; gap: 4px; font-size: 11px; color: #c0c4cc; }
.mini-dot { width: 8px; height: 8px; border-radius: 50%; background: #dcdfe6; }
.mini-step.step-done .mini-dot { background: #67c23a; }
.mini-step.step-done span { color: #67c23a; }
.mini-step.step-active .mini-dot { background: #409eff; box-shadow: 0 0 0 2px rgba(64,158,255,0.3); }
.mini-step.step-active span { color: #409eff; font-weight: 600; }
.mini-step.step-failed .mini-dot { background: #f56c6c; }
.mini-step.step-failed span { color: #f56c6c; }

.task-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; color: #c0c4cc; }
.task-empty p { margin: 0; font-size: 13px; }
.task-empty .hint { font-size: 12px; color: #dcdfe6; }

/* 日志区 */
.deploy-logs { flex-shrink: 0; max-height: 220px; display: flex; flex-direction: column; border-top: 1px solid #e4e7ed; }
.deploy-log-header { display: flex; align-items: center; gap: 6px; padding: 6px 12px; background: #1e1e1e; color: #d4d4d4; font-size: 12px; font-weight: 600; flex-shrink: 0; }
.deploy-log-header .el-button { margin-left: auto; color: #d4d4d4; padding: 0; }
.deploy-log-body { flex: 1; overflow-y: auto; background: #1e1e1e; padding: 6px 10px; font-family: 'Cascadia Code','Fira Code',monospace; font-size: 11px; line-height: 1.5; }
.log-line { display: flex; gap: 6px; color: #d4d4d4; }
.log-line.log-error { color: #f48771; } .log-line.log-success { color: #4ec9b0; }
.log-idx { color: #585858; min-width: 24px; text-align: right; user-select: none; }
.log-text { white-space: pre-wrap; word-break: break-all; }
.log-placeholder { color: #585858; font-style: italic; }

/* ── 右侧 ── */
.workbench-right { flex: 1; display: flex; flex-direction: column; overflow: hidden; }

.right-tabs { display: flex; align-items: center; border-bottom: 1px solid #e4e7ed; flex-shrink: 0; overflow-x: auto; scrollbar-width: none; }
.right-tabs::-webkit-scrollbar { display: none; }

.right-tab { display: flex; align-items: center; gap: 4px; padding: 9px 12px; font-size: 12px; color: #909399; cursor: pointer; white-space: nowrap; flex-shrink: 0; border-bottom: 2px solid transparent; }
.right-tab:hover { color: #606266; background: #fafafa; }
.right-tab.active { color: #409eff; border-bottom-color: #409eff; font-weight: 600; }

.tab-divider { width: 1px; height: 16px; background: #e4e7ed; flex-shrink: 0; margin: 0 2px; }
.tab-badge { margin-left: 2px; }
.tab-loading { margin-left: 2px; color: #409eff; animation: rotating 2s linear infinite; }
@keyframes rotating { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

.right-body { flex: 1; overflow: hidden; }
.panel-pane { height: 100%; overflow: hidden; display: flex; flex-direction: column; }
.pane-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; color: #c0c4cc; }
.pane-empty p { margin: 0; font-size: 13px; }

.preview-iframe { width: 100%; height: 100%; border: none; }

/* 协商结果预览 */
.negotiation-preview-pane { display: flex; flex-direction: column; height: 100%; overflow: hidden; }
.preview-pane-header { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-bottom: 1px solid #e4e7ed; flex-shrink: 0; }
.preview-agent { font-size: 12px; color: #606266; }
.preview-toggle { margin-left: auto; }
.preview-code { flex: 1; margin: 0; padding: 12px; font-family: 'Cascadia Code', 'Fira Code', monospace; font-size: 12px; line-height: 1.6; color: #303133; background: #f5f7fa; overflow: auto; white-space: pre-wrap; word-break: break-all; }

/* 深色模式 */
.app-dark .right-tabs {
  border-bottom-color: var(--cn-border) !important;
}

.app-dark .right-tab {
  color: var(--cn-ink-light) !important;
}

.app-dark .right-tab:hover {
  color: var(--cn-ink) !important;
  background: var(--cn-paper-dark) !important;
}

.app-dark .tab-divider {
  background: var(--cn-border) !important;
}

.app-dark .pane-empty {
  color: var(--cn-ink-light) !important;
}

.app-dark .preview-pane-header {
  border-bottom-color: var(--cn-border) !important;
}

.app-dark .preview-agent {
  color: var(--cn-ink-light) !important;
}

.app-dark .preview-code {
  color: var(--cn-ink) !important;
  background: var(--cn-paper-dark) !important;
}
</style>
