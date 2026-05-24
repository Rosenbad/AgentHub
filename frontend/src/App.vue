<template>
  <div class="app-shell" :class="{ 'app-dark': isDark }">
    <!-- 顶部导航栏 -->
    <header class="app-topbar">
      <div class="topbar-left">
        <div class="app-logo" @click="$router.push('/chat')">
          <span class="logo-seal">智</span>
          <span class="logo-text">AgentHub</span>
        </div>
        <nav class="topbar-nav">
          <router-link to="/chat" class="nav-item" :class="{ active: isChatRoute }">
            <el-icon><ChatDotRound /></el-icon>
            <span>聊天</span>
          </router-link>
          <router-link to="/workflows" class="nav-item" :class="{ active: isWorkflowRoute }">
            <el-icon><List /></el-icon>
            <span>工作流</span>
          </router-link>
          <router-link to="/agents" class="nav-item" :class="{ active: isAgentsRoute }">
            <el-icon><Monitor /></el-icon>
            <span>Agent</span>
          </router-link>
          <router-link to="/deploy" class="nav-item" :class="{ active: isDeployRoute }">
            <el-icon><Upload /></el-icon>
            <span>工作台</span>
          </router-link>
          <router-link to="/memory" class="nav-item" :class="{ active: isMemoryRoute }">
            <el-icon><Coin /></el-icon>
            <span>记忆</span>
          </router-link>
        </nav>
      </div>
      <div class="topbar-center">
        <div class="global-search" @click="showCommandPalette = true" title="Ctrl+K 全局命令">
          <el-icon><Search /></el-icon>
          <span class="search-placeholder">搜索会话、Agent、命令...</span>
          <kbd>Ctrl+K</kbd>
        </div>
      </div>
      <div class="topbar-right">
        <AgentDashboard
          :agents="dashboardAgents"
          :token-usage="tokenUsage"
          :today-tasks="todayTasks"
        />
        <div class="project-indicator" :title="currentProjectPath || '未设置项目'">
          <el-icon><Folder /></el-icon>
          <span class="project-name">{{ currentProjectName || '未连接' }}</span>
          <div class="connection-dot" :class="{ connected: !!currentProjectPath }"></div>
        </div>
        <div class="status-indicators">
          <el-tooltip :content="`Orchestrator: ${activeTaskCount} 活跃任务 · ${onlineAgentCount} Agent 在线`" placement="bottom">
            <div class="status-dot" :class="{ active: activeTaskCount > 0 }"></div>
          </el-tooltip>
          <span class="status-text">{{ onlineAgentCount }} Agent</span>
        </div>
        <el-tooltip :content="isDark ? '切换亮色模式' : '切换深色模式'" placement="bottom">
          <el-button size="small" text circle @click="toggleDark">
            <el-icon><Moon v-if="isDark" /><Sunny v-else /></el-icon>
          </el-button>
        </el-tooltip>
        <router-link to="/settings" class="settings-btn" title="设置">
          <el-icon><Setting /></el-icon>
        </router-link>
      </div>
    </header>

    <!-- 三栏主体 -->
    <div class="app-body">
      <!-- 左侧：会话列表 -->
      <SessionSidebar
        v-if="isChatRoute"
        class="app-sidebar-left"
      />

      <!-- 中间：主内容区 -->
      <main class="app-content" :class="{ 'chat-content': isChatRoute }">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>

    </div>

    <!-- 全局命令面板 -->
    <CommandPalette v-model:visible="showCommandPalette" />

    <!-- 快捷键提示 -->
    <div v-if="showShortcutHint" class="shortcut-hint" @click="hideShortcutHint">
      <span>按 <kbd>?</kbd> 查看快捷键</span>
    </div>

    <!-- 新手引导 -->
    <Onboarding />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ChatDotRound, List, Monitor, Upload, Search, Moon, Sunny, Setting, Folder, Coin } from '@element-plus/icons-vue'
