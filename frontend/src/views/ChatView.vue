<template>
  <div class="chat-view">
    <template v-if="store.currentSession">
      <!-- 顶栏 -->
      <div class="chat-header">
        <div class="header-left">
          <div class="header-title">
            <span>{{ store.currentSession.title }}</span>
            <el-tag size="small" :type="store.currentSession.mode === 'group' ? 'warning' : 'success'" class="mode-badge">
              {{ store.currentSession.mode === 'group' ? '群聊' : '单聊' }}
            </el-tag>
          </div>
          <div class="header-agents">
            <el-tag
              v-for="(a, i) in store.currentSession.agents"
              :key="i"
              size="small"
              effect="plain"
              class="agent-chip"
            >
              {{ a }}<template v-if="store.currentSession.agent_configs?.[i]?.model">:{{ store.currentSession.agent_configs[i].model }}</template>
            </el-tag>
          </div>
        </div>
        <div class="header-actions">
          <!-- 自主执行模式切换 -->
          <div class="execution-mode-toggle">
            <el-tooltip trigger="hover" :content="settingsStore.orchestrator.executionMode === 'manual' ? '切换到自主模式：输入需求后自动执行流水线' : '切换到手动模式：手动 @Agent 执行任务'" placement="bottom">
              <div class="mode-switch" @click="isAutoMode = !isAutoMode">
                <span class="mode-label" :class="{ active: settingsStore.orchestrator.executionMode === 'manual' }">手动</span>
                <el-switch
                  v-model="isAutoMode"
                  size="small"
                  :disabled="store.pipelineLoading"
                  @click.stop
                />
                <span class="mode-label" :class="{ active: settingsStore.orchestrator.executionMode === 'auto' }">自主</span>
              </div>
            </el-tooltip>
          </div>
          <el-tooltip content="搜索消息" placement="bottom">
            <el-button size="small" text :type="showSearch ? 'primary' : ''" @click="toggleSearch">
              <el-icon><Search /></el-icon>
            </el-button>
          </el-tooltip>
          <div v-if="showSearch" class="search-bar">
            <el-input
              v-model="searchKeyword"
              size="small"
              placeholder="搜索消息…"
              clearable
              style="width: 180px"
              @input="onSearchInput"
              @keydown.enter.prevent="searchNext"
            />
            <span class="search-count" v-if="searchKeyword">{{ searchMatchIndex + 1 }}/{{ searchTotalMatches }}</span>
            <el-button size="small" text :disabled="!searchKeyword" @click="searchPrev">
              <el-icon><ArrowUp /></el-icon>
            </el-button>
            <el-button size="small" text :disabled="!searchKeyword" @click="searchNext">
              <el-icon><ArrowDown /></el-icon>
            </el-button>
          </div>
          <el-button size="small" text @click="handleConfigOpen">
            <el-icon><Setting /></el-icon>
            配置
          </el-button>
          <el-button size="small" text @click="handleExport" title="导出当前对话">
            <el-icon><Download /></el-icon>
          </el-button>
          <el-button size="small" text @click="handleShare" title="分享会话">
            <el-icon><Share /></el-icon>
          </el-button>
        </div>
      </div>

      <!-- 消息列表 -->
      <div class="chat-messages" ref="messagesRef" @scroll="onScroll">
        <!-- Pipeline 浮动迷你进度条 -->
        <Transition name="slide-down">
          <div
            v-if="store.currentPipeline && showFloatingPipeline"
            class="floating-pipeline"
          >
            <div class="fp-stage-dots">
              <div
                v-for="stage in floatingStages"
                :key="stage.key"
                class="fp-dot"
                :class="{
                  'fp-completed': stage.completed,
                  'fp-running': stage.running,
                }"
                :title="stage.label"
              >
                <div class="fp-dot-inner"></div>
              </div>
            </div>
            <div class="fp-info">
              <span class="fp-agent" v-if="floatingCurrentAgent">{{ floatingCurrentAgent }}</span>
              <span class="fp-stage-label">{{ floatingCurrentStageLabel }}</span>
            </div>
            <div class="fp-progress-bar">
              <div class="fp-progress-fill" :style="{ width: store.pipelineProgress + '%' }"></div>
            </div>
            <el-button size="small" text type="danger" @click="handleAbortPipeline" class="fp-abort">
              <el-icon><Close /></el-icon>
            </el-button>
          </div>
        </Transition>

        <!-- Pipeline 进度面板 -->
        <PipelineProgress
          v-if="store.currentPipeline"
          ref="pipelinePanelRef"
          :pipeline="store.currentPipeline"
          :stageTasks="store.stageTasks"
          :progress="store.pipelineProgress"
          @abort="handleAbortPipeline"
          @skip-stage="handleSkipStage"
          @refresh="handleRefreshPipeline"
          @open-audit="handleOpenAudit"
        />

        <!-- 人工确认对话框 -->
        <HumanReviewDialog
          v-if="store.awaitingReview"
          :subtask="store.awaitingReview"
          @approve="handleApproveReview"
          @reject="handleRejectReview"
        />

        <!-- 沙箱执行对话框 -->
        <SandboxPreview
          v-model="sandboxVisible"
          :code="sandboxCode"
          :language="sandboxLanguage"
        />

        <!-- 群聊模式：按轮次分组显示 -->
        <template v-if="store.currentSession?.mode === 'group'">
          <template v-for="(round, ri) in groupedMessages" :key="ri">
            <div v-if="ri > 0" class="round-divider">
              <span class="round-label">第 {{ ri + 1 }} 轮</span>
            </div>
            <div class="round-messages">
              <template v-for="(msg, mi) in round" :key="msg.id">
                <!-- Agent reply connector: shows which agent is responding after which -->
                <div
                  v-if="mi > 0 && msg.role === 'assistant' && round[mi-1].role === 'assistant'"
                  class="agent-reply-connector"
                >
                  <div class="reply-line" :style="{ '--from-color': agentColor(round[mi-1].sender || ''), '--to-color': agentColor(msg.sender || '') }"></div>
                  <div class="reply-arrow">
                    <svg width="12" height="12" viewBox="0 0 12 12">
                      <path d="M2 6 L6 2 L10 6" stroke="var(--to-color)" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
                    </svg>
                  </div>
                </div>
                <!-- 系统消息：居中灰色 -->
                <div v-if="msg.role === 'system'" class="system-msg">
                  <div class="system-msg-content">
                    <el-icon v-if="msg.metadata?.icon" class="sys-icon"><component :is="msg.metadata.icon" /></el-icon>
                    <span>{{ msg.content }}</span>
                    <el-tag v-if="msg.metadata?.action" size="small" type="warning" effect="plain" class="sys-action" @click="handleSystemAction(msg)">
                      {{ msg.metadata.action }}
                    </el-tag>
                  </div>
                  <span class="sys-time">{{ formatTime(msg.created_at) }}</span>
                </div>
                <!-- 任务进度卡片 -->
                <div v-else-if="msg.metadata?.taskProgress" class="task-progress-card">
                  <div class="task-card-header">
                    <el-icon><List /></el-icon>
                    <span>{{ msg.content }}</span>
                    <el-tag size="small" :type="taskStatusType(msg.metadata.taskProgress.status)">
                      {{ taskStatusLabel(msg.metadata.taskProgress.status) }}
                    </el-tag>
                  </div>
                  <div class="task-subtasks" v-if="msg.metadata.taskProgress.subtasks">
                    <div
                      v-for="(st, si) in msg.metadata.taskProgress.subtasks"
                      :key="si"
                      class="task-subtask"
                      :class="`task-status-${st.status}`"
                    >
                      <el-icon v-if="st.status === 'done'"><CircleCheck /></el-icon>
                      <el-icon v-else-if="st.status === 'running'" class="is-loading"><Loading /></el-icon>
                      <el-icon v-else-if="st.status === 'failed'"><CircleClose /></el-icon>
                      <el-icon v-else><Clock /></el-icon>
                      <span>{{ st.label }}</span>
                      <span class="subtask-agent" v-if="st.agent">@{{ st.agent }}</span>
                    </div>
                  </div>
                  <el-progress
                    v-if="msg.metadata.taskProgress.progress !== undefined"
                    :percentage="msg.metadata.taskProgress.progress"
                    :status="msg.metadata.taskProgress.status === 'failed' ? 'exception' : undefined"
                    :stroke-width="6"
                  />
                </div>
                <!-- 普通消息气泡 -->
                <MessageBubble
                  v-else
                  :msg="msg"
                  :streaming="store.isStreaming(msg.id)"
                  :searchKeyword="searchKeyword"
                  @delete-msg="handleDeleteMessage(msg.id)"
                  @save-msg="handleSaveMessage"
                  @open-diff="handleOpenDiff"
                  @open-preview="handleOpenPreview"
                  @open-deploy="handleOpenDeploy"
                  @open-sandbox="handleOpenSandbox"
                />
              </template>
            </div>
          </template>
          <!-- 群聊：每个正在回复的 Agent 显示独立的打字指示 -->
          <div v-for="agent in currentTypingAgents" :key="'typing-'+agent" class="typing-indicator">
            <div class="typing-avatar" :style="typingAvatarStyle(agent)">{{ agent[0].toUpperCase() }}</div>
            <div class="typing-info">
              <span class="typing-agent-name" :style="{ color: agentColor(agent) }">{{ agent }}</span>
              <div class="typing-status">
                <span class="typing-status-text">思考中</span>
                <div class="typing-dots"><span></span><span></span><span></span></div>
              </div>
            </div>
          </div>
          <el-empty v-if="!store.messages.length && !store.sending" description="群聊模式：@ 选择 Agent 后开始对话" :image-size="80" />
        </template>
        <!-- 单聊模式 -->
        <template v-else>
          <template v-for="msg in store.messages" :key="msg.id">
            <div v-if="msg.role === 'system'" class="system-msg">
              <div class="system-msg-content">
                <span>{{ msg.content }}</span>
              </div>
              <span class="sys-time">{{ formatTime(msg.created_at) }}</span>
            </div>
            <MessageBubble
              v-else
              :msg="msg"
              :streaming="store.isStreaming(msg.id)"
              :searchKeyword="searchKeyword"
              @delete-msg="handleDeleteMessage(msg.id)"
              @save-msg="handleSaveMessage"
              @open-diff="handleOpenDiff"
              @open-preview="handleOpenPreview"
              @open-deploy="handleOpenDeploy"
              @open-sandbox="handleOpenSandbox"
            />
          </template>
          <div v-if="store.sending && !hasStreamingMessage" class="typing-indicator thinking-indicator">
            <div class="thinking-avatar">
              <div class="thinking-ring-outer"></div>
              <div class="thinking-inner">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="12" cy="12" r="10"/>
                  <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>
                  <line x1="12" y1="17" x2="12.01" y2="17"/>
                </svg>
              </div>
            </div>
            <div class="thinking-text">
              <span class="thinking-label">思考中</span>
              <div class="thinking-dots"><span></span><span></span><span></span></div>
            </div>
          </div>
          <el-empty v-if="!store.messages.length && !store.sending" description="发送第一条消息开始对话" :image-size="80" />
        </template>

        <!-- 自动滚底锚点 -->
        <div ref="scrollAnchor"></div>
      </div>

      <!-- 输入区 -->
      <div class="chat-input">
        <!-- @ 触发面板 -->
        <AgentMentionPanel
          v-model:visible="showMentionPanel"
          v-model:position="mentionPosition"
          :agents="store.agents"
          :selected="selectedAgentTypes"
          :recommended="recommendedAgents"
          @select="onAgentSelect"
        />

        <!-- / 触发面板 -->
        <SlashCommandMenu
          ref="slashMenuRef"
          v-model:visible="showSlashMenu"
          :query="slashQuery"
          :position="slashMenuPosition"
          @select="executeSlashCommand"
        />

        <div class="input-wrapper">
          <!-- 群聊 @ 选择栏 -->
          <div class="mention-bar" v-if="store.currentSession?.mode === 'group' && store.currentSessionAgents.length > 0">
            <span class="mention-label">@</span>
            <el-tag
              v-for="a in store.currentSessionAgents"
              :key="a"
              size="small"
              :color="selectedAgentTypes.has(a) ? agentColor(a) : undefined"
              :type="selectedAgentTypes.has(a) ? undefined : 'info'"
              :effect="selectedAgentTypes.has(a) ? 'dark' : 'plain'"
              class="mention-tag"
              @click="toggleAgentMention(a)"
            >
              {{ a }}
            </el-tag>
            <span class="mention-hint" v-if="selectedAgentTypes.size === 0">点击选择要召唤的 Agent，或输入 @ 搜索</span>
            <span class="mention-hint" v-else>已选择 {{ selectedAgentTypes.size }} 个 Agent，Enter 发送</span>
            <!-- 自动推荐提示 -->
            <el-tooltip v-if="autoSuggestion" :content="autoSuggestion" placement="top">
              <el-tag size="small" type="warning" effect="light" class="auto-suggest-tag">
                <el-icon><MagicStick /></el-icon> 智能推荐
              </el-tag>
            </el-tooltip>
          </div>
          <el-input
            ref="inputRef"
            v-model="inputText"
            type="textarea"
            :rows="2"
            :placeholder="inputPlaceholder"
            :disabled="store.sending"
            @keydown="handleKeydown"
            @input="onInputChange"
          />
          <div class="input-footer">
            <span class="input-hint">@ 选择 Agent · / 快捷命令 · Ctrl+Enter 发送 · Shift+Enter 换行</span>
            <el-tooltip content="打开文件浏览器">
              <el-button size="small" text @click="showFileBrowser = !showFileBrowser" :type="showFileBrowser ? 'primary' : ''">
                <el-icon><Folder /></el-icon>
              </el-button>
            </el-tooltip>
          </div>
        </div>
        <el-button
          v-if="!store.sending"
          type="primary"
          :disabled="!inputText.trim()"
          @click="handleSend"
          class="send-btn"
        >
          发送
        </el-button>
        <el-button
          v-else
          type="danger"
          @click="store.abortStreaming()"
          class="send-btn"
        >
          中止
        </el-button>
      </div>

      <!-- 文件浏览器面板 -->
      <Transition name="fade">
        <div v-if="showFileBrowser" class="file-browser-overlay" @click.self="showFileBrowser = false">
          <div class="file-browser-panel">
            <FileBrowser @insert-to-chat="handleInsertToChat" @close="showFileBrowser = false" />
          </div>
        </div>
      </Transition>
    </template>

    <!-- 未选择会话 -->
    <div v-else class="chat-empty">
      <div class="empty-content">
        <div class="empty-icon">🧩</div>
        <h2>欢迎使用 AgentHub</h2>
        <p>多 Agent 协作平台 — 在左侧选择或创建一个对话开始</p>
        <div class="empty-actions">
          <el-button type="primary" @click="showCreateDialog = true">
            <el-icon><Plus /></el-icon> 新建对话
          </el-button>
          <el-button @click="$router.push('/workflows')">
            <el-icon><List /></el-icon> 工作流
          </el-button>
        </div>
      </div>
    </div>

    <!-- 编辑会话配置弹窗 -->
    <el-dialog v-model="showConfigDialog" title="编辑 Agent 配置" width="500px" @open="onConfigDialogOpen">
      <el-form label-width="80px">
        <el-form-item label="标题">
          <el-input v-model="editTitle" placeholder="修改对话标题" />
        </el-form-item>
        <el-form-item label="Agent 列表">
          <div style="width: 100%">
            <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
              <el-tag
                v-for="(a, i) in editAgents"
                :key="i"
                closable
                @close="removeConfigAgent(i)"
                size="small"
                :type="a === 'llm' ? 'primary' : 'info'"
              >{{ a }}</el-tag>
            </div>
            <el-select v-model="newConfigAgent" placeholder="添加 Agent" size="small" style="width: 100%" @change="addConfigAgent">
              <el-option v-for="opt in availableConfigAgents" :key="opt.value" :value="opt.value" :label="opt.label" />
            </el-select>
          </div>
        </el-form-item>
        <el-form-item v-if="editAgents.length > 0" label="模型服务">
          <div style="width: 100%">
            <div v-for="(a, i) in editAgents" :key="i" style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px">
              <el-tag size="small" type="primary" style="flex-shrink: 0; min-width: 60px; text-align: center">{{ a }}</el-tag>
              <el-select
                :model-value="editAgentServiceIds[i] || ''"
                placeholder="选择模型服务"
                size="small"
                style="flex: 1"
                clearable
                @change="(val: string) => onServiceSelect(i, val)"
              >
                <el-option
                  v-for="svc in chatModelServices"
                  :key="svc.id"
                  :value="svc.id"
                  :label="svc.display_name"
                >
                  <span>{{ svc.display_name }}</span>
                  <span style="color: #909399; font-size: 11px; margin-left: 8px">{{ svc.default_model }}</span>
                </el-option>
              </el-select>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showConfigDialog = false">取消</el-button>
        <el-button type="primary" :disabled="editAgents.length === 0" @click="handleUpdateConfig">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted, watch, onBeforeUnmount } from 'vue'
