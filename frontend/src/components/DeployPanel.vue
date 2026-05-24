<template>
  <div class="deploy-panel">
    <template v-if="deployTasks.length > 0">
      <!-- 任务列表 -->
      <div class="deploy-task-list">
        <div
          v-for="task in deployTasks"
          :key="task.id"
          class="deploy-task-card"
          :class="'deploy-task--' + task.status"
        >
          <!-- 任务头部 -->
          <div class="deploy-task-header">
            <div class="deploy-task-title">
              <el-tag
                :type="envTagType(task.environment)"
                size="small"
                effect="dark"
              >
                {{ task.environment }}
              </el-tag>
              <span class="deploy-task-id">{{ task.id }}</span>
            </div>
            <div class="deploy-task-status">
              <el-icon v-if="task.status === 'success'" class="status-icon status-success"><CircleCheck /></el-icon>
              <el-icon v-else-if="task.status === 'failed'" class="status-icon status-failed"><CircleClose /></el-icon>
              <el-icon v-else-if="task.status === 'building'" class="status-icon status-building is-loading"><Loading /></el-icon>
              <el-icon v-else-if="task.status === 'deploying'" class="status-icon status-deploying is-loading"><Loading /></el-icon>
              <el-icon v-else class="status-icon status-queued"><Clock /></el-icon>
              <span class="status-label">{{ statusLabel(task.status) }}</span>
            </div>
          </div>

          <!-- 时长 + 时间 -->
          <div class="deploy-task-meta" v-if="task.startedAt || task.finishedAt">
            <span v-if="task.startedAt" class="deploy-task-time">
              开始: {{ formatTime(task.startedAt) }}
            </span>
            <span v-if="task.finishedAt" class="deploy-task-time">
              结束: {{ formatTime(task.finishedAt) }}
            </span>
            <span v-if="task.startedAt && task.finishedAt" class="deploy-task-duration">
              耗时: {{ calcDuration(task.startedAt, task.finishedAt) }}
            </span>
          </div>

          <!-- 实时日志流 -->
          <div class="deploy-task-logs" ref="logContainers">
            <div
              v-for="(line, i) in task.logs"
              :key="i"
              class="deploy-log-line"
              :class="{ 'log-error': line.toLowerCase().includes('error'), 'log-success': line.toLowerCase().includes('success') || line.toLowerCase().includes('done') }"
            >
              <span class="log-index">{{ i + 1 }}</span>
              <span class="log-text">{{ line }}</span>
            </div>
            <div v-if="task.logs.length === 0" class="deploy-log-empty">
              暂无日志输出...
            </div>
          </div>

          <!-- 部署成功：访问链接 -->
          <div v-if="task.status === 'success' && task.accessUrl" class="deploy-task-access">
            <div class="access-url-box">
              <el-icon :size="14"><Link /></el-icon>
              <a :href="task.accessUrl" target="_blank" class="access-url">{{ task.accessUrl }}</a>
              <el-button size="small" text @click="copyAccessUrl(task.accessUrl)" title="复制">
                <el-icon><CopyDocument /></el-icon>
              </el-button>
            </div>
          </div>

          <!-- 一键重新部署 -->
          <div class="deploy-task-actions">
            <el-button
              size="small"
              type="primary"
              plain
              @click="redeploy(task)"
              :disabled="task.status === 'building' || task.status === 'deploying' || task.status === 'queued'"
            >
              <el-icon><Refresh /></el-icon> 重新部署
            </el-button>
          </div>
        </div>
      </div>
    </template>

    <!-- 空状态 -->
    <div v-else class="deploy-empty">
      <el-empty description="暂无部署任务" :image-size="80">
        <template #description>
          <p style="color: #909399; font-size: 13px; margin: 0;">暂无部署任务记录</p>
          <p style="color: #c0c4cc; font-size: 12px; margin: 4px 0 0;">完成代码变更后可触发自动部署</p>
        </template>
      </el-empty>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheck, CircleClose, Loading, Clock, Link, CopyDocument, Refresh } from '@element-plus/icons-vue'
import { useWorkPanelStore } from '@/stores/workPanel'
import type { DeployTask } from '@/types'

const store = useWorkPanelStore()

const deployTasks = computed(() => store.deployTasks || [])

const logContainers = ref<HTMLElement[]>([])

watch(deployTasks, () => {
  nextTick(() => {
    const containers = document.querySelectorAll('.deploy-task-logs')
    containers.forEach(el => {
      el.scrollTop = el.scrollHeight
    })
  })
}, { deep: true })

