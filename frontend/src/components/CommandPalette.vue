<template>
  <Teleport to="body">
    <div class="command-palette-overlay" v-if="visible" @click.self="close">
      <div class="command-palette" @click.stop>
        <div class="cp-search">
          <el-icon class="cp-search-icon"><Search /></el-icon>
          <input
            ref="searchInputRef"
            v-model="query"
            class="cp-search-input"
            placeholder="输入命令搜索..."
            @keydown="handleKeydown"
          />
          <kbd class="cp-search-hint">ESC</kbd>
        </div>

        <div class="cp-results" ref="resultsRef">
          <template v-if="filteredGroups.length > 0">
            <div v-for="(group, gi) in filteredGroups" :key="gi" class="cp-group">
              <div class="cp-group-label">{{ group.label }}</div>
              <div
                v-for="(cmd, ci) in group.commands"
                :key="`${gi}-${ci}`"
                class="cp-item"
                :class="{ active: activeGroupIndex === gi && activeCmdIndex === ci }"
                @click="execute(cmd)"
                @mouseenter="activeGroupIndex = gi; activeCmdIndex = ci"
              >
                <el-icon class="cp-item-icon" v-if="cmd.icon">
                  <component :is="cmd.icon" />
                </el-icon>
                <span class="cp-item-emoji" v-else-if="cmd.emoji">{{ cmd.emoji }}</span>
                <span class="cp-item-label">{{ cmd.label }}</span>
                <span class="cp-item-desc" v-if="cmd.description">{{ cmd.description }}</span>
                <kbd class="cp-item-shortcut" v-if="cmd.shortcut">{{ cmd.shortcut }}</kbd>
              </div>
            </div>
          </template>

          <div class="cp-empty" v-else>
            <el-empty description="未找到匹配的命令" :image-size="48" />
          </div>
        </div>

        <div class="cp-footer">
          <span class="cp-footer-hint">
            <kbd>↑↓</kbd> 导航 <kbd>Enter</kbd> 执行 <kbd>Esc</kbd> 关闭
          </span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { Search, ChatDotRound, UserFilled, Connection, Setting, Plus, TrendCharts, Moon } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { useWorkPanelStore } from '@/stores/workPanel'
import { SLASH_COMMANDS } from '@/constants/slashCommands'

interface Command {
  id: string
  label: string
  description?: string
  icon?: any
  emoji?: string
  shortcut?: string
  action: () => void
}

interface CommandGroup {
  label: string
  commands: Command[]
}

const RECENT_KEY = 'agentHub_commandRecent'

const props = defineProps<{
  visible: boolean
}>()

const emit = defineEmits<{
  (e: 'update:visible', val: boolean): void
}>()

const router = useRouter()
const chatStore = useChatStore()
const workPanelStore = useWorkPanelStore()

const query = ref('')
const searchInputRef = ref<HTMLInputElement | null>(null)
const resultsRef = ref<HTMLElement | null>(null)
const activeGroupIndex = ref(0)
const activeCmdIndex = ref(0)

const recentCommands = ref<Command[]>(loadRecent())

function loadRecent(): Command[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY)
    if (raw) {
      const ids = JSON.parse(raw) as string[]
      return ids.map(id => allCommandsFlat.find(c => c.id === id)).filter(Boolean) as Command[]
    }
  } catch {}
  return []
}

function saveRecent(cmd: Command) {
  try {
    const ids = recentCommands.value.map(c => c.id)
    const filtered = ids.filter(id => id !== cmd.id)
    filtered.unshift(cmd.id)
    const trimmed = filtered.slice(0, 6)
    localStorage.setItem(RECENT_KEY, JSON.stringify(trimmed))
    recentCommands.value = allCommandsFlat.filter(c => trimmed.includes(c.id))
  } catch {}
}

function navigateTo(path: string) {
  router.push(path)
  close()
}

const navigationCommands: Command[] = [
  { id: 'nav-chat', label: '前往聊天', description: '/chat', icon: ChatDotRound, shortcut: 'Ctrl+1', action: () => navigateTo('/chat') },
  { id: 'nav-agents', label: 'Agent 管理', description: '/agents', icon: UserFilled, shortcut: 'Ctrl+2', action: () => navigateTo('/agents') },
  { id: 'nav-workflows', label: '工作流', description: '/workflows', icon: Connection, shortcut: 'Ctrl+3', action: () => navigateTo('/workflows') },
  { id: 'nav-settings', label: '设置', description: '/settings', icon: Setting, shortcut: 'Ctrl+4', action: () => navigateTo('/settings') },
]