import {
  Setting, Download, Search, ArrowUp, ArrowDown,
  Plus, List, Clock, Loading, CircleCheck, CircleClose, MagicStick, Share, Folder, Close,
} from '@element-plus/icons-vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { ChatMode, ChatMessage } from '@/types'
import { useChatStore } from '@/stores/chat'
import { useSettingsStore } from '@/stores/settings'
import { useWorkPanelStore } from '@/stores/workPanel'
import MessageBubble from '@/components/MessageBubble.vue'
import SandboxPreview from '@/components/SandboxPreview.vue'
import AgentMentionPanel from '@/components/AgentMentionPanel.vue'
import PipelineProgress from '@/components/PipelineProgress.vue'
import HumanReviewDialog from '@/components/HumanReviewDialog.vue'
import SlashCommandMenu from '@/components/SlashCommandMenu.vue'
import FileBrowser from '@/components/FileBrowser.vue'
import { SLASH_COMMANDS } from '@/constants/slashCommands'
import type { SlashCommandFull } from '@/constants/slashCommands'
import * as api from '@/api'
import { agentColors } from '@/constants/agentColors'

const store = useChatStore()
const settingsStore = useSettingsStore()
const workPanel = useWorkPanelStore()

const isAutoMode = computed({
  get: () => settingsStore.orchestrator.executionMode === 'auto',
  set: (val: boolean) => {
    settingsStore.setExecutionMode(val ? 'auto' : 'manual')
  },
})

