<template>
  <div class="right-panel-wrapper">
    <div class="right-panel" :class="{ collapsed: !panel.visible }" :style="{ width: panel.visible ? panel.width + 'px' : '0px' }">
    <!-- 面板切换 Tab -->
    <div class="panel-tabs" v-if="panel.visible">
      <div
        class="panel-tab"
        :class="{ active: panel.active === 'diff' }"
        @click="panel.switchTab('diff')"
        title="代码 Diff (Ctrl+Shift+D)"
      >
        <el-icon><Tickets /></el-icon>
        <span>Diff</span>
        <span class="tab-shortcut">Ctrl+Shift+D</span>
      </div>
      <div
        class="panel-tab"
        :class="{ active: panel.active === 'preview' }"
        @click="panel.switchTab('preview')"
        title="网页预览"
      >
        <el-icon><Monitor /></el-icon>
        <span>预览</span>
      </div>
      <div
        class="panel-tab"
        :class="{ active: panel.active === 'review' }"
        @click="panel.switchTab('review')"
        title="代码审查"
      >
        <el-icon><Search /></el-icon>
        <span>审查</span>
        <el-badge v-if="reviewBadgeCount > 0" :value="reviewBadgeCount" :max="99" class="review-badge" />
      </div>
      <div
        class="panel-tab"
        :class="{ active: panel.active === 'audit' }"
        @click="panel.switchTab('audit')"
        title="决策历史与回放"
      >
        <el-icon><Clock /></el-icon>
        <span>审计</span>
      </div>
      <div
        class="panel-tab"
        :class="{ active: panel.active === 'timeline' }"
        @click="panel.switchTab('timeline')"
        title="执行时间轴"
      >
        <el-icon><DataLine /></el-icon>
        <span>时间轴</span>
      </div>
      <el-button size="small" text class="panel-close" @click="panel.close()" title="关闭面板">
        <el-icon><Close /></el-icon>
      </el-button>
    </div>

    <!-- Diff 面板 -->
    <div class="panel-content" v-if="panel.active === 'diff' && panel.visible">
      <DiffPanel />
    </div>

    <!-- 预览面板 -->
    <div class="panel-content" v-if="panel.active === 'preview' && panel.visible">
      <PreviewPanel />
    </div>

    <!-- 审查面板 -->
    <div class="panel-content" v-if="panel.active === 'review' && panel.visible">
      <ReviewPanel />
    </div>

    <!-- 审计面板 -->
    <div class="panel-content" v-if="panel.active === 'audit' && panel.visible">
      <AuditPanel v-if="chatStore.currentSession" :sessionId="chatStore.currentSession.id" @close="panel.close()" />
      <div v-else class="audit-empty">
        <p>请先选择一个会话</p>
      </div>
    </div>

    <!-- 时间轴面板 -->
    <div class="panel-content" v-if="panel.active === 'timeline' && panel.visible">
      <ExecutionTimeline v-if="chatStore.currentSession" :sessionId="chatStore.currentSession.id" />
      <div v-else class="audit-empty">
        <p>请先选择一个会话</p>
      </div>
    </div>

  </div>

  <!-- 折叠态：侧边触发条 -->
  <div class="panel-trigger" v-if="!panel.visible" @click="panel.toggle()" title="打开工作面板">
    <el-icon><DArrowLeft /></el-icon>
  </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Tickets, Monitor, Close, DArrowLeft, Search, Clock, DataLine } from '@element-plus/icons-vue'
import { useWorkPanelStore } from '@/stores/workPanel'
import { useChatStore } from '@/stores/chat'
import DiffPanel from './DiffPanel.vue'
import PreviewPanel from './PreviewPanel.vue'
import ReviewPanel from './ReviewPanel.vue'
import AuditPanel from './AuditPanel.vue'
import ExecutionTimeline from './ExecutionTimeline.vue'

const panel = useWorkPanelStore()
const chatStore = useChatStore()

const reviewBadgeCount = computed(() => {
  if (!panel.reviewResult) return 0
  let total = 0
  for (const result of panel.reviewResult.results || []) {
    total += result.issues?.length || 0
  }
  return total
})

function handleKeydown(e: KeyboardEvent) {
  if (e.ctrlKey && e.shiftKey && e.key === 'D') {
    e.preventDefault()
    panel.switchTab('diff')
  }
}

import { onMounted, onBeforeUnmount } from 'vue'
onMounted(() => document.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', handleKeydown))
</script>

<style scoped>
.right-panel-wrapper {
  display: flex;
  height: 100%;
}

.right-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  transition: width 0.2s ease;
}

.right-panel.collapsed { width: 0 !important; overflow: hidden; }

.panel-tabs {
  display: flex;
  align-items: center;
  padding: 6px 10px;
  border-bottom: 1px solid #e4e7ed;
  gap: 2px;
  flex-shrink: 0;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
}

.panel-tabs::-webkit-scrollbar { display: none; }

.panel-tab {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
  color: #909399;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
  flex-shrink: 0;
}

.panel-tab:hover { background: #f0f2f5; color: #606266; }
.panel-tab.active { background: #ecf5ff; color: #409eff; font-weight: 500; }

.review-badge {
  margin-left: 4px;
}

.tab-shortcut {
  font-size: 10px;
  color: #c0c4cc;
  margin-left: 2px;
  display: none;
}
.panel-tab:hover .tab-shortcut { display: inline; }

.panel-close { margin-left: auto; }

.panel-content {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* 折叠触发条 */
.panel-trigger {
  position: fixed;
  right: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 24px;
  height: 48px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-right: none;
  border-radius: 8px 0 0 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 50;
  color: #909399;
  box-shadow: -2px 0 8px rgba(0,0,0,0.04);
  transition: all 0.15s;
}

.panel-trigger:hover {
  color: #409eff;
  box-shadow: -4px 0 16px rgba(0,0,0,0.08);
}

.audit-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--el-text-color-secondary);
}
</style>