<template>
  <el-dialog
    v-model="visible"
    title="人工介入确认"
    width="600px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <div class="review-content">
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        class="review-alert"
      >
        <template #title>
          <span>子任务执行结果需要人工确认</span>
        </template>
        <template #default>
          <span>质量评分低于阈值，请检查执行结果并决定是否通过或需要修改。</span>
        </template>
      </el-alert>

      <div class="review-section">
        <div class="section-label">任务描述</div>
        <div class="task-description">{{ subtask.description }}</div>
      </div>

      <div class="review-section">
        <div class="section-label">执行评分</div>
        <div class="score-display">
          <el-progress
            type="circle"
            :percentage="scorePercentage"
            :stroke-width="10"
            :color="scoreColor"
            :width="80"
          >
            <template #default>
              <span class="score-value">{{ subtask.score?.toFixed(1) || 'N/A' }}</span>
              <span class="score-label">分</span>
            </template>
          </el-progress>
          <div class="score-details">
            <div class="score-item">
              <span class="score-key">完整性</span>
              <span class="score-val">-</span>
            </div>
            <div class="score-item">
              <span class="score-key">错误率</span>
              <span class="score-val">-</span>
            </div>
            <div class="score-item">
              <span class="score-key">Token 效率</span>
              <span class="score-val">-</span>
            </div>
          </div>
        </div>
      </div>

      <div class="review-section" v-if="subtask.artifacts.length > 0">
        <div class="section-label">执行产物</div>
        <div class="artifacts-list">
          <div
            v-for="(artifact, index) in subtask.artifacts"
            :key="index"
            class="artifact-item"
          >
            <el-tag size="small" type="info">{{ artifact.type }}</el-tag>
            <span class="artifact-filename" v-if="artifact.filename">{{ artifact.filename }}</span>
            <span class="artifact-summary">{{ artifact.summary }}</span>
          </div>
        </div>
      </div>

      <div class="review-section">
        <div class="section-label">指派 Agent</div>
        <div class="assigned-agents">
          <el-tag
            v-for="agent in subtask.assignedAgents"
            :key="agent"
            size="small"
          >
            {{ agent }}
          </el-tag>
        </div>
      </div>

      <div class="review-section">
        <div class="section-label">重试次数</div>
        <div class="retry-info">
          <span>已重试 {{ subtask.retryCount }} 次</span>
        </div>
      </div>

      <div class="review-section">
        <div class="section-label">反馈意见</div>
        <el-input
          v-model="feedback"
          type="textarea"
          :rows="3"
          placeholder="请输入您的反馈意见（可选）..."
        />
      </div>

      <div class="review-section" v-if="showModifiedContent">
        <div class="section-label">修改后的内容</div>
        <el-input
          v-model="modifiedContent"
          type="textarea"
          :rows="6"
          placeholder="请输入修改后的内容（如果需要）..."
        />
      </div>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleReject">拒绝 / 需要修改</el-button>
        <el-button type="primary" @click="handleApprove">
          <el-icon v-if="!showModifiedContent"><Check /></el-icon>
          <span v-if="!showModifiedContent">确认通过</span>
          <span v-else>提交修改</span>
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { Check } from '@element-plus/icons-vue'
import type { SubTask } from '@/types'

const props = defineProps<{
  subtask: SubTask
}>()

const emit = defineEmits<{
  approve: [subtaskId: string, feedback?: string, modifiedContent?: string]
  reject: [subtaskId: string, feedback: string]
}>()

const visible = ref(true)
const feedback = ref('')
const modifiedContent = ref('')
const showModifiedContent = ref(false)

const scorePercentage = computed(() => {
  if (!props.subtask.score) return 0
  return Math.round(props.subtask.score * 10)
})

const scoreColor = computed(() => {
  const score = props.subtask.score || 0
  if (score >= 8) return '#67c23a'
  if (score >= 6) return '#e6a23c'
  return '#f56c6c'
})

watch(
  () => props.subtask,
  (newVal) => {
    if (newVal.status === 'escalated') {
      visible.value = true
    }
  },
  { immediate: true },
)

function handleClose() {
  visible.value = false
}

function handleApprove() {
  if (modifiedContent.value.trim()) {
    showModifiedContent.value = true
    return
  }
  emit('approve', props.subtask.id, feedback.value || undefined, modifiedContent.value || undefined)
}

function handleReject() {
  if (!feedback.value.trim()) {
    ElMessage.warning('请输入拒绝理由')
    return
  }
  emit('reject', props.subtask.id, feedback.value)
}

import { ElMessage } from 'element-plus'
</script>

<style scoped>
.review-content {
  padding: 8px 0;
}

.review-alert {
  margin-bottom: 16px;
}

.review-section {
  margin-bottom: 16px;
}

.section-label {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 8px;
}

.task-description {
  padding: 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 14px;
  color: #303133;
  line-height: 1.6;
}

.score-display {
  display: flex;
  align-items: center;
  gap: 24px;
}

.score-value {
  font-size: 20px;
  font-weight: 700;
  color: #303133;
}

.score-label {
  font-size: 12px;
  color: #909399;
}

.score-details {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.score-item {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  font-size: 12px;
}

.score-key {
  color: #909399;
}

.score-val {
  color: #606266;
}

.artifacts-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.artifact-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 6px;
}

.artifact-filename {
  font-size: 13px;
  color: #409eff;
}

.artifact-summary {
  font-size: 12px;
  color: #909399;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.assigned-agents {
  display: flex;
  gap: 8px;
}

.retry-info {
  font-size: 13px;
  color: #606266;
  padding: 8px 12px;
  background: #fdf6ec;
  border-radius: 6px;
  color: #e6a23c;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