const inputText = ref('')
const inputRef = ref<HTMLElement | null>(null)
const messagesRef = ref<HTMLElement | null>(null)
const pipelinePanelRef = ref<InstanceType<typeof PipelineProgress> | null>(null)
const scrollAnchor = ref<HTMLElement | null>(null)
const selectedAgentTypes = ref<Set<string>>(new Set())

const showMentionPanel = ref(false)
const mentionPosition = ref({ x: 0, y: 0 })
const recommendedAgents = ref<string[]>([])
const autoSuggestion = ref('')
const userScrolledUp = ref(false)

// ===== Slash Command 状态 =====
const showSlashMenu = ref(false)
const slashMenuPosition = ref({ x: 0, y: 0 })
const slashQuery = ref('')
const slashMenuRef = ref<InstanceType<typeof SlashCommandMenu> | null>(null)

// ===== 文件浏览器 =====
const showFileBrowser = ref(false)

const inputPlaceholder = computed(() => {
  if (!store.currentSession) return ''
  if (store.currentSession.mode === 'group') {
    if (selectedAgentTypes.value.size === 0) {
      return '群聊模式：输入 @ 选择 Agent，或直接输入消息让系统智能匹配'
    }
    const names = Array.from(selectedAgentTypes.value).join('、')
    return `向 @${names} 发送消息，Enter 发送`
  }
  return '输入消息，Enter 发送，Shift+Enter 换行'
})

function agentColor(type: string): string { return agentColors[type] || '#909399' }

function typingAvatarStyle(type: string): Record<string, string> {
  const color = agentColor(type)
  return {
    background: `linear-gradient(135deg, ${color} 0%, ${lightenColor(type)} 100%)`,
    boxShadow: `0 0 12px ${color}60`,
  }
}

function lightenColor(type: string): string {
  const color = agentColor(type)
  const num = parseInt(color.replace('#', ''), 16)
  const r = Math.min(255, (num >> 16) + Math.round(255 * 25 / 100))
  const g = Math.min(255, ((num >> 8) & 0x00FF) + Math.round(255 * 25 / 100))
  const b = Math.min(255, (num & 0x0000FF) + Math.round(255 * 25 / 100))
  return `#${(r << 16 | g << 8 | b).toString(16).padStart(6, '0')}`
}