const sessionCommands: Command[] = [
  {
    id: 'session-new',
    label: '新建会话',
    description: '创建一个新的 AI 对话',
    icon: Plus,
    action: () => {
      close()
      ElMessage.success('请使用侧边栏"新对话"按钮创建会话')
    },
  },
  {
    id: 'session-search',
    label: '搜索会话',
    description: '在当前会话列表中搜索',
    icon: Search,
    action: () => {
      close()
      ElMessage.info('请在侧边栏搜索框输入关键词')
    },
  },
]

const operationCommands: Command[] = [
  {
    id: 'op-diff',
    label: '打开 Diff 面板',
    description: '查看代码变更差异',
    icon: TrendCharts,
    shortcut: 'Ctrl+Shift+D',
    action: () => {
      workPanelStore.switchTab('diff')
      close()
    },
  },
  {
    id: 'op-darkmode',
    label: '切换深色模式',
    description: '切换应用主题',
    icon: Moon,
    action: () => {
      const isDark = document.documentElement.classList.contains('dark')
      if (isDark) {
        document.documentElement.classList.remove('dark')
        localStorage.setItem('agentHub_theme', 'light')
        ElMessage.success('已切换至浅色模式')
      } else {
        document.documentElement.classList.add('dark')
        localStorage.setItem('agentHub_theme', 'dark')
        ElMessage.success('已切换至深色模式')
      }
      close()
    },
  },
]

/**
 * 快捷命令列表（从 SlashCommandMenu 导入）
 */
const slashCommands: Command[] = SLASH_COMMANDS.map(cmd => ({
  id: `slash-${cmd.id}`,
  label: `/${cmd.name}`,
  description: cmd.description,
  emoji: cmd.icon,
  shortcut: cmd.aliases[1] || undefined,
  action: () => {
    close()
    navigateTo('/chat')
    setTimeout(() => {
      ElMessage.info(`请在输入框输入 /${cmd.name} 触发命令`)
    }, 500)
  },
}))

const allCommandsFlat = [
  ...navigationCommands,
  ...sessionCommands,
  ...operationCommands,
  ...slashCommands,
]

const allGroups = computed<CommandGroup[]>(() => {
  const groups: CommandGroup[] = [
    { label: '导航', commands: filterGroup(navigationCommands) },
    { label: '会话', commands: filterGroup(sessionCommands) },
    { label: '操作', commands: filterGroup(operationCommands) },
    { label: '快捷命令', commands: filterGroup(slashCommands) },
  ]
  if (recentCommands.value.length > 0 && !query.value) {
    groups.unshift({ label: '最近使用', commands: recentCommands.value })
  }
  return groups
})

const filteredGroups = computed(() => {
  return allGroups.value.filter(g => g.commands.length > 0)
})

function filterGroup(commands: Command[]): Command[] {
  if (!query.value) return commands
  const q = query.value.toLowerCase()
  return commands.filter(c =>
    c.label.toLowerCase().includes(q) ||
    (c.description && c.description.toLowerCase().includes(q)) ||
    (c.shortcut && c.shortcut.toLowerCase().includes(q)),
  )
}

function close() {
  emit('update:visible', false)
}

function execute(cmd: Command) {
  saveRecent(cmd)
  cmd.action()
}

function scrollActiveIntoView() {
  nextTick(() => {
    const el = resultsRef.value?.querySelector('.cp-item.active')
    el?.scrollIntoView({ block: 'nearest' })
  })
}

function getFlatFiltered(): { groupIndex: number; cmdIndex: number }[] {
  const result: { groupIndex: number; cmdIndex: number }[] = []
  filteredGroups.value.forEach((g, gi) => {
    g.commands.forEach((_, ci) => {
      result.push({ groupIndex: gi, cmdIndex: ci })
    })
  })
  return result
}

function handleKeydown(e: KeyboardEvent) {
  const flat = getFlatFiltered()
  if (flat.length === 0) return

  let currentFlatIndex = flat.findIndex(
    f => f.groupIndex === activeGroupIndex.value && f.cmdIndex === activeCmdIndex.value,
  )
  if (currentFlatIndex === -1) currentFlatIndex = 0

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    currentFlatIndex = (currentFlatIndex + 1) % flat.length
    activeGroupIndex.value = flat[currentFlatIndex].groupIndex
    activeCmdIndex.value = flat[currentFlatIndex].cmdIndex
    scrollActiveIntoView()
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    currentFlatIndex = (currentFlatIndex - 1 + flat.length) % flat.length
    activeGroupIndex.value = flat[currentFlatIndex].groupIndex
    activeCmdIndex.value = flat[currentFlatIndex].cmdIndex
    scrollActiveIntoView()
  } else if (e.key === 'Enter') {
    e.preventDefault()
    const item = flat[currentFlatIndex]
    if (item) {
      const cmd = filteredGroups.value[item.groupIndex].commands[item.cmdIndex]
      if (cmd) execute(cmd)
    }
  } else if (e.key === 'Escape') {
    e.preventDefault()
    close()
  }
}

