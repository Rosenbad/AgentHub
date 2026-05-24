<template>
  <div class="shared-chat-view">
    <div v-if="loading" class="loading-state">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>加载中...</span>
    </div>

    <div v-else-if="error" class="error-state">
      <el-icon><CircleClose /></el-icon>
      <span>{{ error }}</span>
    </div>

    <template v-else-if="data">
      <div class="shared-header">
        <div class="header-info">
          <span class="header-title">{{ data.session.title }}</span>
          <el-tag size="small" type="info">只读分享</el-tag>
          <el-tag size="small" :type="data.session.mode === 'group' ? 'warning' : 'success'">
            {{ data.session.mode === 'group' ? '群聊' : '单聊' }}
          </el-tag>
        </div>
        <div class="header-agents">
          <el-tag v-for="agent in data.session.agents" :key="agent" size="small" effect="plain">
            {{ agent }}
          </el-tag>
        </div>
      </div>

      <div class="shared-messages">
        <div
          v-for="msg in data.messages"
          :key="msg.id"
          class="message-row"
          :class="`role-${msg.role}`"
        >
          <div class="message-sender">
            <span class="sender-name">{{ msg.sender }}</span>
            <span class="message-time">{{ formatTime(msg.created_at) }}</span>
          </div>
          <div class="message-content" v-html="renderContent(msg.content)"></div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Loading, CircleClose } from '@element-plus/icons-vue'
import { getSharedSession, type SharedSessionData } from '@/api'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const data = ref<SharedSessionData | null>(null)

function formatTime(ts: string): string {
  if (!ts) return ''
  return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#x27;')
}

function renderContent(content: string): string {
  // 先转义 HTML，再做 markdown 渲染
  const safe = escapeHtml(content)
  return safe
    .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code class="lang-$1">$2</code></pre>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
}

onMounted(async () => {
  const token = route.params.token as string
  if (!token) {
    error.value = '无效的分享链接'
    loading.value = false
    return
  }

  try {
    data.value = await getSharedSession(token)
  } catch (e: any) {
    error.value = e?.response?.data?.detail || '加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.shared-chat-view {
  max-width: 800px;
  margin: 0 auto;
  padding: 20px;
  height: 100vh;
  overflow-y: auto;
}

.loading-state, .error-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 60px;
  color: #909399;
}

.shared-header {
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-bottom: 20px;
}

.header-info {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
}

.header-agents {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.shared-messages {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.message-row {
  padding: 12px;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #e4e7ed;
}

.role-user {
  background: #ecf5ff;
  border-color: #d9ecff;
}

.message-sender {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.sender-name {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.message-time {
  font-size: 11px;
  color: #c0c4cc;
}

.message-content {
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
}

.message-content :deep(pre) {
  background: #f5f7fa;
  padding: 8px 12px;
  border-radius: 4px;
  overflow-x: auto;
  margin: 8px 0;
}

.message-content :deep(code) {
  background: #f0f2f5;
  padding: 2px 4px;
  border-radius: 3px;
  font-size: 13px;
}
</style>
