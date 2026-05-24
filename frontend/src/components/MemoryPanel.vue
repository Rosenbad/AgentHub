<template>
  <div class="memory-panel">
    <div class="panel-header">
      <h3>🧠 记忆状态</h3>
      <el-button size="small" text @click="refresh">
        <el-icon><Refresh /></el-icon>
      </el-button>
    </div>

    <el-tabs v-model="activeTab" class="memory-tabs">
      <el-tab-pane label="上下文" name="context">
        <div class="layer-status">
          <div class="layer-item">
            <div class="layer-header">
              <span class="layer-name">第一层：身份记忆</span>
              <el-tag :type="identityStatus === 'active' ? 'success' : 'info'" size="small">
                {{ identityStatus === 'active' ? '已激活' : '未激活' }}
              </el-tag>
            </div>
            <div class="layer-info">
              <span v-if="identity">Agent: {{ identity.agent_role || '未设置' }}</span>
              <span v-else class="empty-text">暂无身份记忆</span>
            </div>
          </div>

          <div class="layer-item">
            <div class="layer-header">
              <span class="layer-name">第二层：关键事实</span>
              <el-tag :type="factsStatus === 'active' ? 'success' : 'info'" size="small">
                {{ factsStatus }}
              </el-tag>
            </div>
            <div class="layer-info">
              <span>{{ keyFacts.length }} 条事实</span>
              <span class="token-count">~{{ factsTokens }} tokens</span>
            </div>
          </div>

          <div class="layer-item">
            <div class="layer-header">
              <span class="layer-name">第三层：对话历史</span>
              <el-tag :type="summaryStatus === 'active' ? 'success' : 'info'" size="small">
                {{ summaryStatus }}
              </el-tag>
            </div>
            <div class="layer-info">
              <span>{{ messageCount }} 条消息</span>
              <span class="token-count">~{{ historyTokens }} tokens</span>
            </div>
          </div>
        </div>

        <div class="compression-section">
          <div class="compression-header">
            <span>压缩进度</span>
            <span class="compression-hint">{{ messageCount }}/{{ compressionThresholds.light }}</span>
          </div>
          <el-progress
            :percentage="compressionPercentage"
            :color="compressionColor"
            :stroke-width="8"
            :show-text="false"
          />
          <div class="compression-thresholds">
            <span class="threshold light">轻量压缩: {{ compressionThresholds.light }}</span>
            <span class="threshold deep">深度压缩: {{ compressionThresholds.deep }}</span>
          </div>
        </div>

        <div class="action-buttons">
          <el-button
            type="primary"
            size="small"
            :disabled="!shouldCompress"
            @click="handleCompress('auto')"
            :loading="compressing"
          >
            <el-icon><Compress /></el-icon>
            压缩上下文
          </el-button>
          <el-button size="small" @click="handleExtract" :loading="extracting">
            <el-icon><MagicStick /></el-icon>
            自动提取
          </el-button>
          <el-button size="small" type="danger" @click="handleClear">
            <el-icon><Delete /></el-icon>
            清空
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane label="关键事实" name="facts">
        <div class="facts-list">
          <div v-if="keyFacts.length === 0" class="empty-state">
            <el-icon size="32"><Document /></el-icon>
            <span>暂无关键事实</span>
            <span class="hint">发送消息后会自动提取</span>
          </div>

          <div v-for="fact in keyFacts" :key="fact.id" class="fact-item">
            <div class="fact-header">
              <span class="fact-key">{{ fact.fact_key }}</span>
              <div class="fact-actions">
                <el-rate v-model="fact.importance" :max="10" size="small" @change="updateImportance(fact)" />
                <el-button size="small" text type="danger" @click="deleteFact(fact.id)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
            </div>
            <div class="fact-value">{{ fact.fact_value }}</div>
            <div class="fact-meta">
              <span>访问 {{ fact.access_count }} 次</span>
              <span>{{ formatTime(fact.created_at) }}</span>
            </div>
          </div>
        </div>

        <div class="add-fact">
          <el-input v-model="newFactKey" placeholder="事实键名" size="small" />
          <el-input v-model="newFactValue" placeholder="事实内容" size="small" type="textarea" :rows="2" />
          <div class="add-fact-actions">
            <el-rate v-model="newFactImportance" :max="10" size="small" />
            <el-button type="primary" size="small" @click="addFact" :disabled="!newFactKey || !newFactValue">
              添加
            </el-button>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="跨会话知识" name="cross-session">
        <div class="cross-session-search">
          <el-input
            v-model="searchQuery"
            placeholder="搜索相关知识..."
            size="small"
            @keyup.enter="searchKnowledge"
          >
            <template #append>
              <el-button @click="searchKnowledge" :loading="searching">
                <el-icon><Search /></el-icon>
              </el-button>
            </template>
          </el-input>
          <el-select v-model="knowledgeTypeFilter" placeholder="知识类型" size="small" clearable>
            <el-option label="架构" value="architecture" />
            <el-option label="规范" value="convention" />
            <el-option label="模式" value="pattern" />
          </el-select>
        </div>

        <div class="knowledge-list">
          <div v-if="retrievedKnowledge.length === 0 && !searched" class="empty-state">
            <el-icon size="32"><Collection /></el-icon>
            <span>输入查询搜索相关知识</span>
          </div>

          <div v-for="item in retrievedKnowledge" :key="item.id" class="knowledge-item">
            <div class="knowledge-header">
              <el-tag size="small" :type="getTypeColor(item.knowledge_type)">
                {{ getTypeName(item.knowledge_type) }}
              </el-tag>
              <span class="relevance-score">相关度: {{ (item.relevance_score * 100).toFixed(0) }}%</span>
            </div>
            <div class="knowledge-content">{{ item.content }}</div>
            <div class="knowledge-footer">
              <span>使用 {{ item.use_count }} 次</span>
              <div class="feedback-buttons">
                <el-button size="small" text @click="giveFeedback(item.id, true)">
                  <el-icon><CircleCheck /></el-icon> 有帮助
                </el-button>
                <el-button size="small" text type="danger" @click="giveFeedback(item.id, false)">
                  <el-icon><CircleClose /></el-icon> 无帮助
                </el-button>
              </div>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="身份记忆" name="identity">
        <div class="identity-editor">
          <div class="editor-section">
            <label>Agent 角色定义</label>
            <el-input
              v-model="identityForm.agent_role"
              type="textarea"
              :rows="3"
              placeholder="定义 Agent 的角色和能力..."
              @blur="saveIdentity"
            />
          </div>

          <div class="editor-section">
            <label>系统级指令</label>
            <el-input
              v-model="identityForm.system_prompt"
              type="textarea"
              :rows="4"
              placeholder="全局系统指令和行为规范..."
              @blur="saveIdentity"
            />
          </div>

          <div class="editor-section">
            <label>用户偏好</label>
            <div class="preferences-list">
              <div v-for="(value, key) in identityForm.user_preferences" :key="key" class="pref-item">
                <span class="pref-key">{{ key }}</span>
                <el-input v-model="identityForm.user_preferences[key]" size="small" />
                <el-button size="small" text type="danger" @click="removePreference(key)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
              <div class="add-pref">
                <el-input v-model="newPrefKey" placeholder="偏好键" size="small" />
                <el-input v-model="newPrefValue" placeholder="偏好值" size="small" />
                <el-button size="small" @click="addPreference">添加</el-button>
              </div>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="showClearConfirm" title="确认清空" width="400px">
      <p>确定要清空当前会话的所有记忆吗？此操作不可撤销。</p>
      <template #footer>
        <el-button @click="showClearConfirm = false">取消</el-button>
        <el-button type="danger" @click="confirmClear">确认清空</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh,
  Compress,
  MagicStick,
  Delete,
  Document,
  Search,
  Collection,
  CircleCheck,
  CircleClose,
} from '@element-plus/icons-vue'