function toggleAgentMention(agentType: string) {
  if (selectedAgentTypes.value.has(agentType)) {
    selectedAgentTypes.value.delete(agentType)
  } else {
    selectedAgentTypes.value.add(agentType)
  }
  selectedAgentTypes.value = new Set(selectedAgentTypes.value)
}

const groupedMessages = computed(() => {
  const msgs = store.messages
  const rounds: ChatMessage[][] = []
  let current: ChatMessage[] = []
  for (const msg of msgs) {
    if (msg.role === 'user' && current.length > 0) {
      rounds.push(current)
      current = []
    }
    current.push(msg)
  }
  if (current.length > 0) rounds.push(current)
  return rounds
})

const currentTypingAgents = computed(() => {
  const agents = new Set<string>()
  for (const id of store.streamingIds) {
    const match = id.match(/^stream-(.+?)-\d+$/)
    if (match) agents.add(match[1])
  }
  // 优化：只检查流式消息，不遍历全部消息
  const agentsWithContent = new Set<string>()
  for (const id of store.streamingIds) {
    const match = id.match(/^stream-(.+?)-\d+$/)
    if (match) {
      const sender = match[1]
      // 检查该 sender 是否已有内容
      const hasContent = store.messages.some(
        m => m.role === 'agent' && m.sender === sender && m.content && !store.streamingIds.has(m.id)
      )
      if (hasContent) agentsWithContent.add(sender)
    }
  }
  return Array.from(agents).filter(a => !agentsWithContent.has(a))
})

const hasStreamingMessage = computed(() => store.streamingIds.size > 0)

const showCreateDialog = ref(false)
const showConfigDialog = ref(false)
const editTitle = ref('')
const editAgents = ref<string[]>([])
const newConfigAgent = ref('')
const availableConfigAgents = computed(() =>
  store.agentOptions.filter(opt => !editAgents.value.includes(opt.value))
)

const chatModelServices = ref<import('@/types').ModelService[]>([])
const editAgentServiceIds = ref<Record<number, string>>({})

