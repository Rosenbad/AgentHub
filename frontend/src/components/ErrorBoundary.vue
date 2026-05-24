<template>
  <div v-if="error" class="error-boundary">
    <div class="error-boundary-content">
      <el-icon :size="48" color="#f56c6c"><WarningFilled /></el-icon>
      <h3>组件渲染出错</h3>
      <p class="error-message">{{ error.message }}</p>
      <div class="error-actions">
        <el-button type="primary" size="small" @click="handleRetry">
          <el-icon><Refresh /></el-icon> 重试
        </el-button>
        <el-button size="small" @click="handleCopy">
          <el-icon><CopyDocument /></el-icon> 复制错误
        </el-button>
      </div>
      <details v-if="error.stack" class="error-details">
        <summary>错误堆栈</summary>
        <pre>{{ error.stack }}</pre>
      </details>
    </div>
  </div>
  <slot v-else />
</template>

<script setup lang="ts">
import { ref, onErrorCaptured } from 'vue'
import { ElMessage } from 'element-plus'
import { WarningFilled, Refresh, CopyDocument } from '@element-plus/icons-vue'

const error = ref<Error | null>(null)

onErrorCaptured((err) => {
  error.value = err
  return false // 阻止错误向上传播
})

function handleRetry() {
  error.value = null
}

function handleCopy() {
  if (error.value) {
    const text = `${error.value.message}\n${error.value.stack || ''}`
    navigator.clipboard.writeText(text)
    ElMessage.success('错误信息已复制')
  }
}
</script>

<style scoped>
.error-boundary {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  padding: 24px;
}

.error-boundary-content {
  text-align: center;
  max-width: 480px;
}

.error-boundary-content h3 {
  margin: 12px 0 8px;
  color: #303133;
  font-size: 16px;
}

.error-message {
  color: #606266;
  font-size: 13px;
  margin: 0 0 16px;
  word-break: break-all;
}

.error-actions {
  display: flex;
  gap: 8px;
  justify-content: center;
  margin-bottom: 12px;
}

.error-details {
  text-align: left;
  margin-top: 12px;
}

.error-details summary {
  cursor: pointer;
  color: #909399;
  font-size: 12px;
}

.error-details pre {
  margin-top: 8px;
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1.5;
  overflow-x: auto;
  color: #606266;
  max-height: 200px;
}
</style>
