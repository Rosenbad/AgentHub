<template>
  <div class="agent-sidebar" :class="{ collapsed }">
    <div class="sidebar-toggle" @click="$emit('update:collapsed', !collapsed)">
      <el-icon><ArrowLeft v-if="!collapsed" /><ArrowRight v-else /></el-icon>
    </div>

    <template v-if="!collapsed">
      <!-- 统计摘要 -->
      <div class="sidebar-stats">
        <div class="mini-stat">
          <span class="mini-stat-value">{{ agentCount }}</span>
          <span class="mini-stat-label">Agent</span>
        </div>
        <div class="mini-stat">
          <span class="mini-stat-value">{{ formatNum(totalCalls) }}</span>
          <span class="mini-stat-label">调用</span>
        </div>
        <div class="mini-stat">
          <span class="mini-stat-value">{{ avgSuccessRate }}%</span>
          <span class="mini-stat-label">成功率</span>
        </div>
        <div class="mini-stat">
          <span class="mini-stat-value">{{ formattedTokens }}</span>
          <span class="mini-stat-label">Token</span>
        </div>
      </div>

      <!-- 搜索 -->
      <div class="sidebar-search">
        <el-input
          :model-value="searchQuery"
          placeholder="搜索..."
          :prefix-icon="Search"
          clearable
          size="small"
          @update:model-value="$emit('update:searchQuery', $event)"
        />
      </div>

      <!-- 分类列表 -->
      <div class="sidebar-section-title">分类</div>
      <div class="category-list">
        <div
          v-for="cat in categories"
          :key="cat.key"
          class="category-item"
          :class="{ active: activeCategory === cat.key }"
          @click="$emit('scroll-to', cat.key)"
        >
          <span class="category-dot" :style="{ background: cat.color }" />
          <span class="category-label">{{ cat.label }}</span>
          <span class="category-count">{{ cat.count }}</span>
        </div>
      </div>

    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Search, ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
import type { AgentType, ExternalAgent, AgentStatsResponse } from '@/types'
import { AGENT_CATEGORIES } from '@/constants/agentCategories'

const props = defineProps<{
  collapsed: boolean
  internalAgents: AgentType
  externalAgents: ExternalAgent[]
  agentStats: AgentStatsResponse | null
  searchQuery: string
  activeCategory: string
}>()

defineEmits<{
  'update:collapsed': [value: boolean]
  'update:searchQuery': [value: string]
  'scroll-to': [categoryKey: string]
}>()

const agentCount = computed(() => Object.keys(props.internalAgents).length + props.externalAgents.length)
const totalCalls = computed(() => props.agentStats?.total_calls ?? 0)
const formattedTokens = computed(() => formatTokens(props.agentStats?.total_tokens ?? 0))

const avgSuccessRate = computed(() => {
  if (!props.agentStats) return '--'
  const keys = Object.keys(props.agentStats.agents)
  if (keys.length === 0) return '--'
  const total = keys.reduce((sum, k) => sum + props.agentStats.agents[k].success_rate, 0)
  return (total / keys.length * 100).toFixed(1)
})

const categories = computed(() => {
  return AGENT_CATEGORIES.map(cat => {
    let count = 0
    for (const type of cat.agentTypes) {
      if (props.internalAgents[type]) count++
    }
    count += props.externalAgents.filter(a =>
      a.skill_tags?.some(t => cat.matchTags.includes(t.toLowerCase()))
    ).length
    return { key: cat.key, label: cat.label, color: cat.color, count }
  }).filter(c => c.count > 0)
})

function formatNum(n: number): string {
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`
  return String(n)
}

function formatTokens(n: number): string {
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`
  return String(n)
}
</script>

<style scoped>
.agent-sidebar {
  width: 240px;
  flex-shrink: 0;
  background: var(--cn-paper-dark, linear-gradient(180deg, #faf6f0 0%, #f5f0e8 100%));
  border-right: 1px solid var(--cn-border, #d9d0c1);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  overflow-x: hidden;
  transition: width 0.25s ease;
  position: relative;
}

.agent-sidebar::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(180deg, transparent, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c), transparent);
  opacity: 0.25;
}

.agent-sidebar.collapsed {
  width: 40px;
}

.sidebar-toggle {
  position: absolute;
  top: 8px;
  right: 4px;
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  border-radius: 4px;
  color: var(--cn-ink-light, #5a5a5a);
  z-index: 1;
  transition: background 0.2s;
}

.sidebar-toggle:hover {
  background: var(--cn-paper-dark, #efe8dc);
  color: var(--cn-ink, #2c2c2c);
}

.sidebar-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 12px 12px 8px;
}

.mini-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 6px 4px;
  background: var(--cn-paper, linear-gradient(135deg, #fff 0%, #faf6f0 100%));
  border-radius: 8px;
  border: 1px solid var(--cn-border-light, #e8e0d4);
}

.mini-stat-value {
  font-size: 16px;
  font-weight: 700;
  color: var(--cn-ink, #2c2c2c);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.mini-stat-label {
  font-size: 10px;
  color: var(--cn-ink-light, #5a5a5a);
  margin-top: 2px;
}

.sidebar-search {
  padding: 8px 12px;
}

.sidebar-section-title {
  padding: 8px 12px 4px;
  font-size: 11px;
  font-weight: 600;
  color: var(--cn-ink-light, #5a5a5a);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.category-list {
  padding: 0 8px;
}

.category-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.15s;
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
}

.category-item:hover {
  background: var(--cn-paper-dark, #efe8dc);
}

.category-item.active {
  background: rgba(194, 58, 43, 0.08);
  color: var(--cn-vermilion, #c23a2b);
  font-weight: 500;
}

.category-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.category-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-count {
  font-size: 11px;
  color: var(--cn-ink-light, #5a5a5a);
  background: var(--cn-paper-dark, #efe8dc);
  padding: 1px 6px;
  border-radius: 10px;
  flex-shrink: 0;
}

/* ===== Dark Mode ===== */
.app-dark .agent-sidebar {
  background: var(--cn-paper-dark) !important;
  border-right-color: var(--cn-border) !important;
}

.app-dark .agent-sidebar::after {
  opacity: 0.15;
}

.app-dark .sidebar-search :deep(.el-input__wrapper) {
  background: var(--cn-paper) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .mini-stat {
  background: var(--cn-paper) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .mini-stat-value {
  color: var(--cn-ink) !important;
}

.app-dark .mini-stat-label {
  color: var(--cn-ink-light) !important;
}

.app-dark .sidebar-section-title {
  color: var(--cn-ink-light) !important;
}

.app-dark .category-item {
  color: var(--cn-ink-light) !important;
}

.app-dark .category-item:hover {
  background: var(--cn-cloud) !important;
  color: var(--cn-ink) !important;
}

.app-dark .category-item.active {
  background: rgba(232, 93, 78, 0.15) !important;
  color: var(--cn-vermilion) !important;
}

.app-dark .category-label {
  color: inherit;
}

.app-dark .category-count {
  background: var(--cn-paper) !important;
  color: var(--cn-ink-light) !important;
}
</style>