function formatTime(iso: string): string {
  const d = new Date(iso)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function taskStatusType(status: string): string {
  const map: Record<string, string> = { pending: 'info', running: 'warning', done: 'success', failed: 'danger' }
  return map[status] || 'info'
}
function taskStatusLabel(status: string): string {
  const map: Record<string, string> = { pending: '等待中', running: '进行中', done: '已完成', failed: '失败' }
  return map[status] || status
}

// ===== @ 触发面板 =====
function onInputChange(value: string | number) {
  const text = String(value)

  // 检测 @ 触发 Agent 选择
  const lastAt = text.lastIndexOf('@')
  // 检测 / 触发命令选择
  const lastSlash = text.lastIndexOf('/')

  // 处理 Slash Command 触发
  if (lastSlash >= 0 && (lastSlash > lastAt || lastAt < 0)) {
    const afterSlash = text.slice(lastSlash + 1)
    if (!afterSlash.includes(' ') && afterSlash.length <= 20) {
      showSlashMenu.value = true
      slashQuery.value = afterSlash.toLowerCase()
      updateSlashMenuPosition()
    } else {
      showSlashMenu.value = false
    }
  } else {
    showSlashMenu.value = false
  }

  // 处理 Agent 提及
  if (lastAt >= 0 && store.currentSession?.mode === 'group') {
    const afterAt = text.slice(lastAt + 1)
    if (!afterAt.includes(' ') && afterAt.length <= 20) {
      const rect = (inputRef.value as any)?.$el?.querySelector('textarea')?.getBoundingClientRect()
      if (rect) {
        mentionPosition.value = { x: rect.left + 20, y: window.innerHeight - rect.top - 20 }
        showMentionPanel.value = true
      }
      return
    }
  }
  showMentionPanel.value = false

  // 智能推荐：分析消息内容匹配 Agent
  if (store.currentSession?.mode === 'group' && selectedAgentTypes.value.size === 0) {
    autoSuggestAgents(text)
  } else {
    autoSuggestion.value = ''
  }
}

/**
 * 更新 Slash Command 菜单位置
 */
function updateSlashMenuPosition() {
  nextTick(() => {
    const textarea = (inputRef.value as any)?.$el?.querySelector('textarea')
    if (textarea) {
      const rect = textarea.getBoundingClientRect()
      slashMenuPosition.value = {
        x: rect.left,
        y: rect.top - 10,
      }
    }
  })
}

function autoSuggestAgents(text: string) {
  const lower = text.toLowerCase()
  const suggestions: string[] = []
  if (/代码|code|编程|bug|修复|写|函数|组件/.test(lower)) {
    suggestions.push('llm', 'code')
  }
  if (/部署|deploy|上线|发布|构建/.test(lower)) {
    suggestions.push('llm', 'code')
  }
  if (/搜索|查找|文档|search|查/.test(lower)) {
    suggestions.push('search')
  }
  if (suggestions.length > 0) {
    recommendedAgents.value = suggestions
    autoSuggestion.value = `系统检测到需要 ${suggestions.join('、')}，已自动建议`
  } else {
    autoSuggestion.value = ''
  }
}

function onAgentSelect(agentType: string) {
  toggleAgentMention(agentType)
  showMentionPanel.value = false
}

// ===== Slash Command 执行 =====

/**
 * 执行 Slash Command
 */
async function executeSlashCommand(cmd: SlashCommandFull) {
  showSlashMenu.value = false
  inputText.value = ''

  // 如果需要参数，填充提示文字
  if (cmd.requiresArgs && cmd.argsPrompt) {
    inputText.value = `/${cmd.name} ${cmd.argsPrompt.replace(/[{}]/g, '')}`
    nextTick(() => {
      const ta = (inputRef.value as any)?.$el?.querySelector('textarea') as HTMLTextAreaElement
      if (ta) {
        const pos = `/${cmd.name} `.length
        ta.setSelectionRange(pos, ta.value.length)
        ta.focus()
      }
    })
    return
  }

  // 插入系统消息
  const systemMsg: ChatMessage = {
    id: `slash-cmd-${Date.now()}`,
    session_id: store.currentSession?.id || '',
    seq: store.messages.length,
    role: 'system',
    sender: 'system',
    content: `${cmd.icon} 命令已触发：${cmd.description}`,
    metadata: { icon: 'MagicStick', action: null },
    created_at: new Date().toISOString(),
  }
  store.messages.push(systemMsg)

  // 切换执行模式
  if (cmd.executionMode) {
    settingsStore.setExecutionMode(cmd.executionMode)
  }

  // 切换流水线模式
  if (cmd.pipelineMode) {
    settingsStore.updatePipelineConfig({ defaultMode: cmd.pipelineMode })
  }

  // 如果需要多个 Agent，切换到群聊模式
  if (cmd.agents && cmd.agents.length > 1 && store.currentSession) {
    if (store.currentSession.mode !== 'group') {
      await handleSwitchToGroupMode(cmd.agents)
    }
  }

  // 填充命令并聚焦输入框
  inputText.value = `/${cmd.name} `
  nextTick(() => {
    const ta = (inputRef.value as any)?.$el?.querySelector('textarea') as HTMLTextAreaElement
    if (ta) {
      ta.focus()
    }
  })
}

/**
 * 切换到群聊模式并设置 Agent
 */
async function handleSwitchToGroupMode(agents: string[]) {
  if (!store.currentSession) return
  try {
    await store.updateSession(store.currentSession.id, {
      mode: 'group',
      agents: agents,
    })
    ElMessage.success(`已切换到群聊模式，召唤 ${agents.join('、')} Agent`)
  } catch {
    ElMessage.error('切换群聊模式失败')
  }
}

// ===== 消息操作 =====
function handleDeleteMessage(msgId: string) {
  const i = store.messages.findIndex(m => m.id === msgId)
  if (i >= 0) store.messages.splice(i, 1)
}

function handleSaveMessage(payload: { id: string; content: string }) {
  const msg = store.messages.find(m => m.id === payload.id)
  if (msg) msg.content = payload.content
}

function handleSystemAction(msg: ChatMessage) {
  if (msg.metadata?.action === 'retry') {
    inputText.value = '重试'
    handleSend()
  }
}

function handleOpenDiff(data: any) {
  workPanel.openDiff(data)
}

function handleOpenPreview(data: any) {
  workPanel.openPreview(data)
}

function handleOpenDeploy() {
  workPanel.openDeploy()
}

// ===== 沙箱执行 =====
const sandboxVisible = ref(false)
const sandboxCode = ref('')
const sandboxLanguage = ref('python')

function handleOpenSandbox(data: { code: string; language: string }) {
  sandboxCode.value = data.code
  sandboxLanguage.value = data.language || 'python'
  sandboxVisible.value = true
}

// ===== 滚动 =====
const showFloatingPipeline = ref(false)

function onScroll() {
  if (!messagesRef.value) return
  const { scrollTop, scrollHeight, clientHeight } = messagesRef.value
  userScrolledUp.value = scrollHeight - scrollTop - clientHeight > 80

  // 当 PipelineProgress 面板滚出视口时，显示浮动条
  if (store.currentPipeline) {
    const panelEl = pipelinePanelRef.value?.$el as HTMLElement | undefined
    if (panelEl) {
      const panelBottom = panelEl.offsetTop + panelEl.offsetHeight
      showFloatingPipeline.value = scrollTop > panelBottom - 60
    } else {
      showFloatingPipeline.value = scrollTop > 120
    }
  } else {
    showFloatingPipeline.value = false
  }
}

const floatingStages = computed(() => {
  if (!store.currentPipeline) return []
  const modeStages: Record<string, string[]> = {
    flash: ['execute'],
    standard: ['analyze', 'plan', 'execute', 'review'],
    enterprise: ['analyze', 'plan', 'design', 'execute', 'test', 'review'],
  }
  const labels: Record<string, string> = {
    analyze: '分析', plan: '规划', design: '设计',
    execute: '执行', test: '测试', review: '审查', deliver: '交付',
  }
  const stages = modeStages[store.currentPipeline.mode] || modeStages.standard
  const currentIdx = stages.indexOf(store.currentPipeline.stage)
  return stages.map((s, i) => ({
    key: s,
    label: labels[s] || s,
    completed: i < currentIdx || (i === currentIdx && store.currentPipeline?.status === 'completed'),
    running: i === currentIdx && store.currentPipeline?.status === 'running',
  }))
})

const floatingCurrentAgent = computed(() => {
  if (!store.currentPipeline) return ''
  const running = store.currentPipeline.subTasks.find(st => st.status === 'running')
  if (running) return running.assignedAgents?.[0] || ''
  const last = store.currentPipeline.subTasks[store.currentPipeline.subTasks.length - 1]
  return last?.assignedAgents?.[0] || ''
})

const floatingCurrentStageLabel = computed(() => {
  const labels: Record<string, string> = {
    analyze: '需求分析', plan: '任务规划', design: '架构设计',
    execute: '执行实现', test: '测试验证', review: '代码审查', deliver: '交付部署',
  }
  return store.currentPipeline ? (labels[store.currentPipeline.stage] || store.currentPipeline.stage) : ''
})

function scrollToBottom() {
  nextTick(() => {
    scrollAnchor.value?.scrollIntoView({ behavior: 'smooth' })
  })
}

// 优化：监听消息数量和最后一条消息的内容长度，避免 O(n) 字符串拼接
watch(
  () => {
    const msgs = store.messages
    const len = msgs.length
    if (len === 0) return '0'
    const last = msgs[len - 1]
    return `${len}-${last.content?.length || 0}`
  },
  () => {
    if (!userScrolledUp.value) scrollToBottom()
  },
)

watch(
  () => store.currentSession?.id,
  () => {
    selectedAgentTypes.value = new Set()
    userScrolledUp.value = false
    scrollToBottom()
  },
)

// ===== 配置弹窗 =====
async function handleConfigOpen() {
  if (!store.currentSession) return
  editTitle.value = store.currentSession.title
  editAgents.value = [...store.currentSession.agents]
  editAgentServiceIds.value = {}

  // 加载模型服务和绑定
  try {
    chatModelServices.value = await api.fetchModelServices()
  } catch {
    chatModelServices.value = []
  }
  let bindings: import('@/types').AgentModelBinding[] = []
  try {
    bindings = await api.fetchAgentModelBindings()
  } catch {}

  for (let i = 0; i < editAgents.value.length; i++) {
    const agentType = editAgents.value[i]
    const binding = bindings.find(b => b.agent_type === agentType)
    if (binding) {
      editAgentServiceIds.value[i] = binding.model_service_id
    }
  }
  showConfigDialog.value = true
}

function onConfigDialogOpen() {}
function shiftAfterRemove(idx: number, record: Record<number, any>): Record<number, any> {
  const result: Record<number, any> = {}
  for (const [k, v] of Object.entries(record)) {
    const ki = parseInt(k)
    if (ki < idx) result[ki] = v
    else if (ki > idx) result[ki - 1] = v
  }
  return result
}

function removeConfigAgent(idx: number) {
  editAgents.value.splice(idx, 1)
  editAgentServiceIds.value = shiftAfterRemove(idx, editAgentServiceIds.value)
}
function addConfigAgent(type: string) {
  editAgents.value.push(type)
  newConfigAgent.value = ''
}

async function handleUpdateConfig() {
  if (!store.currentSession) return
  const configs: Record<string, any>[] = editAgents.value.map((_a, i) => {
    const cfg: Record<string, any> = {}
    const serviceId = editAgentServiceIds.value[i]
    if (serviceId) {
      const svc = chatModelServices.value.find(s => s.id === serviceId)
      if (svc) {
        cfg.base_url = svc.base_url
        // 不将 api_key 发送到前端，由后端通过 service_id 解析
        cfg.service_id = svc.id
        if (svc.default_model) cfg.model = svc.default_model
      }
    }
    return cfg
  })
  try {
    await store.updateSession(store.currentSession.id, {
      title: editTitle.value || undefined,
      agents: editAgents.value,
      agent_configs: configs,
    })
    showConfigDialog.value = false
  } catch {}
}

function onServiceSelect(agentIdx: number, serviceId: string) {
  editAgentServiceIds.value[agentIdx] = serviceId
}

// ===== 搜索 =====
const showSearch = ref(false)
const searchKeyword = ref('')
const searchMatchIndex = ref(0)
const allMatchElements = ref<HTMLElement[]>([])

function toggleSearch() {
  showSearch.value = !showSearch.value
  if (!showSearch.value) { searchKeyword.value = ''; allMatchElements.value = []; searchMatchIndex.value = 0 }
}

function onSearchInput() {
  searchMatchIndex.value = 0; allMatchElements.value = []
  if (!searchKeyword.value) return
  nextTick(() => {
    const msgs = document.querySelectorAll('.chat-messages .msg-content mark')
    allMatchElements.value = Array.from(msgs) as HTMLElement[]
    if (allMatchElements.value.length > 0) scrollToMatch(0)
  })
}

const searchTotalMatches = computed(() => allMatchElements.value.length)

function scrollToMatch(idx: number) {
  const el = allMatchElements.value[idx]
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    el.classList.remove('search-active')
    void el.offsetWidth
    el.classList.add('search-active')
  }
}

