<template>
  <div class="run-detail-page">
    <div class="page-header">
      <el-button @click="$router.back()">← 返回</el-button>
      <h3>执行详情 — Run #{{ runId }}</h3>
    </div>

    <div v-if="!store.currentRun" v-loading="store.loading" style="padding: 40px">
      <el-skeleton :rows="4" animated />
    </div>

    <template v-else>
      <!-- 基本信息 -->
      <el-card class="info-card">
        <template #header>基本信息</template>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="Run ID">{{ store.currentRun.id }}</el-descriptions-item>
          <el-descriptions-item label="工作流 ID">{{ store.currentRun.workflow_id }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="statusType(store.currentRun.status)" size="small">
              {{ statusText(store.currentRun.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="当前节点">{{ store.currentRun.current_node || '-' }}</el-descriptions-item>
          <el-descriptions-item label="开始时间">{{ store.currentRun.started_at || '-' }}</el-descriptions-item>
          <el-descriptions-item label="结束时间">{{ store.currentRun.finished_at || '-' }}</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 节点执行结果 -->
      <el-card class="result-card" v-if="store.currentRun.result">
        <template #header>节点执行结果</template>
        <div class="node-result-list">
          <div
            v-for="(output, nodeId) in store.currentRun.result"
            :key="nodeId"
            class="node-result-item"
          >
            <div class="node-result-header">
              <strong>{{ nodeId }}</strong>
              <el-tag size="small" type="success">completed</el-tag>
            </div>
            <pre class="node-result-body">{{ JSON.stringify(output, null, 2) }}</pre>
          </div>
        </div>
      </el-card>

      <!-- 错误信息 -->
      <el-alert
        v-if="store.currentRun.status === 'failed'"
        title="执行失败"
        :description="store.currentRun.result?.error || '未知错误'"
        type="error"
        show-icon
        :closable="false"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useWorkflowStore } from '@/stores/workflow'
import type { RunStatus } from '@/types'

const route = useRoute()
const store = useWorkflowStore()
const runId = route.params.runId as string

onMounted(() => {
  store.loadRunDetail(runId)
})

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
.run-detail-page {
  max-width: 1000px;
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
}
.info-card {
  margin-bottom: 16px;
}
.result-card {
  margin-bottom: 16px;
}
.node-result-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.node-result-item {
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}
.node-result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}
.node-result-body {
  margin: 0;
  padding: 12px;
  background: #1e1e2d;
  color: #a6e22e;
  font-size: 13px;
  overflow-x: auto;
  max-height: 200px;
}

/* 深色模式 */
.app-dark .run-detail-page {
  background: var(--cn-paper);
  color: var(--cn-ink);
}

.app-dark .page-header h3 {
  color: var(--cn-ink);
}

.app-dark .node-result-item {
  border-color: var(--cn-border);
}

.app-dark .node-result-header {
  background: var(--cn-paper-dark);
  border-bottom-color: var(--cn-border);
  color: var(--cn-ink);
}
</style>