watch(() => props.visible, (val) => {
  if (val) {
    query.value = ''
    activeGroupIndex.value = 0
    activeCmdIndex.value = 0
    nextTick(() => {
      searchInputRef.value?.focus()
    })
  }
})
</script>

<style scoped>
.command-palette-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  background: rgba(0, 0, 0, 0.35);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 15vh;
  backdrop-filter: blur(2px);
}

.command-palette {
  width: 560px;
  max-height: 480px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.18), 0 0 0 1px rgba(0, 0, 0, 0.06);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.cp-search {
  display: flex;
  align-items: center;
  padding: 14px 16px;
  border-bottom: 1px solid #ebeef5;
  gap: 10px;
}

.cp-search-icon {
  font-size: 18px;
  color: #909399;
  flex-shrink: 0;
}

.cp-search-input {
  flex: 1;
  border: none;
  outline: none;
  font-size: 15px;
  color: #303133;
  background: transparent;
  font-family: inherit;
}

.cp-search-input::placeholder {
  color: #c0c4cc;
}

.cp-search-hint {
  display: inline-block;
  padding: 2px 8px;
  font-size: 11px;
  color: #909399;
  background: #f0f2f5;
  border-radius: 4px;
  font-family: 'Fira Code', 'Consolas', monospace;
  letter-spacing: 0.5px;
}

.cp-results {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
  max-height: 320px;
}

.cp-group {
  margin-bottom: 4px;
}

.cp-group-label {
  padding: 6px 12px 4px;
  font-size: 11px;
  font-weight: 600;
  color: #909399;
  text-transform: uppercase;
  letter-spacing: 0.8px;
}

.cp-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.12s;
}

.cp-item:hover,
.cp-item.active {
  background: #f0f2f5;
}

.cp-item.active {
  background: #ecf5ff;
}

.cp-item-icon,
.cp-item-emoji {
  font-size: 17px;
  color: #606266;
  flex-shrink: 0;
  width: 20px;
  text-align: center;
}

.cp-item.active .cp-item-icon,
.cp-item.active .cp-item-emoji {
  color: #409eff;
}

.cp-item-label {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
  white-space: nowrap;
}

.cp-item-desc {
  font-size: 12px;
  color: #909399;
  margin-left: auto;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cp-item-shortcut {
  display: inline-block;
  padding: 2px 6px;
  font-size: 11px;
  color: #909399;
  background: #f0f2f5;
  border-radius: 4px;
  font-family: 'Fira Code', 'Consolas', monospace;
  white-space: nowrap;
  flex-shrink: 0;
}

.cp-item.active .cp-item-shortcut {
  background: #d9ecff;
  color: #409eff;
}

.cp-empty {
  padding: 24px;
  display: flex;
  justify-content: center;
}

.cp-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 8px 16px;
  border-top: 1px solid #ebeef5;
  background: #fafbfc;
}

.cp-footer-hint {
  font-size: 11px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 4px;
}

.cp-footer-hint kbd {
  display: inline-block;
  padding: 1px 5px;
  font-size: 10px;
  color: #909399;
  background: #fff;
  border: 1px solid #dcdfe6;
  border-radius: 3px;
  font-family: 'Fira Code', 'Consolas', monospace;
}

/* ===== Dark Mode ===== */
.app-dark .palette-overlay {
  background: rgba(0, 0, 0, 0.6);
}

.app-dark .palette-box {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.5);
}

.app-dark .palette-input :deep(.el-input__wrapper) {
  background: var(--cn-paper) !important;
  border-color: var(--cn-border) !important;
  color: var(--cn-ink) !important;
}

.app-dark .palette-hint {
  color: var(--cn-ink-light);
}

.app-dark .palette-results {
  border-top-color: var(--cn-border);
}

.app-dark .palette-group-label {
  color: var(--cn-ink-light);
}

.app-dark .palette-item {
  color: var(--cn-ink);
}

.app-dark .palette-item:hover,
.app-dark .palette-item.active {
  background: var(--cn-cloud);
}

.app-dark .palette-item.active {
  background: rgba(194, 58, 43, 0.12);
}

.app-dark .palette-item-desc {
  color: var(--cn-ink-light);
}

.app-dark .palette-empty {
  color: var(--cn-ink-light);
}

.app-dark .palette-footer {
  border-top-color: var(--cn-border);
}

.app-dark .palette-footer kbd {
  background: var(--cn-paper);
  border-color: var(--cn-border);
  color: var(--cn-ink-light);
}
</style>