function searchNext() {
  if (allMatchElements.value.length === 0) return
  searchMatchIndex.value = (searchMatchIndex.value + 1) % allMatchElements.value.length
  scrollToMatch(searchMatchIndex.value)
}

function searchPrev() {
  if (allMatchElements.value.length === 0) return
  searchMatchIndex.value = (searchMatchIndex.value - 1 + allMatchElements.value.length) % allMatchElements.value.length
  scrollToMatch(searchMatchIndex.value)
}

// ===== 发送 =====
function handleKeydown(e: KeyboardEvent) {
  // 处理 Slash Command 菜单的键盘导航
  if (showSlashMenu.value) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      slashMenuRef.value?.navigateDown()
      return
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      slashMenuRef.value?.navigateUp()
      return
    } else if (e.key === 'Enter' || e.key === 'Tab') {
      e.preventDefault()
      slashMenuRef.value?.confirmSelection()
      return
    } else if (e.key === 'Escape') {
      e.preventDefault()
      showSlashMenu.value = false
      return
    }
  }

  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey) {
    e.preventDefault()
    handleSend()
  }
}

function handleInsertToChat(content: string) {
  if (inputText.value.trim()) {
    inputText.value += ' ' + content
  } else {
    inputText.value = content
  }
  showFileBrowser.value = false
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || store.sending) return
  inputText.value = ''
  showMentionPanel.value = false
  showSlashMenu.value = false
  autoSuggestion.value = ''
  userScrolledUp.value = false
  await nextTick()

  // 发送后重新聚焦输入框
  inputRef.value?.$el?.querySelector('textarea')?.focus()

  // 自主模式：启动流水线（SSE 流式推送）
  if (settingsStore.orchestrator.executionMode === 'auto' && store.currentSession) {
    await store.startPipelineExecution(
      store.currentSession.id,
      text,
      {
        mode: settingsStore.pipelineConfig.defaultMode,
        qualityThreshold: settingsStore.orchestrator.qualityGateThreshold,
        maxRetries: settingsStore.orchestrator.maxRetries,
      }
    )
    return
  }

  let agentType: string | undefined
  if (store.currentSession?.mode === 'group' && selectedAgentTypes.value.size > 0) {
    agentType = Array.from(selectedAgentTypes.value).join(',')
    selectedAgentTypes.value = new Set()
  }

  await store.sendMessageStream(text, agentType)
}

// ===== 模式切换 =====
function toggleExecutionMode() {
  const newMode = settingsStore.orchestrator.executionMode === 'manual' ? 'auto' : 'manual'
  settingsStore.setExecutionMode(newMode)
}

