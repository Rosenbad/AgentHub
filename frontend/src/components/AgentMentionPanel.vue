<template>
  <Teleport to="body">
    <div class="mention-overlay" v-if="visible" @click="close" @keydown="handleKeydown">
      <div class="mention-panel" :style="panelStyle" @click.stop>
        <div class="mention-search">
          <el-input
            ref="searchInput"
            v-model="searchText"
            size="small"
            placeholder="搜索 Agent..."
            prefix-icon="Search"
            clearable
            @keydown.stop="handleKeydown"
          />
        </div>
        <div class="mention-list">
          <div class="mention-section" v-if="recommendedList.length > 0">
            <div class="mention-section-title">推荐</div>
            <div
              v-for="a in recommendedList"
              :key="'rec-'+a.type"
              class="mention-item"
              :class="{ highlighted: highlightedIndex === a._idx, selected: selected.has(a.type) }"
              @click="selectAgent(a.type)"
              @mouseenter="highlightedIndex = a._idx"
            >
              <div class="mention-avatar" :style="{ background: agentColor(a.type) }">{{ a.type[0].toUpperCase() }}</div>
              <div class="mention-info">
                <div class="mention-name">{{ a.type }}</div>
                <div class="mention-desc">{{ a.desc }}</div>
              </div>
              <el-tag size="small" type="warning" effect="plain" class="mention-recommend">推荐</el-tag>
              <el-icon v-if="selected.has(a.type)" class="mention-check"><CircleCheck /></el-icon>
            </div>
          </div>
          <div class="mention-section-title" v-if="filteredList.length > 0">全部 Agent</div>
          <div
            v-for="a in filteredList"
            :key="a.type"
            class="mention-item"
            :class="{ highlighted: highlightedIndex === a._idx, selected: selected.has(a.type) }"
            @click="selectAgent(a.type)"
            @mouseenter="highlightedIndex = a._idx"
          >
            <div class="mention-avatar" :style="{ background: agentColor(a.type) }">{{ a.type[0].toUpperCase() }}</div>
            <div class="mention-info">
              <div class="mention-name">{{ a.type }}</div>
              <div class="mention-desc">{{ a.desc }}</div>
            </div>
            <div class="mention-tags">
              <el-tag size="small" type="info" effect="plain" v-for="tag in getAgentTags(a.type)" :key="tag">{{ tag }}</el-tag>
            </div>
            <div class="mention-status" :class="'status-online'"></div>
            <el-icon v-if="selected.has(a.type)" class="mention-check"><CircleCheck /></el-icon>
          </div>
          <div v-if="filteredList.length === 0 && recommendedList.length === 0" class="mention-empty">
            无匹配的 Agent
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { Search, CircleCheck } from '@element-plus/icons-vue'
import type { AgentType } from '@/types'
import { agentColors } from '@/constants/agentColors'

const props = defineProps<{
  visible: boolean
  position: { x: number; y: number }
  agents: AgentType
  selected: Set<string>
  recommended: string[]
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  'select': [agentType: string]
  'close': []
}>()

const searchText = ref('')
const highlightedIndex = ref(0)
const searchInput = ref<HTMLElement | null>(null)

function agentColor(type: string): string { return agentColors[type] || '#909399' }

const agentSkillTags: Record<string, string[]> = {
  llm: ['对话', '代码生成', '推理'],
  search: ['搜索', '信息检索'],
  code: ['代码审查', '代码生成'],
  print: ['格式化', '输出'],
}

function getAgentTags(type: string): string[] {
  return agentSkillTags[type] || []
}

interface AgentItem { type: string; desc: string; _idx: number }

const agentList = computed<AgentItem[]>(() => {
  const q = searchText.value.toLowerCase()
  let idx = 0
  return Object.entries(props.agents)
    .filter(([type, desc]) => !q || type.toLowerCase().includes(q) || desc.toLowerCase().includes(q))
    .map(([type, desc]) => ({ type, desc, _idx: idx++ }))
})

const recommendedList = computed<AgentItem[]>(() => {
  let idx = agentList.value.length
  return props.recommended
    .filter(r => !searchText.value || r.toLowerCase().includes(searchText.value.toLowerCase()))
    .map(r => {
      const desc = props.agents[r] || ''
      return { type: r, desc, _idx: idx++ }
    })
})

const filteredList = computed<AgentItem[]>(() =>
  agentList.value.filter(a => !props.recommended.includes(a.type))
)

const panelStyle = computed(() => ({
  left: Math.min(props.position.x, window.innerWidth - 340) + 'px',
  top: Math.max(8, props.position.y) + 'px',
}))

watch(() => props.visible, (val) => {
  if (val) {
    searchText.value = ''
    highlightedIndex.value = 0
    nextTick(() => {
      const input = document.querySelector('.mention-search input') as HTMLInputElement
      input?.focus()
    })
  }
})

function selectAgent(agentType: string) {
  emit('select', agentType)
}

function close() {
  emit('update:visible', false)
}

function handleKeydown(e: KeyboardEvent) {
  const totalItems = recommendedList.value.length + filteredList.value.length
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    highlightedIndex.value = Math.min(highlightedIndex.value + 1, totalItems - 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    highlightedIndex.value = Math.max(highlightedIndex.value - 1, 0)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    const all = [...recommendedList.value, ...filteredList.value]
    if (all[highlightedIndex.value]) {
      selectAgent(all[highlightedIndex.value].type)
    }
  } else if (e.key === 'Escape') {
    e.preventDefault()
    close()
  }
}
</script>

<style scoped>
.mention-overlay {
  position: fixed;
  inset: 0;
  z-index: 9998;
}

.mention-panel {
  position: absolute;
  width: 320px;
  max-height: 360px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  box-shadow: 0 12px 32px rgba(0,0,0,0.14);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.mention-search {
  padding: 8px;
  border-bottom: 1px solid #f0f0f0;
}

.mention-list {
  flex: 1;
  overflow-y: auto;
  padding: 4px;
}

.mention-section-title {
  padding: 6px 12px 4px;
  font-size: 11px;
  font-weight: 600;
  color: #909399;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.mention-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.12s;
}

.mention-item:hover, .mention-item.highlighted {
  background: #f0f2f5;
}

.mention-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  flex-shrink: 0;
}

.mention-info { flex: 1; min-width: 0; }
.mention-name { font-size: 13px; font-weight: 500; }
.mention-desc { font-size: 11px; color: #909399; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.mention-tags { display: flex; gap: 4px; flex-shrink: 0; }

.mention-recommend { flex-shrink: 0; }

.mention-status {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.mention-status.status-online { background: #67c23a; }

.mention-check { color: #409eff; flex-shrink: 0; }

.mention-empty {
  padding: 24px;
  text-align: center;
  font-size: 13px;
  color: #c0c4cc;
}
</style>