interface KeyFact {
  id: string
  session_id: string
  fact_key: string
  fact_value: string
  importance: number
  access_count: number
  created_at: string
}

interface Identity {
  id: string
  session_id: string
  agent_role: string
  system_prompt: string
  user_preferences: Record<string, any>
  created_at: string
  updated_at: string
}

interface RetrievedKnowledge {
  id: string
  knowledge_type: string
  content: string
  relevance_score: number
  use_count: number
  created_at: string
}

interface MemoryStats {
  session_id: string
  message_count: number
  identity_exists: boolean
  key_facts_count: number
  summaries_count: number
  total_tokens_estimate: number
  should_compress: boolean
  recommended_compression: string
  compression_thresholds: {
    light: number
    deep: number
    emergency: number
  }
}

const props = defineProps<{
  sessionId: string
  projectPath?: string
}>()

const activeTab = ref('context')
const loading = ref(false)
const compressing = ref(false)
const extracting = ref(false)
const searching = ref(false)
const searched = ref(false)
const showClearConfirm = ref(false)

const stats = ref<MemoryStats | null>(null)
const identity = ref<Identity | null>(null)
const keyFacts = ref<KeyFact[]>([])
const retrievedKnowledge = ref<RetrievedKnowledge[]>([])

const searchQuery = ref('')
const knowledgeTypeFilter = ref('')

const identityForm = ref({
  agent_role: '',
  system_prompt: '',
  user_preferences: {} as Record<string, any>,
})

const newFactKey = ref('')
const newFactValue = ref('')
const newFactImportance = ref(5)

const newPrefKey = ref('')
const newPrefValue = ref('')

const identityStatus = computed(() => identity.value ? 'active' : 'empty')

