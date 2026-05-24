<template>
  <div class="agent-group" :data-category="category.key">
    <div class="group-header" @click="$emit('toggle')">
      <el-icon class="collapse-arrow" :class="{ collapsed }">
        <ArrowDown />
      </el-icon>
      <el-icon :style="{ color: category.color }" :size="18">
        <component :is="category.icon" />
      </el-icon>
      <span class="group-label">{{ category.label }}</span>
      <el-tag size="small" type="info" effect="plain" class="group-count">
        {{ totalCount }}
      </el-tag>
    </div>
    <transition name="slide">
      <div v-show="!collapsed" class="group-body">
        <div v-if="hasBoth" class="group-tabs">
          <button
            class="group-tab"
            :class="{ active: activeTab === 'all' }"
            @click.stop="activeTab = 'all'"
          >全部 ({{ totalCount }})</button>
          <button
            v-if="internalCount > 0"
            class="group-tab"
            :class="{ active: activeTab === 'internal' }"
            @click.stop="activeTab = 'internal'"
          >内部 ({{ internalCount }})</button>
          <button
            v-if="externalCount > 0"
            class="group-tab"
            :class="{ active: activeTab === 'external' }"
            @click.stop="activeTab = 'external'"
          >外部 ({{ externalCount }})</button>
        </div>
        <div class="group-cards">
          <slot v-if="activeTab !== 'external'" name="internal" />
          <slot v-if="activeTab !== 'internal'" name="external" />
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ArrowDown } from '@element-plus/icons-vue'
import type { AgentCategory } from '@/constants/agentCategories'

const props = defineProps<{
  category: AgentCategory
  totalCount: number
  collapsed: boolean
  internalCount: number
  externalCount: number
}>()

defineEmits<{
  toggle: []
}>()

const activeTab = ref<'all' | 'internal' | 'external'>('all')

const hasBoth = computed(() => props.internalCount > 0 && props.externalCount > 0)
</script>

<style scoped>
.agent-group {
  margin-bottom: 24px;
}

.group-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  cursor: pointer;
  user-select: none;
  transition: opacity 0.2s;
}

.group-header:hover {
  opacity: 0.8;
}

.collapse-arrow {
  font-size: 14px;
  transition: transform 0.25s;
  color: var(--cn-ink-light, #5a5a5a);
}

.collapse-arrow.collapsed {
  transform: rotate(-90deg);
}

.group-label {
  font-size: 15px;
  font-weight: 600;
  color: var(--cn-ink, #2c2c2c);
}

.group-count {
  margin-left: 4px;
}

.group-body {
  padding-top: 4px;
}

.group-tabs {
  display: flex;
  gap: 0;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--cn-border-light, #e8e0d4);
}

.group-tab {
  padding: 6px 16px;
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
}

.group-tab:hover {
  color: var(--cn-vermilion, #c23a2b);
}

.group-tab.active {
  color: var(--cn-vermilion, #c23a2b);
  border-bottom-color: var(--cn-vermilion, #c23a2b);
  font-weight: 500;
}

.group-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

.slide-enter-active,
.slide-leave-active {
  transition: all 0.25s ease;
  overflow: hidden;
}

.slide-enter-from,
.slide-leave-to {
  opacity: 0;
  max-height: 0;
  padding-top: 0;
}

/* ===== Dark Mode ===== */
.app-dark .group-label {
  color: var(--cn-ink) !important;
}

.app-dark .group-tabs {
  border-bottom-color: var(--cn-border) !important;
}

.app-dark .group-tab {
  color: var(--cn-ink-light) !important;
}

.app-dark .group-tab:hover {
  color: var(--cn-vermilion) !important;
}

.app-dark .group-tab.active {
  color: var(--cn-vermilion) !important;
  border-bottom-color: var(--cn-vermilion) !important;
}
</style>
