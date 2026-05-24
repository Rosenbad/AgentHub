<template>
  <div class="workflow-toolbar">
    <div class="wt-left">
      <div class="wt-name">
        <el-input
          :model-value="workflowName"
          placeholder="未命名工作流"
          size="small"
          class="wt-name-input"
          @update:model-value="$emit('update:workflowName', $event)"
        />
      </div>
      <el-button size="small" @click="$emit('save')" class="wt-save-btn">
        <span class="save-dot" v-if="isDirty"></span>
        保存
      </el-button>
      <el-button size="small" @click="$emit('publish')" :icon="Upload">
        发布
      </el-button>
      <el-button
        size="small"
        type="primary"
        class="wt-ai-btn"
        @click="$emit('aiAssistant')"
      >
        <el-icon><MagicStick /></el-icon>
        AI 助手
      </el-button>
    </div>

    <div class="wt-center">
      <el-button
        v-if="runStatus === 'running'"
        size="small"
        type="warning"
        @click="$emit('pause')"
      >
        <el-icon><VideoPause /></el-icon>
        暂停
      </el-button>
      <el-button
        v-else
        size="small"
        :type="runStatus === 'failed' ? 'danger' : 'success'"
        :loading="runStatus === 'running'"
        @click="$emit('run')"
      >
        <el-icon><VideoPlay /></el-icon>
        {{ runButtonLabel }}
      </el-button>
      <el-tag
        v-if="runStatus !== 'ready'"
        :type="statusTagType"
        size="small"
        class="wt-status-tag"
      >
        {{ statusLabel }}
      </el-tag>
      <el-button
        size="small"
        :type="debugMode ? 'primary' : 'default'"
        :class="{ 'is-debug-active': debugMode }"
        @click="$emit('toggleDebug')"
      >
        <el-icon><Tools /></el-icon>
        Debug
      </el-button>
    </div>

    <div class="wt-right">
      <el-button-group size="small">
        <el-button :disabled="!canUndo" @click="$emit('undo')" title="撤销">
          <el-icon><RefreshLeft /></el-icon>
        </el-button>
        <el-button :disabled="!canRedo" @click="$emit('redo')" title="重做">
          <el-icon><RefreshRight /></el-icon>
        </el-button>
      </el-button-group>

      <el-button size="small" @click="$emit('autoLayout')" title="自动布局">
        <el-icon><Grid /></el-icon>
      </el-button>

      <el-button-group size="small">
        <el-button @click="$emit('zoomIn')" title="放大">
          <el-icon><ZoomIn /></el-icon>
        </el-button>
        <el-button @click="$emit('zoomOut')" title="缩小">
          <el-icon><ZoomOut /></el-icon>
        </el-button>
        <el-button @click="$emit('fitView')" title="适应画布">
          <el-icon><FullScreen /></el-icon>
        </el-button>
      </el-button-group>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import {
  VideoPlay, VideoPause, Upload,
  RefreshLeft, RefreshRight, ZoomIn, ZoomOut,
  FullScreen, Grid, Tools, MagicStick,
} from '@element-plus/icons-vue'

const props = withDefaults(defineProps<{
  workflowName?: string
  runStatus?: string
  debugMode?: boolean
  isDirty?: boolean
  canUndo?: boolean
  canRedo?: boolean
}>(), {
  workflowName: '',
  runStatus: 'ready',
  debugMode: false,
  isDirty: false,
  canUndo: false,
  canRedo: false,
})

defineEmits<{
  save: []
  publish: []
  run: []
  pause: []
  toggleDebug: []
  undo: []
  redo: []
  autoLayout: []
  zoomIn: []
  zoomOut: []
  fitView: []
  aiAssistant: []
  'update:workflowName': [value: string]
}>()

const runButtonLabel = computed(() => {
  const map: Record<string, string> = {
    ready: '运行',
    completed: '重新运行',
    failed: '重新运行',
    paused: '继续运行',
  }
  return map[props.runStatus] || '运行'
})

const statusTagType = computed(() => {
  const map: Record<string, 'success' | 'warning' | 'danger' | 'info' | ''> = {
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    paused: 'info',
  }
  return map[props.runStatus] || ''
})

const statusLabel = computed(() => {
  const map: Record<string, string> = {
    running: '运行中',
    completed: '已完成',
    failed: '执行失败',
    paused: '已暂停',
  }
  return map[props.runStatus] || ''
})
</script>

<style scoped>
.workflow-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  gap: 12px;
  flex-shrink: 0;
  min-height: 44px;
}

.wt-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.wt-name {
  max-width: 200px;
}

.wt-name-input :deep(.el-input__inner) {
  font-weight: 600;
}

.wt-save-btn {
  position: relative;
}

.save-dot {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e6a23c;
}

.wt-center {
  display: flex;
  align-items: center;
  gap: 8px;
}

.wt-status-tag {
  font-size: 11px;
}

.wt-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.is-debug-active {
  background: #ecf5ff;
  color: #409eff;
  border-color: #409eff;
}

.wt-ai-btn {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-color: transparent;
  color: #fff;
}

.wt-ai-btn:hover {
  background: linear-gradient(135deg, #5a6fd6 0%, #6a4192 100%);
  border-color: transparent;
  color: #fff;
}

.wt-ai-btn:active {
  background: linear-gradient(135deg, #4e5fc0 0%, #5e3782 100%);
}
</style>