// ===== Pipeline 操作 =====
async function handleAbortPipeline() {
  try {
    await ElMessageBox.confirm('确定要中止当前流水线吗？', '中止流水线', {
      confirmButtonText: '确定中止',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await store.abortCurrentPipeline()
  } catch {}
}

async function handleSkipStage() {
  try {
    await store.skipCurrentStage()
  } catch {}
}

async function handleRefreshPipeline() {
  if (store.currentPipeline) {
    await store.refreshPipelineStatus(store.currentPipeline.id)
  }
}

async function handleApproveReview(subtaskId: string, feedback?: string) {
  await store.submitHumanReview(subtaskId, true, feedback)
}

async function handleRejectReview(subtaskId: string, feedback: string) {
  await store.submitHumanReview(subtaskId, false, feedback)
}

function handleOpenAudit() {
  workPanel.openAudit()
}

// ===== 导出 =====
async function handleExport() {
  const session = store.currentSession
  if (!session) return
  try {
    const exportData = {
      version: 1,
      exported_at: new Date().toISOString(),
      session: { title: session.title, mode: session.mode, agents: session.agents, agent_configs: session.agent_configs },
      messages: store.messages.map(m => ({ role: m.role, sender: m.sender, content: m.content, metadata: m.metadata, created_at: m.created_at })),
    }
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${session.title.replace(/[\\/:*?"<>|]/g, '_')}.json`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('对话已导出')
  } catch { ElMessage.error('导出失败') }
}

// ===== 分享 =====
async function handleShare() {
  const session = store.currentSession
  if (!session) return
  try {
    const { shareSession } = await import('@/api')
    const result = await shareSession(session.id)
    const fullUrl = `${window.location.origin}${result.share_url}`
    await navigator.clipboard.writeText(fullUrl)
    ElMessage.success('分享链接已复制到剪贴板')
  } catch {
    ElMessage.error('生成分享链接失败')
  }
}

// ===== 超时检测 =====
let timeoutTimer: ReturnType<typeof setTimeout> | null = null
watch(() => store.sending, (val) => {
  if (val) {
    timeoutTimer = setTimeout(() => {
      if (store.sending) {
        const hintMsg: ChatMessage = {
          id: `timeout-${Date.now()}`,
          session_id: store.currentSession?.id || '',
          seq: -1,
          role: 'system',
          sender: 'system',
          content: 'Agent 正在处理复杂任务，预计还需要一些时间...',
          metadata: { icon: 'Clock', action: null },
          created_at: new Date().toISOString(),
        }
        store.messages.push(hintMsg)
      }
    }, 30000)
  } else {
    if (timeoutTimer) { clearTimeout(timeoutTimer); timeoutTimer = null }
    // 流式结束后重新聚焦输入框
    nextTick(() => {
      inputRef.value?.$el?.querySelector('textarea')?.focus()
    })
  }
})

onMounted(() => {
  document.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleGlobalKeydown)
  if (timeoutTimer) clearTimeout(timeoutTimer)
})

function handleGlobalKeydown(e: KeyboardEvent) {
  const tag = (e.target as HTMLElement)?.tagName
  const isInput = tag === 'INPUT' || tag === 'TEXTAREA'
  if (e.key === 'Escape') {
    if (showSearch.value) { showSearch.value = false; searchKeyword.value = '' }
    if (showMentionPanel.value) showMentionPanel.value = false
    if (showSlashMenu.value) showSlashMenu.value = false
    return
  }
  if (isInput) return
  if (e.ctrlKey && e.key === 'ArrowUp') {
    e.preventDefault()
    const list = store.sessions
    if (list.length === 0) return
    const idx = store.currentSession ? list.findIndex(s => s.id === store.currentSession.id) : -1
    const prev = idx > 0 ? idx - 1 : list.length - 1
    store.selectSession(list[prev].id)
  }
  if (e.ctrlKey && e.key === 'ArrowDown') {
    e.preventDefault()
    const list = store.sessions
    if (list.length === 0) return
    const idx = store.currentSession ? list.findIndex(s => s.id === store.currentSession.id) : -1
    const next = idx < list.length - 1 ? idx + 1 : 0
    store.selectSession(list[next].id)
  }
}
</script>

<style scoped>
.chat-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  position: relative;
}

/* ===== 顶栏 ===== */
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  background: linear-gradient(90deg, #faf6f0 0%, #f5f0e8 100%);
  border-bottom: 1px solid var(--cn-border, #d9d0c1);
  flex-shrink: 0;
  position: relative;
}

.chat-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.3;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.header-title {
  font-size: 15px;
  font-weight: 600;
  display: flex;
  align-items: center;
}

.mode-badge { margin-left: 8px; }

.header-agents { display: flex; align-items: center; gap: 4px; }
.agent-chip { margin-left: 4px; }

.header-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }

/* ===== 自主执行模式切换 ===== */
.execution-mode-toggle {
  display: flex;
  align-items: center;
  margin-right: 12px;
}

.mode-switch {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: #f5f7fa;
  border-radius: 16px;
  cursor: pointer;
  transition: all 0.2s;
}

.mode-switch:hover {
  background: #ecf5ff;
}

.mode-label {
  font-size: 12px;
  color: #909399;
  transition: color 0.2s;
}

.mode-label.active {
  color: #409eff;
  font-weight: 600;
}

.search-bar { display: flex; align-items: center; gap: 4px; }
.search-count { font-size: 12px; color: #909399; white-space: nowrap; min-width: 32px; text-align: center; }

/* ===== 消息列表 ===== */
.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  background:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='200' viewBox='0 0 200 200'%3E%3Cpath d='M20 150 Q50 120 80 140 Q110 160 140 130 Q170 100 180 120' fill='none' stroke='%23d9d0c1' stroke-width='0.4' opacity='0.18'/%3E%3Cpath d='M10 60 Q30 40 60 55 Q80 70 100 50' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.12'/%3E%3Ccircle cx='150' cy='50' r='15' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.1'/%3E%3C/svg%3E"),
    linear-gradient(160deg, #f7f3ed 0%, #f5f0e6 50%, #efe8dc 100%);
  background-attachment: fixed;
}

/* ===== 系统消息 ===== */
.system-msg {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 6px 0;
  margin: 8px 0;
}

.system-msg-content {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  background: var(--cn-paper-dark, #efe8dc);
  border-radius: 20px;
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
}

.sys-icon { font-size: 14px; }

.sys-action {
  cursor: pointer;
  font-size: 11px;
}

.sys-time {
  font-size: 11px;
  color: #c0c4cc;
}

/* ===== 任务进度卡片 ===== */
.task-progress-card {
  margin: 8px 16px;
  padding: 14px;
  background: linear-gradient(135deg, #faf6f0 0%, #fff 100%);
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 10px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.04);
  max-width: 420px;
}

.task-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 14px;
  font-weight: 500;
}

.task-subtasks {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 10px;
}

.task-subtask {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  padding: 4px 8px;
  border-radius: 6px;
}

.task-subtask.task-status-pending { color: #909399; background: #f5f7fa; }
.task-subtask.task-status-running { color: #e6a23c; background: #fdf6ec; }
.task-subtask.task-status-done { color: #67c23a; background: #f0f9eb; }
.task-subtask.task-status-failed { color: #f56c6c; background: #fef0f0; }

.subtask-agent { font-size: 11px; color: #909399; margin-left: auto; }

/* ===== 轮次分组 ===== */
.round-divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 16px 0 10px;
  font-size: 12px;
  color: #909399;
  user-select: none;
}
.round-divider::before, .round-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: linear-gradient(to right, transparent, var(--cn-border, #d9d0c1), transparent);
}
.round-label {
  flex-shrink: 0;
  font-weight: 600;
  background: linear-gradient(135deg, var(--cn-paper-dark, #efe8dc), rgba(194, 58, 43, 0.06));
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 11px;
  color: var(--cn-vermilion, #c23a2b);
}

.round-messages {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 12px;
  margin: 0 -8px;
  background: linear-gradient(135deg, rgba(250, 246, 240, 0.6) 0%, rgba(245, 240, 232, 0.4) 100%);
  border-radius: 10px;
  border: 1px solid rgba(217, 208, 193, 0.3);
  animation: round-appear 0.4s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes round-appear {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.agent-reply-connector {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 2px 0 2px 28px;
  margin: -2px 0;
}

.reply-line {
  width: 2px;
  height: 12px;
  background: linear-gradient(to bottom, var(--from-color, #c0c4cc), var(--to-color, #c0c4cc));
  border-radius: 1px;
  opacity: 0.5;
}

.reply-arrow {
  opacity: 0.6;
  animation: reply-fade-in 0.3s ease-out;
}

@keyframes reply-fade-in {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 0.6; transform: translateY(0); }
}

/* ===== 打字指示器 ===== */
.typing-indicator {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 16px;
}

.typing-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
  animation: avatar-breathe 2s ease-in-out infinite;
}

@keyframes avatar-breathe {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.05); }
}

.typing-info { display: flex; flex-direction: column; gap: 4px; }
.typing-agent-name { font-size: 13px; font-weight: 500; }

.typing-dots { display: flex; gap: 4px; }
.typing-dots span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--cn-ink-light, #5a5a5a);
  animation: typing 1.2s infinite;
}
.typing-dots span:nth-child(2) { animation-delay: 0.2s; }
.typing-dots span:nth-child(3) { animation-delay: 0.4s; }

@keyframes typing {
  0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
  30% { transform: translateY(-5px); opacity: 1; }
}

.thinking-indicator {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 0;
}

.thinking-avatar {
  width: 36px;
  height: 36px;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.thinking-ring-outer {
  position: absolute;
  inset: 0;
  border-radius: 10px;
  border: 2px solid var(--cn-vermilion, #c23a2b);
  animation: thinking-ring-pulse 2s ease-in-out infinite;
}

@keyframes thinking-ring-pulse {
  0%, 100% { transform: scale(1); opacity: 0.6; }
  50% { transform: scale(1.15); opacity: 0; }
}

.thinking-inner {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: linear-gradient(135deg, var(--cn-vermilion, #c23a2b) 0%, var(--cn-gold, #c9a84c) 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  z-index: 1;
  animation: thinking-breathe 2s ease-in-out infinite;
}

@keyframes thinking-breathe {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.05); }
}

.thinking-text {
  display: flex;
  align-items: center;
  gap: 8px;
}

.thinking-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--cn-vermilion, #c23a2b);
  animation: thinking-text-fade 2s ease-in-out infinite;
}

@keyframes thinking-text-fade {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.thinking-dots span {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--cn-vermilion, #c23a2b);
  animation: typing 1.2s infinite;
}
.thinking-dots span:nth-child(2) { animation-delay: 0.2s; }
.thinking-dots span:nth-child(3) { animation-delay: 0.4s; }

.typing-status {
  display: flex;
  align-items: center;
  gap: 6px;
}

.typing-status-text {
  font-size: 11px;
  color: var(--cn-ink-light, #5a5a5a);
  animation: thinking-text-fade 2s ease-in-out infinite;
}

/* ===== 输入区 ===== */
.chat-input {
  display: flex;
  padding: 10px 16px;
  background: linear-gradient(90deg, #faf6f0 0%, #f5f0e8 100%);
  border-top: 1px solid var(--cn-border, #d9d0c1);
  flex-shrink: 0;
  position: relative;
}

.chat-input::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.3;
}

.input-wrapper { flex: 1; display: flex; flex-direction: column; gap: 6px; }

.mention-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.mention-label { font-size: 16px; font-weight: 700; color: var(--cn-vermilion, #c23a2b); }
.mention-tag { cursor: pointer; transition: all 0.15s; }
.mention-tag:hover { transform: scale(1.05); }
.mention-hint { font-size: 12px; color: var(--cn-ink-light, #5a5a5a); }

.auto-suggest-tag { cursor: pointer; }

.input-footer { display: flex; justify-content: space-between; }
.input-hint { font-size: 11px; color: #c0c4cc; }

.send-btn { margin-left: 10px; align-self: flex-end; }

/* ===== 空状态 ===== */
.chat-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='300' viewBox='0 0 300 300'%3E%3Cpath d='M30 200 Q80 150 130 180 Q180 210 230 160 Q280 110 290 150' fill='none' stroke='%23d9d0c1' stroke-width='0.5' opacity='0.2'/%3E%3Cpath d='M10 80 Q40 50 80 70 Q110 90 140 60' fill='none' stroke='%23d9d0c1' stroke-width='0.4' opacity='0.15'/%3E%3Ccircle cx='220' cy='70' r='20' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.1'/%3E%3Ccircle cx='60' cy='250' r='12' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.08'/%3E%3C/svg%3E"),
    linear-gradient(160deg, #f7f3ed 0%, #efe8dc 100%);
  background-attachment: fixed;
}

.empty-content { text-align: center; }
.empty-icon { font-size: 64px; margin-bottom: 16px; }
.empty-content h2 { font-size: 22px; font-weight: 600; margin-bottom: 8px; color: var(--cn-ink, #2c2c2c); }
.empty-content p { font-size: 14px; color: var(--cn-ink-light, #5a5a5a); margin-bottom: 24px; }
.empty-actions { display: flex; gap: 12px; justify-content: center; }

/* ===== Dark Mode ===== */
.app-dark .chat-header {
  background: var(--cn-paper-dark) !important;
  border-bottom-color: var(--cn-border) !important;
}

.app-dark .chat-main {
  background: var(--cn-paper) !important;
}

.app-dark .chat-input {
  background: var(--cn-paper-dark) !important;
  border-top-color: var(--cn-border) !important;
}

.app-dark .chat-input textarea {
  background: var(--cn-paper-dark) !important;
  color: var(--cn-ink) !important;
  border-color: var(--cn-border-light) !important;
}

.app-dark .chat-empty {
  background: var(--cn-paper) !important;
}

.app-dark .empty-content h2 { color: var(--cn-ink); }
.app-dark .empty-content p { color: var(--cn-ink-light); }

/* ===== 文件浏览器面板 ===== */
.file-browser-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 500;
  pointer-events: auto;
  background: rgba(0, 0, 0, 0.15);
}

.file-browser-panel {
  position: absolute;
  right: 16px;
  bottom: 90px;
  width: 380px;
  height: 480px;
  pointer-events: auto;
  border-radius: 10px;
  overflow: hidden;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.25);
  animation: slideUp 0.2s ease;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 文件浏览器深色模式 */
.app-dark .file-browser-overlay {
  background: rgba(0, 0, 0, 0.4);
}

.app-dark .file-browser-panel {
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
}

/* ===== Floating Pipeline Progress ===== */
.floating-pipeline {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 14px;
  margin: 0 0 8px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.app-dark .floating-pipeline {
  background: rgba(30, 30, 30, 0.92);
  border-color: #3a3a3a;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3);
}

.fp-stage-dots {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.fp-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #dcdfe6;
  transition: all 0.3s;
}

.fp-dot-inner {
  width: 100%;
  height: 100%;
  border-radius: 50%;
}

.fp-completed {
  background: #67c23a;
}

.fp-running {
  background: #e6a23c;
  animation: fp-pulse 1.5s ease-in-out infinite;
}

@keyframes fp-pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.7; transform: scale(1.2); }
}

.fp-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.fp-agent {
  font-size: 12px;
  font-weight: 600;
  color: #409eff;
  background: #ecf5ff;
  padding: 1px 6px;
  border-radius: 4px;
  flex-shrink: 0;
}

.app-dark .fp-agent {
  background: #1a2a3a;
  color: #66b1ff;
}

.fp-stage-label {
  font-size: 12px;
  color: #606266;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.app-dark .fp-stage-label {
  color: #a0a0a0;
}

.fp-progress-bar {
  flex: 1;
  max-width: 120px;
  height: 4px;
  background: #ebeef5;
  border-radius: 2px;
  overflow: hidden;
}

.app-dark .fp-progress-bar {
  background: #3a3a3a;
}

.fp-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #409eff, #67c23a);
  border-radius: 2px;
  transition: width 0.5s ease;
}

.fp-abort {
  flex-shrink: 0;
  padding: 2px !important;
}

/* Slide-down transition */
.slide-down-enter-active,
.slide-down-leave-active {
  transition: all 0.25s ease;
}

.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}
</style>

<style>
/* 全局流式光标样式 */
.streaming-cursor::after {
  content: '▊';
  animation: blink-cursor 0.8s step-end infinite;
  color: var(--cn-vermilion, #c23a2b);
  font-weight: normal;
}

@keyframes blink-cursor {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
</style>