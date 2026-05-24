<template>
  <el-card class="knowledge-item-card" shadow="hover">
    <div class="card-header">
      <div class="title-row">
        <el-tag size="small" :type="getCategoryType(item.category)" effect="plain">
          {{ formatCategory(item.category) }}
        </el-tag>
        <span class="title">{{ item.title }}</span>
      </div>
      <el-button
        size="small"
        text
        type="danger"
        @click="$emit('delete', item.id)"
      >
        <el-icon><Delete /></el-icon>
      </el-button>
    </div>

    <div class="content">
      {{ truncatedContent }}
    </div>

    <div v-if="item.relevance_tags && item.relevance_tags.length" class="tags-row">
      <el-tag
        v-for="tag in item.relevance_tags.slice(0, 5)"
        :key="tag"
        size="small"
        effect="plain"
        class="tag"
      >
        {{ tag }}
      </el-tag>
    </div>

    <div v-if="item.file_references && item.file_references.length" class="files-row">
      <span class="files-label">相关文件:</span>
      <span
        v-for="(file, index) in item.file_references.slice(0, 3)"
        :key="index"
        class="file-name"
      >
        {{ file }}
      </span>
      <span v-if="item.file_references.length > 3" class="more-files">
        +{{ item.file_references.length - 3 }}
      </span>
    </div>

    <div class="card-footer">
      <span class="date">{{ formatDate(item.created_at) }}</span>
      <span class="use-count">使用 {{ item.use_count }} 次</span>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Delete } from '@element-plus/icons-vue'

interface KnowledgeItem {
  id: string
  project_path: string
  category: string
  title: string
  content: string
  file_references: string[]
  relevance_tags: string[]
  created_at: string | null
  use_count: number
}

const props = defineProps<{
  item: KnowledgeItem
}>()

defineEmits<{
  delete: [id: string]
}>()

const truncatedContent = computed(() => {
  const maxLength = 200
  if (props.item.content.length <= maxLength) {
    return props.item.content
  }
  return props.item.content.substring(0, maxLength) + '...'
})

function formatCategory(category: string): string {
  const map: Record<string, string> = {
    tech_stack: '技术栈',
    architecture: '架构',
    convention: '编码规范',
    dependency: '依赖',
    ci_cd: 'CI/CD',
    command: '命令'
  }
  return map[category] || category
}

function getCategoryType(category: string): '' | 'success' | 'warning' | 'info' | 'danger' | 'primary' {
  const map: Record<string, string> = {
    tech_stack: 'primary',
    architecture: 'success',
    convention: 'info',
    dependency: 'warning',
    ci_cd: '',
    command: 'danger'
  }
  return (map[category] || 'info') as '' | 'success' | 'warning' | 'info' | 'danger' | 'primary'
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return ''
  try {
    const date = new Date(dateStr)
    return date.toLocaleDateString('zh-CN')
  } catch {
    return ''
  }
}
</script>

<style scoped>
.knowledge-item-card {
  border: 1px solid var(--el-border-color-lighter);
  transition: border-color 0.2s;
}

.knowledge-item-card:hover {
  border-color: var(--el-color-primary-light-5);
}

.knowledge-item-card :deep(.el-card__body) {
  padding: 12px 16px;
}

.card-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 8px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.title {
  font-size: 14px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.content {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  margin-bottom: 8px;
}

.tags-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 8px;
}

.tag {
  cursor: default;
}

.files-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  margin-bottom: 8px;
}

.files-label {
  color: var(--el-text-color-secondary);
}

.file-name {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  padding: 2px 6px;
  border-radius: 3px;
}

.more-files {
  color: var(--el-text-color-placeholder);
}

.card-footer {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}
</style>