const factsStatus = computed(() => {
  if (keyFacts.value.length === 0) return 'inactive'
  return `active (${keyFacts.value.length})`
})

const summaryStatus = computed(() => {
  if (stats.value?.summaries_count && stats.value.summaries_count > 0) return 'active'
  return 'none'
})

const messageCount = computed(() => stats.value?.message_count || 0)
const historyTokens = computed(() => {
  if (!stats.value) return 0
  return Math.round(stats.value.total_tokens_estimate * 0.5)
})

const factsTokens = computed(() => {
  return Math.round(keyFacts.value.reduce((acc, f) => acc + f.fact_value.length, 0) / 2)
})

const shouldCompress = computed(() => stats.value?.should_compress || false)

const compressionThresholds = computed(() => stats.value?.compression_thresholds || {
  light: 20,
  deep: 50,
  emergency: 3000,
})

const compressionPercentage = computed(() => {
  const threshold = compressionThresholds.value.light
  const pct = (messageCount.value / threshold) * 100
  return Math.min(100, pct)
})

const compressionColor = computed(() => {
  if (messageCount.value > compressionThresholds.value.deep) return '#f56c6c'
  if (messageCount.value > compressionThresholds.value.light) return '#e6a23c'
  return '#67c23a'
})

async function loadMemoryStats() {
  if (!props.sessionId) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/stats`)
    if (res.ok) {
      stats.value = await res.json()
    }
  } catch (e) {
    console.error('Failed to load memory stats:', e)
  }
}

async function loadIdentity() {
  if (!props.sessionId) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/identity`)
    if (res.ok) {
      const data = await res.json()
      identity.value = data
      if (data) {
        identityForm.value = {
          agent_role: data.agent_role || '',
          system_prompt: data.system_prompt || '',
          user_preferences: data.user_preferences || {},
        }
      }
    }
  } catch (e) {
    console.error('Failed to load identity:', e)
  }
}

async function loadKeyFacts() {
  if (!props.sessionId) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/facts`)
    if (res.ok) {
      keyFacts.value = await res.json()
    }
  } catch (e) {
    console.error('Failed to load key facts:', e)
  }
}

async function saveIdentity() {
  if (!props.sessionId) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/identity`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        agent_role: identityForm.value.agent_role,
        system_prompt: identityForm.value.system_prompt,
        user_preferences: identityForm.value.user_preferences,
      }),
    })
    if (res.ok) {
      identity.value = await res.json()
      ElMessage.success('身份记忆已保存')
    }
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function addFact() {
  if (!props.sessionId || !newFactKey.value || !newFactValue.value) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/facts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        fact_key: newFactKey.value,
        fact_value: newFactValue.value,
        importance: newFactImportance.value,
      }),
    })
    if (res.ok) {
      const fact = await res.json()
      keyFacts.value.push(fact)
      newFactKey.value = ''
      newFactValue.value = ''
      newFactImportance.value = 5
      ElMessage.success('关键事实已添加')
    }
  } catch (e) {
    ElMessage.error('添加失败')
  }
}

async function deleteFact(factId: string) {
  if (!props.sessionId) return
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/facts/${factId}`, {
      method: 'DELETE',
    })
    if (res.ok) {
      keyFacts.value = keyFacts.value.filter(f => f.id !== factId)
      ElMessage.success('已删除')
    }
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

async function updateImportance(fact: KeyFact) {
  ElMessage.info('重要性已更新')
}

async function handleCompress(type: string = 'auto') {
  if (!props.sessionId) return
  compressing.value = true
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/compress`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ compression_type: type }),
    })
    if (res.ok) {
      const result = await res.json()
      ElMessage.success(`压缩完成：${type}，节省 ${result.tokens_saved} tokens`)
      await refresh()
    }
  } catch (e) {
    ElMessage.error('压缩失败')
  } finally {
    compressing.value = false
  }
}

