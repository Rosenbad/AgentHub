<template>
  <el-card class="injection-log-card" shadow="hover">
    <div class="card-header">
      <div class="agent-info">
        <el-tag size="small" type="primary" effect="plain">
          {{ log.agent_type }}
        </el-tag>
        <span class="confidence">
          置信度: {{ log.confidence }}%
        </span>
      </div>
      <span class="date">{{ formatDate(log.created_at) }}</span>
    </div>

    <div class="task-description">
      <span class="label">任务描述:</span>
      <span class="content">{{ log.task_description }}</span>
    </div>

    <div v-if="log.injected_knowledge_ids && log.injected_knowledge_ids.length" class="knowledge-ids">
      <span class="label">已注入知识:</span>
      <span class="count">{{ log.injected_knowledge_ids.length }} 条</span>
    </div>
  </el-card>
</template>

<script setup lang="ts">
interface InjectionLog {
  id: string
  agent_type: string
  task_description: string
  injected_knowledge_ids: string[]
  confidence: number
  created_at: string | null
}

defineProps<{
  log: InjectionLog
}>()

function formatDate(dateStr: string | null): string {
  if (!dateStr) return ''
  try {
    const date = new Date(dateStr)
    return date.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch {
    return ''
  }
}
</script>

<style scoped>
.injection-log-card {
  border: 1px solid var(--el-border-color-lighter);
  transition: border-color 0.2s;
}

.injection-log-card:hover {
  border-color: var(--el-color-primary-light-5);
}

.injection-log-card :deep(.el-card__body) {
  padding: 12px 16px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.agent-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.confidence {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.date {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.task-description {
  font-size: 13px;
  color: var(--el-text-color-regular);
  margin-bottom: 6px;
}

.task-description .label {
  color: var(--el-text-color-secondary);
  margin-right: 4px;
}

.knowledge-ids {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.knowledge-ids .label {
  color: var(--el-text-color-secondary);
}

.knowledge-ids .count {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  padding: 2px 8px;
  border-radius: 4px;
}
</style>
