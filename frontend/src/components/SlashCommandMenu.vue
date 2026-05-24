<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="slash-menu"
      :style="menuStyle"
      @click.stop
    >
      <div class="slash-menu-header">
        <span class="slash-menu-title">快捷命令</span>
        <span class="slash-menu-hint">↑↓ 导航 · Tab/Enter 选择 · Esc 关闭</span>
      </div>
      <div class="slash-menu-body" ref="menuBodyRef">
        <template v-if="filteredCommands.length > 0">
          <template v-for="cat in filteredCategories" :key="cat">
            <div class="slash-menu-category">
              {{ categoryLabels[cat] || cat }}
            </div>
            <div
              v-for="(cmd, index) in getCommandsByCategory(cat)"
              :key="cmd.id"
              class="slash-menu-item"
              :class="{ highlighted: getGlobalIndex(cmd.id) === highlightedIndex }"
              @click="handleSelect(cmd)"
              @mouseenter="highlightedIndex = getGlobalIndex(cmd.id)"
            >
              <span class="cmd-icon">{{ cmd.icon }}</span>
              <div class="cmd-info">
                <div class="cmd-name">
                  <span class="cmd-primary">/{{ cmd.name }}</span>
                  <span
                    v-for="alias in cmd.aliases.slice(1, 3)"
                    :key="alias"
                    class="cmd-alias"
                  >{{ alias }}</span>
                </div>
                <div class="cmd-desc">{{ cmd.description }}</div>
              </div>
              <span v-if="cmd.requiresArgs" class="cmd-args-hint">需要参数</span>
            </div>
          </template>
        </template>
        <div v-else class="slash-menu-empty">
          <span>未找到匹配的命令</span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { SLASH_COMMANDS, categoryLabels } from '@/constants/slashCommands'
import type { SlashCommandFull } from '@/constants/slashCommands'

interface Props {
  visible: boolean
  query: string
  position: { x: number; y: number }
}

interface Emits {
  (e: 'update:visible', val: boolean): void
  (e: 'select', cmd: SlashCommandFull): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const menuBodyRef = ref<HTMLElement | null>(null)
const highlightedIndex = ref(0)

/**
 * 根据查询过滤命令
 */
const filteredCommands = computed<SlashCommandFull[]>(() => {
  if (!props.query) return SLASH_COMMANDS as SlashCommandFull[]
  const q = props.query.toLowerCase()
  return (SLASH_COMMANDS as SlashCommandFull[]).filter(cmd => {
    if (cmd.name.toLowerCase().includes(q)) return true
    if (cmd.aliases.some(a => a.toLowerCase().includes(q))) return true
    if (cmd.description.toLowerCase().includes(q)) return true
    return false
  })
})

/**
 * 获取过滤后的分类列表
 */
const filteredCategories = computed(() => {
  const cats = new Set<string>()
  filteredCommands.value.forEach(cmd => cats.add(cmd.category))
  const order = ['workflow', 'agent', 'action', 'config']
  return order.filter(c => cats.has(c as any))
})

/**
 * 获取指定分类的命令
 */
function getCommandsByCategory(cat: string): SlashCommandFull[] {
  return filteredCommands.value.filter(cmd => cmd.category === cat)
}

/**
 * 获取命令的全局索引
 */
function getGlobalIndex(cmdId: string): number {
  return filteredCommands.value.findIndex(cmd => cmd.id === cmdId)
}

/**
 * 计算菜单样式 — 确保不超出视口
 */
const menuStyle = computed(() => {
  const x = props.position.x
  let y = props.position.y
  // 菜单高度约 360px，如果上方空间不足则向下展开
  if (y - 370 < 0) {
    y = props.position.y + 48 // 放到输入框下方
  } else {
    y = y - 370 // 放到输入框上方
  }
  return {
    left: `${x}px`,
    top: `${Math.max(8, y)}px`,
  }
})

/**
 * 处理命令选择
 */
function handleSelect(cmd: SlashCommandFull) {
  emit('update:visible', false)
  emit('select', cmd)
}

/**
 * 滚动到高亮项
 */
function scrollToHighlighted() {
  nextTick(() => {
    const el = menuBodyRef.value?.querySelector('.slash-menu-item.highlighted')
    el?.scrollIntoView({ block: 'nearest' })
  })
}

/**
 * 向上导航
 */
function navigateUp() {
  if (highlightedIndex.value > 0) {
    highlightedIndex.value--
    scrollToHighlighted()
  }
}

/**
 * 向下导航
 */
function navigateDown() {
  if (highlightedIndex.value < filteredCommands.value.length - 1) {
    highlightedIndex.value++
    scrollToHighlighted()
  }
}

/**
 * 确认选择当前高亮项
 */
function confirmSelection() {
  const cmd = filteredCommands.value[highlightedIndex.value]
  if (cmd) {
    handleSelect(cmd)
  }
}

/**
 * 关闭菜单
 */
function closeMenu() {
  emit('update:visible', false)
}

/**
 * 暴露方法给父组件
 */
defineExpose({
  navigateUp,
  navigateDown,
  confirmSelection,
  closeMenu,
})

/**
 * 当过滤结果变化时重置高亮索引
 */
watch(filteredCommands, () => {
  highlightedIndex.value = 0
})
</script>

<style scoped>
.slash-menu {
  position: fixed;
  width: 400px;
  max-height: 360px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  box-shadow: 0 -8px 32px rgba(0, 0, 0, 0.12);
  overflow: hidden;
  z-index: 9999;
  display: flex;
  flex-direction: column;
}

.slash-menu-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid #f0f0f0;
  background: #fafbfc;
}