async function handleExtract() {
  if (!props.sessionId) return
  extracting.value = true
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}/extract`, {
      method: 'POST',
    })
    if (res.ok) {
      const result = await res.json()
      ElMessage.success(`提取完成：${result.facts_extracted} 条事实，${result.knowledge_extracted} 条知识`)
      await loadKeyFacts()
    }
  } catch (e) {
    ElMessage.error('提取失败')
  } finally {
    extracting.value = false
  }
}

async function handleClear() {
  showClearConfirm.value = true
}

async function confirmClear() {
  if (!props.sessionId) return
  showClearConfirm.value = false
  try {
    const res = await fetch(`/api/memory/sessions/${props.sessionId}`, {
      method: 'DELETE',
    })
    if (res.ok) {
      ElMessage.success('记忆已清空')
      await refresh()
    }
  } catch (e) {
    ElMessage.error('清空失败')
  }
}

async function searchKnowledge() {
  if (!props.projectPath || !searchQuery.value) {
    ElMessage.warning('请输入项目路径和查询内容')
    return
  }
  searching.value = true
  searched.value = true
  try {
    const params = new URLSearchParams({
      query: searchQuery.value,
      top_k: '10',
    })
    if (knowledgeTypeFilter.value) {
      params.append('knowledge_type', knowledgeTypeFilter.value)
    }
    const res = await fetch(`/api/memory/cross-session/${encodeURIComponent(props.projectPath)}/retrieve?${params}`)
    if (res.ok) {
      retrievedKnowledge.value = await res.json()
    }
  } catch (e) {
    ElMessage.error('搜索失败')
  } finally {
    searching.value = false
  }
}

async function giveFeedback(knowledgeId: string, helpful: boolean) {
  try {
    const res = await fetch(`/api/memory/cross-session/${knowledgeId}/feedback?helpful=${helpful}`, {
      method: 'POST',
    })
    if (res.ok) {
      ElMessage.success(helpful ? '感谢反馈' : '已记录')
    }
  } catch (e) {
    ElMessage.error('反馈失败')
  }
}

function addPreference() {
  if (!newPrefKey.value || !newPrefValue.value) return
  identityForm.value.user_preferences[newPrefKey.value] = newPrefValue.value
  newPrefKey.value = ''
  newPrefValue.value = ''
  saveIdentity()
}

function removePreference(key: string) {
  delete identityForm.value.user_preferences[key]
  saveIdentity()
}

function getTypeColor(type: string): string {
  const colors: Record<string, string> = {
    architecture: 'primary',
    convention: 'success',
    pattern: 'warning',
  }
  return colors[type] || 'info'
}

function getTypeName(type: string): string {
  const names: Record<string, string> = {
    architecture: '架构',
    convention: '规范',
    pattern: '模式',
  }
  return names[type] || type
}

function formatTime(iso: string): string {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

async function refresh() {
  loading.value = true
  try {
    await Promise.all([
      loadMemoryStats(),
      loadIdentity(),
      loadKeyFacts(),
    ])
  } finally {
    loading.value = false
  }
}

watch(() => props.sessionId, () => {
  if (props.sessionId) {
    refresh()
  }
}, { immediate: true })

onMounted(() => {
  if (props.sessionId) {
    refresh()
  }
})
</script>

<style scoped>
.memory-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid #e4e7ed;
}

.panel-header h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}

.memory-tabs {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.memory-tabs :deep(.el-tabs__content) {
  flex: 1;
  overflow-y: auto;
  padding: 12px 16px;
}

.layer-status {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}

.layer-item {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px;
}

.layer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.layer-name {
  font-weight: 600;
  font-size: 13px;
}

.layer-info {
  font-size: 12px;
  color: #606266;
  display: flex;
  justify-content: space-between;
}

.token-count {
  color: #909399;
}

.empty-text {
  color: #c0c4cc;
  font-style: italic;
}

.compression-section {
  margin-bottom: 16px;
}

.compression-header {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  margin-bottom: 8px;
}

.compression-hint {
  color: #909399;
}

.compression-thresholds {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  margin-top: 6px;
}

.threshold {
  padding: 2px 6px;
  border-radius: 4px;
}

.threshold.light {
  background: #fdf6ec;
  color: #e6a23c;
}

.threshold.deep {
  background: #fef0f0;
  color: #f56c6c;
}

.action-buttons {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.facts-list,
.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}

.fact-item,
.knowledge-item {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 12px;
}

.fact-header,
.knowledge-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.fact-key {
  font-weight: 600;
  font-size: 13px;
}

.fact-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.fact-value,
.knowledge-content {
  font-size: 12px;
  color: #606266;
  line-height: 1.5;
  word-break: break-word;
}

.fact-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #909399;
  margin-top: 8px;
}

.add-fact {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px dashed #e4e7ed;
}

.add-fact-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 32px;
  color: #909399;
  gap: 8px;
}

.empty-state .hint {
  font-size: 12px;
  color: #c0c4cc;
}

.cross-session-search {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.cross-session-search .el-input {
  flex: 1;
}

.knowledge-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
  font-size: 11px;
  color: #909399;
}

.feedback-buttons {
  display: flex;
  gap: 4px;
}

.identity-editor {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.editor-section label {
  display: block;
  font-weight: 600;
  font-size: 13px;
  margin-bottom: 8px;
}

.preferences-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pref-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pref-key {
  font-weight: 500;
  min-width: 80px;
  font-size: 12px;
}

.add-pref {
  display: flex;
  gap: 8px;
  align-items: center;
  padding-top: 8px;
  border-top: 1px dashed #e4e7ed;
}

.add-pref .el-input {
  flex: 1;
}

.relevance-score {
  font-size: 11px;
  color: #67c23a;
}
</style>