import { useWorkflowStore } from '@/stores/workflow'
import { useChatStore } from '@/stores/chat'
import { useSettingsStore } from '@/stores/settings'
import { requestNotificationPermission } from '@/utils/notifications'
import SessionSidebar from '@/components/SessionSidebar.vue'
import CommandPalette from '@/components/CommandPalette.vue'
import Onboarding from '@/components/Onboarding.vue'
import AgentDashboard from '@/components/AgentDashboard.vue'
import type { AgentInfo } from '@/components/AgentDashboard.vue'

const route = useRoute()
const workflowStore = useWorkflowStore()
const chatStore = useChatStore()

const isChatRoute = computed(() => route.path.startsWith('/chat') || route.path === '/')
const isWorkflowRoute = computed(() => route.path.startsWith('/workflows') || route.path.startsWith('/runs'))
const isAgentsRoute = computed(() => route.path.startsWith('/agents'))
const isDeployRoute = computed(() => route.path.startsWith('/deploy'))
const isMemoryRoute = computed(() => route.path.startsWith('/memory'))

const showCommandPalette = ref(false)
const activeTaskCount = ref(0)
const onlineAgentCount = computed(() => Object.keys(chatStore.agents).length)
const showShortcutHint = ref(false)

const isDark = ref(false)

// 项目指示器
const currentProjectPath = ref('')
const currentProjectName = computed(() => {
  if (!currentProjectPath.value) return ''
  const parts = currentProjectPath.value.replace(/\\/g, '/').split('/')
  return parts[parts.length - 1] || ''
})

async function loadProjectPath() {
  try {
    const res = await fetch('/api/filesystem/project-path')
    if (res.ok) {
      const data = await res.json()
      currentProjectPath.value = data.project_path || ''
    }
  } catch {
    // 静默失败
  }
}

const dashboardAgents = computed<AgentInfo[]>(() => {
  const agents: AgentInfo[] = []
  Object.entries(chatStore.agents).forEach(([id, agent]) => {
    agents.push({
      id,
      name: agent.name || id,
      type: agent.type || 'default',
      status: agent.status || 'offline',
      currentTask: agent.currentTask,
      lastActivity: agent.lastActivity ? new Date(agent.lastActivity) : undefined,
      tasksCompleted: agent.tasksCompleted,
    })
  })
  return agents
})

const tokenUsage = computed(() => {
  return chatStore.agents ? Object.values(chatStore.agents).reduce((sum, a) => sum + (a.tokenUsage || 0), 0) : 0
})

const todayTasks = ref<number[]>([3, 5, 8, 6, 12, 7, 10])

function toggleDark() {
  isDark.value = !isDark.value
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('theme', isDark.value ? 'dark' : 'light')
}

function handleGlobalKeydown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
    e.preventDefault()
    showCommandPalette.value = true
  }

  if (e.key === '?' && !isInputFocused()) {
    showCommandPalette.value = true
  }
}

function isInputFocused(): boolean {
  const active = document.activeElement
  return active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement || (active as HTMLElement)?.isContentEditable === true
}

function hideShortcutHint() {
  showShortcutHint.value = false
}

onMounted(() => {
  workflowStore.loadAgents()
  chatStore.loadAgents()
  chatStore.loadSessions()
  loadProjectPath()

  // 定期刷新项目路径（每 30 秒）
  const projectRefreshTimer = setInterval(loadProjectPath, 30000)

  // Request desktop notification permission if enabled
  try {
    const settings = useSettingsStore()
    if (settings.notifications.desktopEnabled) {
      requestNotificationPermission()
    }
  } catch { /* settings not available */ }

  const saved = localStorage.getItem('theme')
  if (saved === 'dark') {
    isDark.value = true
    document.documentElement.classList.add('dark')
  }

  const hasSeenHints = localStorage.getItem('agentHub_shortcutHint')
  if (!hasSeenHints) {
    showShortcutHint.value = true
    setTimeout(() => {
      showShortcutHint.value = false
      localStorage.setItem('agentHub_shortcutHint', 'true')
    }, 5000)
  }

  document.addEventListener('keydown', handleGlobalKeydown)

  // 清理定时器
  onUnmounted(() => {
    clearInterval(projectRefreshTimer)
  })
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleGlobalKeydown)
})
</script>

