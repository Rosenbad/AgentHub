<template>
  <div class="runs-page">
    <div class="page-header">
      <el-button @click="$router.back()">← 返回</el-button>
      <h3>执行记录 — {{ store.currentWorkflow?.name || `#${workflowId}` }}</h3>
      <el-button type="primary" @click="handleRun" :loading="store.running">
        执行
      </el-button>
    </div>

    <el-table :data="store.runs" stripe style="width: 100%" v-loading="store.loading">
      <el-table-column prop="id" label="Run ID" width="80" />
      <el-table-column label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">
            {{ statusText(row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="current_node" label="当前节点" width="150" />
      <el-table-column prop="started_at" label="开始时间" width="180" />
      <el-table-column prop="finished_at" label="结束时间" width="180" />
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/runs/${row.id}`)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!store.loading && !store.runs.length" description="暂无执行记录" />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useWorkflowStore } from '@/stores/workflow'
import type { RunStatus } from '@/types'

const route = useRoute()
const store = useWorkflowStore()
const workflowId = route.params.id as string

onMounted(async () => {
  await store.loadWorkflow(workflowId)
  await store.loadRuns(workflowId)
})

async function handleRun() {
  try {
    await store.executeWorkflow(workflowId)
    ElMessage.success('执行完成')
  } catch (e: any) {
    ElMessage.error('执行失败: ' + (e?.response?.data?.detail ?? e.message))
  }
}

function statusType(s: RunStatus) {
  const map: Record<RunStatus, string> = { pending: 'info', running: 'warning', completed: 'success', failed: 'danger' }
  return map[s] || 'info'
}

function statusText(s: RunStatus) {
  const map: Record<RunStatus, string> = { pending: '等待中', running: '执行中', completed: '已完成', failed: '失败' }
  return map[s] || s
}
</script>

<style scoped>
.runs-page {
  max-width: 1200px;
  margin: 0 auto;
}
.page-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.page-header h3 {
  margin: 0;
  flex: 1;
}

/* 深色模式 */
.app-dark .runs-page {
  background: var(--cn-paper);
  color: var(--cn-ink);
}

.app-dark .page-header h3 {
  color: var(--cn-ink);
}
</style>
