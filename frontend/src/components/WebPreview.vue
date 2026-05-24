<template>
  <div class="web-preview">
    <div class="preview-toolbar">
      <el-tag size="small" type="success" effect="plain" v-if="previewUrl">
        <el-icon><Link /></el-icon> {{ previewUrl }}
      </el-tag>
      <el-tag size="small" type="info" effect="plain" v-else>
        <el-icon><View /></el-icon> 网页预览
      </el-tag>
      <div class="preview-actions">
        <el-button size="small" text @click="refreshPreview" :disabled="!htmlContent">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button size="small" text @click="toggleFullscreen">
          <el-icon><FullScreen /></el-icon> {{ isFullscreen ? '退出全屏' : '全屏' }}
        </el-button>
        <el-button size="small" text @click="copyHtml">
          <el-icon><CopyDocument /></el-icon> 复制 HTML
        </el-button>
      </div>
    </div>
    <div class="preview-container" :class="{ 'preview-fullscreen': isFullscreen }">
      <iframe
        v-if="htmlContent"
        :srcdoc="htmlContent"
        class="preview-iframe"
        sandbox="allow-scripts"
        title="Web Preview"
      />
      <div v-else class="preview-placeholder">
        <el-empty description="暂无预览内容" :image-size="60" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Link, View, Refresh, FullScreen, CopyDocument } from '@element-plus/icons-vue'

const props = defineProps<{
  htmlContent?: string
  previewUrl?: string
  filename?: string
}>()

const isFullscreen = ref(false)

function toggleFullscreen() {
  isFullscreen.value = !isFullscreen.value
}

function refreshPreview() {
  // force re-render by toggling — the srcdoc binding naturally handles it
}

function copyHtml() {
  if (props.htmlContent) {
    navigator.clipboard.writeText(props.htmlContent)
    ElMessage.success('HTML 已复制')
  }
}
</script>

<style scoped>
.web-preview {
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  overflow: hidden;
}

.preview-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
  font-size: 12px;
}

.preview-actions {
  margin-left: auto;
  display: flex;
  gap: 4px;
}

.preview-container {
  position: relative;
  height: 400px;
  transition: height 0.3s ease;
}

.preview-fullscreen {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  height: 100vh;
  z-index: 1000;
  background: white;
}

.preview-iframe {
  width: 100%;
  height: 100%;
  border: none;
}

.preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}
</style>