<style>
/* ===== 全局 Reset ===== */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body, #app { height: 100%; overflow: hidden; font-family: 'Noto Serif SC', 'Source Han Serif SC', 'STSong', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
body { background: var(--cn-paper, #f7f3ed); color: var(--cn-ink, #2c2c2c); }
a { text-decoration: none; color: inherit; }

::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--cn-border, #d9d0c1); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--cn-ink-light, #5a5a5a); }

.fade-enter-active, .fade-leave-active { transition: opacity 0.15s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120' viewBox='0 0 120 120'%3E%3Cpath d='M30 80 Q40 60 50 70 Q60 80 70 65 Q80 50 90 60' fill='none' stroke='%23d9d0c1' stroke-width='0.5' opacity='0.3'/%3E%3Cpath d='M10 40 Q20 25 35 35 Q45 45 55 30' fill='none' stroke='%23d9d0c1' stroke-width='0.4' opacity='0.2'/%3E%3Ccircle cx='80' cy='30' r='12' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.15'/%3E%3Ccircle cx='25' cy='95' r='8' fill='none' stroke='%23d9d0c1' stroke-width='0.3' opacity='0.12'/%3E%3C/svg%3E"),
    linear-gradient(160deg, #f7f3ed 0%, #efe8dc 40%, #f5f0e6 100%);
  background-attachment: fixed;
}

.app-topbar {
  display: flex;
  align-items: center;
  height: 48px;
  padding: 0 12px;
  background: linear-gradient(90deg, #faf6f0 0%, #f5f0e8 100%);
  border-bottom: 1px solid var(--cn-border, #d9d0c1);
  flex-shrink: 0;
  z-index: 100;
  gap: 12px;
  position: relative;
}

.app-topbar::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.4;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
}

.app-logo {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  user-select: none;
}

.logo-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 2px solid var(--cn-vermilion, #c23a2b);
  border-radius: 4px;
  color: var(--cn-vermilion, #c23a2b);
  font-size: 16px;
  font-weight: 900;
  font-family: 'STKaiti', 'KaiTi', 'Noto Serif SC', serif;
  line-height: 1;
  transform: rotate(-3deg);
  transition: transform 0.3s;
  user-select: none;
}

.app-logo:hover .logo-seal {
  transform: rotate(0deg) scale(1.05);
}

.logo-text {
  font-size: 16px;
  font-weight: 700;
  color: var(--cn-vermilion, #c23a2b);
  letter-spacing: 1px;
  text-shadow: 0 1px 2px rgba(194, 58, 43, 0.1);
}

.topbar-nav {
  display: flex;
  align-items: center;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  transition: all 0.2s;
}

.nav-item:hover { background: var(--cn-paper-dark, #efe8dc); color: var(--cn-ink, #2c2c2c); }
.nav-item.active { background: rgba(194, 58, 43, 0.08); color: var(--cn-vermilion, #c23a2b); font-weight: 500; }

.topbar-center {
  flex: 1;
  display: flex;
  justify-content: center;
  min-width: 0;
}

.global-search {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  max-width: 480px;
  padding: 6px 12px;
  background: var(--cn-paper-dark, #efe8dc);
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  transition: all 0.2s;
  border: 1px solid transparent;
}

.global-search:hover { background: var(--cn-paper-dark, #efe8dc); border-color: var(--cn-border, #d9d0c1); }
.global-search .search-placeholder { flex: 1; }
.global-search kbd {
  padding: 1px 6px;
  background: var(--cn-paper, #f7f3ed);
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 4px;
  font-size: 11px;
  font-family: inherit;
  color: var(--cn-ink-light, #5a5a5a);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.status-indicators {
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c0c4cc;
}

.status-dot.active { background: var(--cn-jade, #3a8a7a); animation: pulse-dot 2s infinite; }

@keyframes pulse-dot {
  0%, 100% { box-shadow: 0 0 0 0 rgba(58, 138, 122, 0.4); }
  50% { box-shadow: 0 0 0 6px rgba(58, 138, 122, 0); }
}

.status-text { font-size: 12px; color: var(--cn-ink-light, #5a5a5a); }

.settings-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 6px;
  color: #606266;
  transition: all 0.15s;
}

.settings-btn:hover { background: #f0f2f5; color: #409eff; }

/* ===== 快捷键提示 ===== */
.shortcut-hint {
  position: fixed;
  bottom: 16px;
  right: 16px;
  background: rgba(0, 0, 0, 0.75);
  color: #fff;
  padding: 8px 14px;
  border-radius: 6px;
  font-size: 12px;
  z-index: 9999;
  cursor: pointer;
  animation: fadeInUp 0.3s ease;
}

.shortcut-hint kbd {
  display: inline-block;
  padding: 2px 6px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
  margin: 0 2px;
  font-family: inherit;
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ===== 三栏主体 ===== */
.app-body {
  display: flex;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.app-sidebar-left {
  width: 280px;
  flex-shrink: 0;
  background: linear-gradient(180deg, #faf6f0 0%, #f5f0e8 100%);
  border-right: 1px solid var(--cn-border, #d9d0c1);
  display: flex;
  flex-direction: column;
  position: relative;
}

.app-sidebar-left::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(180deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.25;
}

.app-content {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  background: var(--cn-paper, #f7f3ed);
}

.chat-content {
  background: linear-gradient(135deg, #f7f3ed 0%, #efe8dc 50%, #f5f0e6 100%);
}

.app-sidebar-right {
  flex-shrink: 0;
  background: linear-gradient(180deg, #faf6f0 0%, #f5f0e8 100%);
  border-left: 1px solid var(--cn-border, #d9d0c1);
  position: relative;
}

.app-sidebar-right::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(180deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.25;
}

/* ===== Dark Mode ===== */
.app-dark.app-shell {
  background: var(--cn-paper) !important;
}

.app-dark .app-topbar {
  background: var(--cn-paper-dark) !important;
  border-bottom-color: var(--cn-border) !important;
}

.app-dark .app-topbar::after {
  opacity: 0.2;
}

.app-dark .app-sidebar-left {
  background: var(--cn-paper-dark) !important;
  border-right-color: var(--cn-border) !important;
}

.app-dark .app-content {
  background: var(--cn-paper) !important;
}

.app-dark .chat-content {
  background: var(--cn-paper) !important;
}

.app-dark .nav-item {
  color: var(--cn-ink-light);
}

.app-dark .nav-item:hover {
  background: rgba(200, 190, 170, 0.08);
  color: var(--cn-ink);
}

.app-dark .nav-item.active {
  background: rgba(194, 58, 43, 0.15);
}

.app-dark .global-search {
  background: var(--cn-paper-dark);
  color: var(--cn-ink-light);
}

.app-dark .global-search:hover {
  border-color: var(--cn-border);
}

.app-dark .global-search kbd {
  background: var(--cn-paper);
  border-color: var(--cn-border);
  color: var(--cn-ink-light);
}

.app-dark .status-text {
  color: var(--cn-ink-light);
}

.app-dark .settings-btn {
  color: var(--cn-ink-light);
}

.app-dark .settings-btn:hover {
  background: rgba(200, 190, 170, 0.08);
  color: var(--cn-vermilion);
}

.app-dark .logo-text {
  text-shadow: none;
}

/* ===== 项目指示器 ===== */
.project-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: var(--cn-paper-dark, #efe8dc);
  border-radius: 6px;
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  max-width: 200px;
  overflow: hidden;
}

.project-indicator .el-icon {
  font-size: 14px;
  color: var(--cn-gold, #c9a84c);
}

.project-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.connection-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c0c4cc;
  flex-shrink: 0;
}

.connection-dot.connected {
  background: var(--cn-jade, #3a8a7a);
  animation: pulse-dot 2s infinite;
}

.app-dark .project-indicator {
  background: rgba(200, 190, 170, 0.08);
  color: var(--cn-ink-light);
}
</style>