.slash-menu-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.slash-menu-hint {
  font-size: 11px;
  color: #c0c4cc;
}

.slash-menu-body {
  flex: 1;
  overflow-y: auto;
  padding: 6px 0;
}

.slash-menu-category {
  padding: 8px 14px 4px;
  font-size: 11px;
  font-weight: 600;
  color: #909399;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.slash-menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  cursor: pointer;
  transition: background 0.12s;
}

.slash-menu-item:hover,
.slash-menu-item.highlighted {
  background: #f0f2f5;
}

.slash-menu-item.highlighted {
  background: #ecf5ff;
}

.cmd-icon {
  font-size: 18px;
  flex-shrink: 0;
  width: 24px;
  text-align: center;
}

.cmd-info {
  flex: 1;
  min-width: 0;
}

.cmd-name {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.cmd-primary {
  font-weight: 600;
  font-size: 13px;
  color: #303133;
}

.cmd-alias {
  font-size: 11px;
  color: #909399;
  padding: 1px 4px;
  background: #f5f7fa;
  border-radius: 3px;
}

.cmd-desc {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cmd-args-hint {
  font-size: 10px;
  color: #e6a23c;
  padding: 2px 6px;
  background: #fdf6ec;
  border-radius: 4px;
  flex-shrink: 0;
}

.slash-menu-empty {
  padding: 24px;
  text-align: center;
  color: #909399;
  font-size: 13px;
}

/* ===== Dark Mode ===== */
.app-dark .slash-menu {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
  box-shadow: 0 -8px 32px rgba(0, 0, 0, 0.4);
}

.app-dark .slash-menu-header {
  background: var(--cn-paper);
  border-bottom-color: var(--cn-border);
}

.app-dark .slash-menu-title {
  color: var(--cn-ink);
}

.app-dark .slash-menu-hint {
  color: var(--cn-ink-light);
}

.app-dark .slash-menu-category {
  color: var(--cn-ink-light);
}

.app-dark .slash-menu-item:hover,
.app-dark .slash-menu-item.highlighted {
  background: var(--cn-cloud);
}

.app-dark .slash-menu-item.highlighted {
  background: rgba(194, 58, 43, 0.12);
}

.app-dark .cmd-primary {
  color: var(--cn-ink);
}

.app-dark .cmd-alias {
  background: var(--cn-paper);
  color: var(--cn-ink-light);
}

.app-dark .cmd-desc {
  color: var(--cn-ink-light);
}

.app-dark .cmd-args-hint {
  background: rgba(230, 162, 60, 0.15);
  color: #e0c878;
}

.app-dark .slash-menu-empty {
  color: var(--cn-ink-light);
}
</style>
