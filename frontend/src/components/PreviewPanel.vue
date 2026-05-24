<template>
  <div class="preview-panel">
    <template v-if="previewReady">
      <!-- 顶部地址栏 -->
      <div class="preview-toolbar">
        <div class="preview-address">
          <el-icon :size="14"><Link /></el-icon>
          <span class="preview-url">{{ previewLabel }}</span>
        </div>
        <div class="preview-toolbar-actions">
          <el-button-group class="preview-size-group">
            <el-button
              size="small"
              :type="previewSize === 'mobile' ? 'primary' : 'default'"
              @click="previewSize = 'mobile'"
            >
              <el-icon><Iphone /></el-icon>
            </el-button>
            <el-button
              size="small"
              :type="previewSize === 'tablet' ? 'primary' : 'default'"
              @click="previewSize = 'tablet'"
            >
              <el-icon><Platform /></el-icon>
            </el-button>
            <el-button
              size="small"
              :type="previewSize === 'desktop' ? 'primary' : 'default'"
              @click="previewSize = 'desktop'"
            >
              <el-icon><Monitor /></el-icon>
            </el-button>
          </el-button-group>
          <el-button size="small" text @click="copyLink" title="复制链接">
            <el-icon><CopyDocument /></el-icon>
          </el-button>
          <el-button size="small" text @click="refreshPreview" title="刷新">
            <el-icon><Refresh /></el-icon>
          </el-button>
          <el-button size="small" text @click="openInNewWindow" title="新窗口打开">
            <el-icon><TopRight /></el-icon>
          </el-button>
        </div>
      </div>

      <!-- 预览区 -->
      <div class="preview-stage" :class="'preview-stage--' + previewSize">
        <div class="preview-frame-wrapper">
          <iframe
            ref="iframeRef"
            :key="iframeKey"
            :srcdoc="iframeContent"
            class="preview-iframe"
            sandbox="allow-scripts allow-same-origin allow-forms"
            @load="onIframeLoad"
          />
        </div>
      </div>
    </template>

    <!-- 启动中 -->
    <template v-else-if="isStarting">
      <div class="preview-loading">
        <el-icon class="preview-loading-icon is-loading" :size="48"><Loading /></el-icon>
        <h3 class="preview-loading-title">正在启动开发服务器...</h3>
        <p class="preview-loading-desc">请稍候，预览服务正在准备中</p>
        <el-progress :percentage="startProgress" :stroke-width="6" style="width: 260px" />
      </div>
    </template>

    <!-- 空状态 -->
    <template v-else>
      <div class="preview-empty">
        <el-empty description="暂无预览内容" :image-size="80">
          <template #description>
            <p style="color: #909399; font-size: 13px; margin: 0;">当前没有可预览的网页内容</p>
            <p style="color: #c0c4cc; font-size: 12px; margin: 4px 0 0;">请先生成 HTML 页面或等待部署完成后查看</p>
          </template>
        </el-empty>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Link, Iphone, Platform, Monitor, CopyDocument, Refresh, TopRight, Loading } from '@element-plus/icons-vue'
import { useWorkPanelStore } from '@/stores/workPanel'

const store = useWorkPanelStore()

const previewSize = ref<'mobile' | 'tablet' | 'desktop'>('desktop')
const iframeRef = ref<HTMLIFrameElement | null>(null)
const iframeKey = ref(0)
const startProgress = ref(0)
let progressTimer: ReturnType<typeof setInterval> | null = null

const previewReady = computed(() => {
  const data = store.previewData
  return !!(data?.htmlContent || data?.previewUrl)
})

const isStarting = computed(() => {
  return !previewReady.value && store.visible
})

const previewLabel = computed(() => {
  const data = store.previewData
  if (data?.previewUrl) return data.previewUrl
  if (data?.filename) return data.filename
  return 'index.html'
})

const iframeContent = computed(() => {
  const data = store.previewData
  if (data?.previewUrl) {
    return ''
  }
  return data?.htmlContent || ''
})

const iframeSrc = computed(() => {
  const data = store.previewData
  return data?.previewUrl || null
})

watch(isStarting, (val) => {
  if (val) {
    startProgress.value = 0
    progressTimer = setInterval(() => {
      if (startProgress.value < 90) {
        startProgress.value += Math.random() * 8 + 2
        if (startProgress.value > 90) startProgress.value = 90
      }
    }, 600)
  } else {
    if (progressTimer) {
      clearInterval(progressTimer)
      progressTimer = null
    }
    if (previewReady.value) {
      startProgress.value = 100
    }
  }
}, { immediate: true })

onUnmounted(() => {
  if (progressTimer) {
    clearInterval(progressTimer)
  }
})

function onIframeLoad() {
  // iframe loaded
}

function refreshPreview() {
  iframeKey.value++
  ElMessage.success('预览已刷新')
}

function copyLink() {
  const text = previewLabel.value
  navigator.clipboard.writeText(text).then(() => {
    ElMessage.success('链接已复制')
  }).catch(() => {
    ElMessage.warning('复制失败')
  })
}

function openInNewWindow() {
  const data = store.previewData
  if (data?.previewUrl) {
    window.open(data.previewUrl, '_blank')
    return
  }
  if (data?.htmlContent) {
    const blob = new Blob([data.htmlContent], { type: 'text/html' })
    const url = URL.createObjectURL(blob)
    window.open(url, '_blank')
  }
}
</script>

<style scoped>
.preview-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

/* ===== 工具栏 ===== */
.preview-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  border-bottom: 1px solid #e4e7ed;
  background: #fafafa;
  flex-shrink: 0;
}

.preview-address {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  background: #fff;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  padding: 5px 10px;
  font-size: 12px;
  color: #606266;
}

.preview-url {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #409eff;
  cursor: default;
}

.preview-toolbar-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.preview-size-group {
  margin-right: 8px;
}

/* ===== 预览舞台 ===== */
.preview-stage {
  flex: 1;
  display: flex;
  justify-content: center;
  overflow: auto;
  background: #f0f2f5;
  padding: 16px;
}

.preview-stage--mobile .preview-frame-wrapper {
  width: 375px;
}

.preview-stage--tablet .preview-frame-wrapper {
  width: 768px;
}

.preview-stage--desktop .preview-frame-wrapper {
  width: 100%;
}

.preview-frame-wrapper {
  height: 100%;
  min-height: 400px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  transition: width 0.3s ease;
}

.preview-iframe {
  width: 100%;
  height: 100%;
  border: none;
}

/* ===== 加载中 ===== */
.preview-loading {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
}

.preview-loading-icon {
  color: #409eff;
}

.preview-loading-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.preview-loading-desc {
  margin: 0;
  font-size: 13px;
  color: #909399;
}

/* ===== 空状态 ===== */
.preview-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>