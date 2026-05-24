<template>
  <div class="workflow-list-page">
    <div class="page-header">
      <h3>工作流列表</h3>
      <el-button type="primary" @click="$router.push('/workflows/new')">
        <el-icon><Plus /></el-icon> 新建工作流
      </el-button>
    </div>

    <!-- 加载中 -->
    <div v-if="store.loading" class="loading-center">
      <el-skeleton :rows="3" animated />
    </div>

    <!-- 空状态 -->
    <el-empty v-else-if="store.workflows.length === 0" description="暂无工作流，点击上方按钮创建" />

    <!-- 列表 -->
    <el-table v-else :data="store.workflows" stripe style="width: 100%">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column label="节点数" width="100">
        <template #default="{ row }">
          <el-tag size="small">{{ row.dag?.nodes?.length ?? 0 }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="360" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/workflows/${row.id}/edit`)">编辑</el-button>
          <el-button size="small" type="primary" @click="handleRun(row)">执行</el-button>
          <el-button size="small" type="success" @click="handleRunStream(row)">⚡ 实时执行</el-button>
          <el-button size="small" @click="$router.push(`/workflows/${row.id}/runs`)">记录</el-button>
          <el-popconfirm title="确认删除此工作流？" @confirm="handleDelete(row.id)">
            <template #reference>
              <el-button size="small" type="danger">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <!-- 执行结果弹窗（同步） -->
    <el-dialog v-model="resultVisible" title="执行结果" width="600px">
      <pre class="result-pre">{{ JSON.stringify(runResult, null, 2) }}</pre>
      <template #footer>
        <el-button @click="resultVisible = false">关闭</el-button>
        <el-button type="primary" @click="$router.push(`/runs/${runResult?.run_id}`)">查看详情</el-button>
      </template>
    </el-dialog>

    <!-- 实时执行进度弹窗 -->
    <el-dialog v-model="streamVisible" title="实时执行" width="520px" :close-on-click-modal="false" @close="cancelStream">
      <div class="stream-header">
        <el-tag v-if="streamStatus === 'running'" type="warning">执行中...</el-tag>
        <el-tag v-else-if="streamStatus === 'completed'" type="success">已完成 ✅</el-tag>
        <el-tag v-else-if="streamStatus === 'failed'" type="danger">失败 ❌</el-tag>
        <span class="stream-run-id">Run: {{ currentRunId }}</span>
      </div>
      <div class="node-timeline">
        <div
          v-for="node in streamNodes"
          :key="node.id"
          class="node-item"
          :class="`node-${node.state}`"
        >
          <div class="node-icon">
            <el-icon v-if="node.state === 'waiting'" size="16"><Clock /></el-icon>
            <el-icon v-else-if="node.state === 'running'" size="16" class="spin-icon"><Loading /></el-icon>
            <el-icon v-else-if="node.state === 'done'" size="16" color="#67c23a"><CircleCheck /></el-icon>
            <el-icon v-else-if="node.state === 'error'" size="16" color="#f56c6c"><CircleClose /></el-icon>
          </div>
          <div class="node-info">
            <div class="node-label">
              <el-tag size="small" :type="nodeTypeTag(node.type)" class="node-type-tag">{{ node.type }}</el-tag>
              <strong>{{ node.id }}</strong>
            </div>
            <div class="node-detail" v-if="node.summary">{{ node.summary }}</div>
            <div class="node-detail error-text" v-if="node.error">{{ node.error }}</div>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button v-if="streamStatus === 'running'" type="danger" @click="cancelStream">取消</el-button>
        <el-button v-else @click="streamVisible = false">关闭</el-button>
        <el-button v-if="streamStatus !== 'running'" type="primary" @click="$router.push(`/runs/${currentRunId}`)">查看详情</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { Plus, Clock, Loading, CircleCheck, CircleClose } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useWorkflowStore } from '@/stores/workflow'
import { subscribeRunStream, runWorkflowAsync } from '@/api'
import type { RunResult } from '@/types'

const store = useWorkflowStore()
const resultVisible = ref(false)
const runResult = ref<RunResult | null>(null)

// SSE 实时执行相关
const streamVisible = ref(false)
const currentRunId = ref('')
const streamStatus = ref<'running' | 'completed' | 'failed' | ''>('')
const streamNodes = ref<Array<{
  id: string
  type: string
  state: 'waiting' | 'running' | 'done' | 'error'
  summary?: string
  error?: string
}>>([])
let streamController: AbortController | null = null

onMounted(async () => {
  try {
    await store.loadWorkflows()
  } catch {
    console.warn('Failed to load workflows, backend may be unavailable')
    store.loading = false
  }
})

onUnmounted(() => {
  cancelStream()
})

async function handleRun(row: any) {
  try {
    runResult.value = await store.executeWorkflow(row.id)
    resultVisible.value = true
    ElMessage.success('执行完成')
  } catch (e: any) {
    ElMessage.error('执行失败: ' + (e?.response?.data?.detail ?? e.message))
  }
}

async function handleDelete(id: string) {
  try {
    await store.deleteWorkflow(id)
    ElMessage.success('已删除')
  } catch (e: any) {
    ElMessage.error('删除失败: ' + (e?.response?.data?.detail ?? e.message))
  }
}

// ========== SSE 实时执行 ==========

function nodeTypeTag(type: string): string {
  const map: Record<string, string> = {
    ask_llm: 'primary',
    data_filter: 'success',
    code_exec: 'warning',
    http_request: 'info',
    decision: 'danger',
    message: 'default',
  }
  return map[type] || 'info'
}

async function handleRunStream(row: any) {
  // 重置状态
  currentRunId.value = ''
  streamStatus.value = 'running'
  streamNodes.value = []
  streamVisible.value = true

  // 根据 DAG 节点预填充 waiting 状态
  if (row.dag?.nodes) {
    streamNodes.value = row.dag.nodes.map((n: any) => ({
      id: n.id,
      type: n.type || 'unknown',
      state: 'waiting' as const,
      summary: undefined,
      error: undefined,
    }))
  }

  try {
    // 异步启动工作流（返回 run_id）
    const result = await runWorkflowAsync(row.id)
    currentRunId.value = result.run_id

    // 订阅 SSE 事件
    streamController = subscribeRunStream(currentRunId.value, {
      onNodeStart(data) {
        const node = streamNodes.value.find(n => n.id === data.node_id)
        if (node) node.state = 'running'
      },
      onNodeDone(data) {
        const node = streamNodes.value.find(n => n.id === data.node_id)
        if (node) {
          node.state = 'done'
          node.summary = data.summary
        }
      },
      onNodeError(data) {
        const node = streamNodes.value.find(n => n.id === data.node_id)
        if (node) {
          node.state = 'error'
          node.error = data.error
        }
      },
      onRunDone(data) {
        streamStatus.value = data.status === 'completed' ? 'completed' : 'failed'
        ElMessage.closeAll()
        if (data.status === 'completed') {
          ElMessage.success('执行完成 ✅')
        } else {
          ElMessage.error(`执行失败: ${data.status}`)
        }
      },
      onError(detail) {
        streamStatus.value = 'failed'
        ElMessage.error('SSE 连接错误: ' + detail)
      },
      onDone() {
        // 流自然结束但不一定是 done（可能意外断开）
        if (streamStatus.value === 'running') {
          streamStatus.value = 'completed'
          ElMessage.success('执行完成 ✅')
        }
      },
    })
  } catch (e: any) {
    streamStatus.value = 'failed'
    ElMessage.error('异步执行失败: ' + (e?.response?.data?.detail ?? e.message))
  }
}

function cancelStream() {
  if (streamController) {
    streamController.abort()
    streamController = null
  }
}
</script>

<style scoped>
.workflow-list-page {
  max-width: 1200px;
  margin: 0 auto;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-header h3 {
  margin: 0;
  font-size: 18px;
}
.loading-center {
  padding: 40px;
}
.result-pre {
  background: #1e1e2d;
  color: #a6e22e;
  padding: 16px;
  border-radius: 6px;
  overflow-x: auto;
  font-size: 13px;
  max-height: 400px;
}
/* 实时执行弹窗 */
.stream-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.stream-run-id {
  font-size: 12px;
  color: #999;
}
.node-timeline {
  max-height: 360px;
  overflow-y: auto;
}
.node-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 4px;
  border-bottom: 1px solid #f0f0f0;
  transition: background 0.2s;
}
.node-item.node-running {
  background: #fff7e6;
}
.node-item.node-error {
  background: #fff1f0;
}
.node-item.node-done {
  background: #f6ffed;
}
.node-icon {
  flex: 0 0 auto;
  margin-top: 2px;
}
.node-info {
  flex: 1;
  min-width: 0;
}
.node-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
}
.node-type-tag {
  flex: 0 0 auto;
}
.node-detail {
  font-size: 12px;
  color: #666;
  margin-top: 2px;
  white-space: pre-wrap;
  word-break: break-all;
}
.node-detail.error-text {
  color: #f56c6c;
}
.spin-icon {
  animation: spin 1s linear infinite;
}
@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 深色模式 */
.app-dark .workflow-list-page {
  background: var(--cn-paper);
  color: var(--cn-ink);
}

.app-dark .page-header h3 {
  color: var(--cn-ink);
}

.app-dark .node-detail {
  color: var(--cn-ink-light);
}
</style>
