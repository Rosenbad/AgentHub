<template>
  <div class="node-library" :class="{ collapsed }" :style="{ width: collapsed ? '40px' : width + 'px' }">
    <div class="nl-header">
      <span v-if="!collapsed" class="nl-title">节点库</span>
      <el-button text @click="$emit('toggleCollapse')" class="nl-toggle-btn">
        <el-icon><component :is="collapsed ? DArrowRight : DArrowLeft" /></el-icon>
      </el-button>
    </div>
    <div v-if="!collapsed" class="nl-body">
      <div class="nl-search">
        <el-input
          v-model="search"
          placeholder="搜索节点..."
          size="small"
          :prefix-icon="Search"
          clearable
        />
      </div>
      <div v-for="group in filteredGroups" :key="group.category" class="nl-group">
        <div class="nl-group-header" @click="toggleGroup(group.category)">
          <span class="nl-group-label">{{ group.icon }} {{ group.label }}</span>
          <span class="nl-group-arrow">{{ expandedGroups.has(group.category) ? '▾' : '▸' }}</span>
        </div>
        <div v-if="expandedGroups.has(group.category)" class="nl-items">
          <el-tooltip
            v-for="node in group.nodes"
            :key="node.type"
            :content="node.description"
            placement="right"
            :show-after="500"
          >
            <div
              class="nl-item"
              draggable="true"
              @dragstart="onDragStart($event, node)"
              @click="$emit('addNode', node.type)"
            >
              <span class="nl-item-icon">{{ node.icon }}</span>
              <span class="nl-item-label">{{ node.label }}</span>
            </div>
          </el-tooltip>
        </div>
      </div>
      <div class="nl-footer">
        <el-button size="small" text>
          <el-icon><FolderOpened /></el-icon>
          加载模板
        </el-button>
        <el-button size="small" text>
          <el-icon><Upload /></el-icon>
          保存模板
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { DArrowLeft, DArrowRight, Search, FolderOpened, Upload } from '@element-plus/icons-vue'
import { NODE_DEFINITIONS, CATEGORY_GROUPS, getNodesByCategory, type WfNodeCategory, type WfNodeDefinition } from '@/constants/workflowNodes'

const props = withDefaults(defineProps<{
  collapsed?: boolean
  width?: number
}>(), {
  collapsed: false,
  width: 240,
})

defineEmits<{
  toggleCollapse: []
  addNode: [type: string]
}>()

const search = ref('')
const expandedGroups = ref(new Set<WfNodeCategory>(CATEGORY_GROUPS.map(g => g.category)))

const filteredGroups = computed(() => {
  const keyword = search.value.toLowerCase().trim()
  return CATEGORY_GROUPS
    .map(group => {
      const allNodes = getNodesByCategory(group.category)
      const filtered = keyword
        ? allNodes.filter(n => n.label.toLowerCase().includes(keyword) || n.description.toLowerCase().includes(keyword))
        : allNodes
      return { ...group, nodes: filtered }
    })
    .filter(group => group.nodes.length > 0)
})

function toggleGroup(category: WfNodeCategory) {
  if (expandedGroups.value.has(category)) {
    expandedGroups.value.delete(category)
  } else {
    expandedGroups.value.add(category)
  }
}

function onDragStart(event: DragEvent, node: WfNodeDefinition) {
  if (!event.dataTransfer) return
  event.dataTransfer.setData('wf-node-type', node.type)
  event.dataTransfer.effectAllowed = 'copy'

  const ghost = document.createElement('div')
  ghost.style.cssText = `
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    background: #fff;
    border: 1px solid #409eff;
    border-radius: 6px;
    font-size: 13px;
    color: #303133;
    box-shadow: 0 2px 8px rgba(0,0,0,0.15);
    pointer-events: none;
  `
  ghost.innerHTML = `<span>${node.icon}</span><span>${node.label}</span>`
  document.body.appendChild(ghost)
  event.dataTransfer.setDragImage(ghost, 0, 0)
  setTimeout(() => document.body.removeChild(ghost), 0)
}
</script>

<style scoped>
.node-library {
  height: 100%;
  background: #fafbfc;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: width 0.2s ease;
  flex-shrink: 0;
}

.node-library.collapsed {
  align-items: center;
}

.nl-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
  min-height: 44px;
}

.nl-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.nl-toggle-btn {
  padding: 4px;
}

.nl-body {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}

.nl-search {
  padding: 8px 12px;
}

.nl-group {
  border-bottom: 1px solid #ebeef5;
}

.nl-group:last-of-type {
  border-bottom: none;
}

.nl-group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  color: #606266;
  transition: background 0.15s;
}

.nl-group-header:hover {
  background: #f0f2f5;
}

.nl-group-label {
  display: flex;
  align-items: center;
  gap: 4px;
}

.nl-group-arrow {
  font-size: 11px;
  color: #c0c4cc;
}

.nl-items {
  padding: 2px 0;
}

.nl-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px 7px 24px;
  cursor: grab;
  font-size: 13px;
  color: #303133;
  transition: all 0.15s;
}

.nl-item:hover {
  background: #ecf5ff;
  color: #409eff;
}

.nl-item:active {
  cursor: grabbing;
}

.nl-item-icon {
  font-size: 16px;
  flex-shrink: 0;
  width: 22px;
  text-align: center;
}

.nl-item-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nl-footer {
  margin-top: auto;
  padding: 8px 12px;
  border-top: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nl-footer .el-button {
  justify-content: flex-start;
}
</style>