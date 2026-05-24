<template>
  <div class="search-bar-container">
    <el-input
      :model-value="modelValue"
      placeholder="搜索 Agent 名称、描述、标签..."
      :prefix-icon="Search"
      clearable
      class="search-input"
      @update:model-value="$emit('update:modelValue', $event)"
    />
    <div class="filter-group">
      <el-select
        :model-value="category"
        placeholder="分类"
        clearable
        size="default"
        style="width: 160px"
        @update:model-value="$emit('update:category', $event)"
      >
        <el-option
          v-for="opt in categoryOptions"
          :key="opt.value"
          :label="opt.label"
          :value="opt.value"
        />
      </el-select>

      <el-radio-group
        :model-value="type"
        size="default"
        @update:model-value="$emit('update:type', $event)"
      >
        <el-radio-button value="all">全部</el-radio-button>
        <el-radio-button value="internal">内部</el-radio-button>
        <el-radio-button value="external">外部</el-radio-button>
      </el-radio-group>

      <el-select
        :model-value="sort"
        placeholder="排序"
        size="default"
        style="width: 130px"
        @update:model-value="$emit('update:sort', $event)"
      >
        <el-option label="按名称" value="name" />
        <el-option label="按调用次数" value="calls" />
        <el-option label="按创建时间" value="created" />
      </el-select>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'

defineProps<{
  modelValue: string
  category: string
  type: 'all' | 'internal' | 'external'
  sort: 'name' | 'calls' | 'created'
  categoryOptions: Array<{ label: string; value: string }>
}>()

defineEmits<{
  'update:modelValue': [value: string]
  'update:category': [value: string]
  'update:type': [value: string]
  'update:sort': [value: string]
}>()
</script>

<style scoped>
.search-bar-container {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 20px;
}

.search-input {
  flex: 1;
  min-width: 240px;
  max-width: 400px;
}

.filter-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
</style>
