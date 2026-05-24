<template>
  <el-card class="search-result-card" shadow="hover">
    <div class="card-header">
      <div class="title-row">
        <el-tag size="small" :type="getCategoryType(result.category)" effect="plain">
          {{ formatCategory(result.category) }}
        </el-tag>
        <span class="title">{{ result.title }}</span>
      </div>
      <el-tag size="small" type="success" effect="plain">
        匹配度: {{ (result.relevance_score * 100).toFixed(0) }}%
      </el-tag>
    </div>

    <div class="content">
      {{ truncatedContent }}
    </div>

    <div v-if="result.relevance_tags && result.relevance_tags.length" class="tags-row">
      <el-tag
        v-for="tag in result.relevance_tags.slice(0, 5)"
        :key="tag"
        size="small"
        effect="plain"
        class="tag"
      >
        {{ tag }}
      </el-tag>
    </div>

    <div v-if="result.file_references && result.file_references.length" class="files-row">
      <span class="files-label">相关文件:</span>
      <span
        v-for="(file, index) in result.file_references.slice(0, 3)"
        :key="index"
        class="file-name"
      >
        {{ file }}
      </span>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface SearchResult {
  id: string
  title: string
  content: string
  category: string
  relevance_score: number
  file_references: string[]
  relevance_tags: string[]
}

const props = defineProps<{
  result: SearchResult
}>()

const truncatedContent = computed(() => {
  const maxLength = 200
  if (props.result.content.length <= maxLength) {
    return props.result.content
  }
  return props.result.content.substring(0, maxLength) + '...'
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
</script>

<style scoped>
.search-result-card {
  border: 1px solid var(--el-border-color-lighter);
  transition: border-color 0.2s;
}

.search-result-card:hover {
  border-color: var(--el-color-success-light-5);
}

.search-result-card :deep(.el-card__body) {
  padding: 12px 16px;
}

.card-header {
  display: flex;
  align-items: center;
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
</style>