function envTagType(env: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' {
  const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    production: 'danger',
    staging: 'warning',
    development: 'info',
    preview: 'primary',
  }
  return map[env] || 'info'
}

function statusLabel(status: DeployTask['status']): string {
  const map: Record<string, string> = {
    queued: '排队中',
    building: '构建中',
    deploying: '部署中',
    success: '部署成功',
    failed: '部署失败',
  }
  return map[status] || status
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso)
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return iso
  }
}

function calcDuration(startedAt: string, finishedAt: string): string {
  try {
    const diff = new Date(finishedAt).getTime() - new Date(startedAt).getTime()
    const secs = Math.floor(diff / 1000)
    if (secs < 60) return `${secs}s`
    const mins = Math.floor(secs / 60)
    const remainSecs = secs % 60
    return `${mins}m ${remainSecs}s`
  } catch {
    return '-'
  }
}

function copyAccessUrl(url: string) {
  navigator.clipboard.writeText(url).then(() => {
    ElMessage.success('访问链接已复制到剪贴板')
  }).catch(() => {
    ElMessage.warning('复制失败')
  })
}

function redeploy(task: DeployTask) {
  ElMessage.success(`正在重新部署 ${task.environment} 环境...`)
}
</script>

<style scoped>
.deploy-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

/* ===== 任务列表 ===== */
.deploy-task-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ===== 任务卡片 ===== */
.deploy-task-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background: #fff;
  overflow: hidden;
  transition: box-shadow 0.2s;
}

.deploy-task-card:hover {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.deploy-task--success {
  border-left: 3px solid #67c23a;
}

.deploy-task--failed {
  border-left: 3px solid #f56c6c;
}

.deploy-task--building,
.deploy-task--deploying {
  border-left: 3px solid #409eff;
}

.deploy-task--queued {
  border-left: 3px solid #e6a23c;
}

/* ===== 任务头部 ===== */
.deploy-task-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: #fafafa;
  border-bottom: 1px solid #ebeef5;
}

.deploy-task-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.deploy-task-id {
  font-size: 12px;
  color: #909399;
  font-family: 'Consolas', 'Monaco', monospace;
}

.deploy-task-status {
  display: flex;
  align-items: center;
  gap: 4px;
}

.status-icon {
  font-size: 16px;
}

.status-success {
  color: #67c23a;
}

.status-failed {
  color: #f56c6c;
}

.status-building {
  color: #409eff;
}

.status-deploying {
  color: #409eff;
}

.status-queued {
  color: #e6a23c;
}

.status-label {
  font-size: 12px;
  font-weight: 500;
  color: #606266;
}

/* ===== 任务元信息 ===== */
.deploy-task-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 6px 14px;
  font-size: 11px;
  color: #909399;
  border-bottom: 1px solid #f5f5f5;
}

.deploy-task-duration {
  color: #606266;
  font-weight: 500;
}

/* ===== 日志区域 ===== */
.deploy-task-logs {
  max-height: 200px;
  overflow-y: auto;
  background: #1e1e1e;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 11px;
  line-height: 1.6;
  padding: 8px 0;
}

.deploy-log-line {
  display: flex;
  padding: 0 12px;
}

.deploy-log-line:hover {
  background: rgba(255, 255, 255, 0.04);
}

.log-index {
  width: 36px;
  min-width: 36px;
  color: #6e7681;
  text-align: right;
  padding-right: 10px;
  user-select: none;
}

.log-text {
  color: #c9d1d9;
  white-space: pre-wrap;
  word-break: break-all;
}

.log-error {
  background: rgba(248, 81, 73, 0.12);
}

.log-error .log-text {
  color: #f85149;
}

.log-success .log-text {
  color: #7ee787;
}

.deploy-log-empty {
  padding: 8px 12px;
  color: #6e7681;
  font-style: italic;
}

/* ===== 访问链接 ===== */
.deploy-task-access {
  padding: 8px 14px;
  border-top: 1px solid #ebeef5;
  background: #f0f9eb;
}

.access-url-box {
  display: flex;
  align-items: center;
  gap: 6px;
}

.access-url {
  flex: 1;
  font-size: 12px;
  color: #409eff;
  text-decoration: none;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.access-url:hover {
  text-decoration: underline;
}

/* ===== 操作按钮 ===== */
.deploy-task-actions {
  padding: 8px 14px;
  border-top: 1px solid #ebeef5;
  background: #fafafa;
}

/* ===== 空状态 ===== */
.deploy-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>