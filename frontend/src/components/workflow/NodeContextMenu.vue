<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="node-context-menu"
      :style="{ left: position.x + 'px', top: position.y + 'px' }"
      @click.stop
    >
      <div class="ncm-item" @click="handleAction('duplicate')">
        <el-icon><CopyDocument /></el-icon>
        <span>复制节点</span>
        <span class="ncm-shortcut">Ctrl+D</span>
      </div>
      <div class="ncm-item" @click="handleAction('disable')">
        <el-icon><Remove /></el-icon>
        <span>{{ nodeData?.config?.disabled ? '启用节点' : '禁用节点' }}</span>
      </div>
      <div class="ncm-divider" />
      <div class="ncm-item" @click="handleAction('breakpoint')">
        <el-icon><VideoCamera /></el-icon>
        <span>{{ hasBreakpoint ? '移除断点' : '设置断点' }}</span>
      </div>
      <div class="ncm-item" @click="handleAction('copyConfig')">
        <el-icon><Document /></el-icon>
        <span>复制配置</span>
      </div>
      <div class="ncm-divider" />
      <div class="ncm-item ncm-item-danger" @click="handleAction('delete')">
        <el-icon><Delete /></el-icon>
        <span>删除节点</span>
        <span class="ncm-shortcut">Delete</span>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { CopyDocument, Remove, VideoCamera, Document, Delete } from '@element-plus/icons-vue'

const props = defineProps<{
  visible: boolean
  position: { x: number; y: number }
  nodeId: string | null
  nodeData?: Record<string, any> | null
  hasBreakpoint?: boolean
}>()

const emit = defineEmits<{
  close: []
  duplicate: [nodeId: string]
  disable: [nodeId: string]
  breakpoint: [nodeId: string]
  copyConfig: [nodeId: string]
  delete: [nodeId: string]
}>()

function handleAction(action: string) {
  if (props.nodeId) {
    switch (action) {
      case 'duplicate': emit('duplicate', props.nodeId); break
      case 'disable': emit('disable', props.nodeId); break
      case 'breakpoint': emit('breakpoint', props.nodeId); break
      case 'copyConfig': emit('copyConfig', props.nodeId); break
      case 'delete': emit('delete', props.nodeId); break
    }
  }
}
</script>

<style scoped>
.node-context-menu {
  position: fixed;
  z-index: 9999;
  min-width: 180px;
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  padding: 4px 0;
  font-size: 13px;
}

.ncm-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  cursor: pointer;
  color: #303133;
  transition: background 0.15s;
}

.ncm-item:hover {
  background: #f5f7fa;
}

.ncm-item .el-icon {
  font-size: 15px;
  color: #606266;
}

.ncm-shortcut {
  margin-left: auto;
  font-size: 11px;
  color: #909399;
}

.ncm-item-danger {
  color: #f56c6c;
}

.ncm-item-danger:hover {
  background: #fef0f0;
}

.ncm-item-danger .el-icon {
  color: #f56c6c;
}

.ncm-divider {
  height: 1px;
  background: #ebeef5;
  margin: 4px 0;
}
</style>