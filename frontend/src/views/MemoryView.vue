<template>
  <div class="memory-page">
    <div class="page-header">
      <h3>记忆管理</h3>
      <div class="header-actions">
        <el-tag type="info" size="small">三层记忆架构</el-tag>
      </div>
    </div>

    <div class="memory-layout">
      <!-- 左侧：会话记忆 -->
      <div class="memory-left">
        <div class="section-card">
          <div class="section-header">
            <h4>会话记忆</h4>
            <el-select v-model="selectedSession" placeholder="选择会话" size="small" style="width: 200px" @change="loadSessionMemory">
              <el-option v-for="s in sessions" :key="s.id" :label="s.title" :value="s.id" />
            </el-select>
          </div>

          <div v-if="selectedSession" class="memory-layers">
            <!-- 第一层：身份记忆 -->
            <div class="layer-card">
              <div class="layer-header">
                <el-tag type="primary" effect="dark" size="small">第一层</el-tag>
                <span class="layer-title">身份记忆</span>
                <span class="layer-desc">Agent 角色、用户偏好</span>
              </div>
              <div v-if="identity" class="layer-content">
                <div class="fact-item">
                  <span class="fact-key">角色</span>
                  <span class="fact-value">{{ identity.agent_role || '未设置' }}</span>
                </div>
                <div class="fact-item">
                  <span class="fact-key">系统提示</span>
                  <span class="fact-value">{{ identity.system_prompt || '未设置' }}</span>
                </div>
                <div class="fact-item">
                  <span class="fact-key">用户偏好</span>
                  <span class="fact-value">{{ formatJson(identity.user_preferences) }}</span>
                </div>
              </div>
              <div v-else class="layer-empty">暂无身份记忆</div>
            </div>

            <!-- 第二层：关键事实 -->
            <div class="layer-card">
              <div class="layer-header">
                <el-tag type="success" effect="dark" size="small">第二层</el-tag>
                <span class="layer-title">关键事实</span>
                <span class="layer-desc">对话中提取的重要信息</span>
                <el-button size="small" text @click="showAddFact = true">
                  <el-icon><Plus /></el-icon>
                </el-button>
              </div>
              <div v-if="keyFacts.length > 0" class="layer-content">
                <div v-for="fact in keyFacts" :key="fact.id" class="fact-item">
                  <span class="fact-key">{{ fact.fact_key }}</span>
                  <span class="fact-value">{{ fact.fact_value }}</span>
                  <el-button size="small" text type="danger" @click="deleteFact(fact.id)">
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
              </div>
              <div v-else class="layer-empty">暂无关键事实</div>
            </div>

            <!-- 第三层：历史摘要 -->
            <div class="layer-card">
              <div class="layer-header">
                <el-tag type="warning" effect="dark" size="small">第三层</el-tag>
                <span class="layer-title">历史摘要</span>
                <span class="layer-desc">长对话压缩结果</span>
                <el-button size="small" text @click="compressSession">
                  <el-icon><FolderOpened /></el-icon>
                  压缩
                </el-button>
              </div>
              <div class="layer-content">
                <div class="stat-row">
                  <span>消息数量</span>
                  <span>{{ stats.message_count || 0 }}</span>
                </div>
                <div class="stat-row">
                  <span>摘要数量</span>
                  <span>{{ stats.summaries_count || 0 }}</span>
                </div>
                <div class="stat-row">
                  <span>预估 Tokens</span>
                  <span>{{ stats.total_tokens_estimate || 0 }}</span>
                </div>
                <div class="stat-row">
                  <span>需要压缩</span>
                  <el-tag :type="stats.should_compress ? 'danger' : 'success'" size="small">
                    {{ stats.should_compress ? '是' : '否' }}
                  </el-tag>
                </div>
              </div>
            </div>
          </div>
          <div v-else class="empty-hint">请选择一个会话查看记忆</div>
        </div>
      </div>

      <!-- 右侧：跨会话知识库 -->
      <div class="memory-right">
        <div class="section-card">
          <div class="section-header">
            <h4>知识库</h4>
            <el-button type="primary" size="small" @click="showAddKnowledge = true">
              <el-icon><Plus /></el-icon>
              添加知识
            </el-button>
          </div>

          <div class="knowledge-list" v-loading="knowledgeLoading">
            <div v-if="knowledgeList.length === 0 && !knowledgeLoading" class="empty-hint">
              暂无知识，点击上方按钮添加
            </div>
            <div v-for="item in knowledgeList" :key="item.id" class="knowledge-item">
              <div class="knowledge-header">
                <el-tag size="small" :type="getKnowledgeTypeTag(item.knowledge_type)">
                  {{ item.knowledge_type }}
                </el-tag>
                <span class="knowledge-time">{{ formatTime(item.created_at) }}</span>
                <el-button size="small" text type="danger" @click="deleteKnowledge(item.id)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </div>
              <div class="knowledge-content">{{ item.content }}</div>
              <div class="knowledge-meta">
                <span>使用次数: {{ item.use_count || 0 }}</span>
                <span>相关度: {{ (item.relevance_score * 100).toFixed(0) }}%</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 添加关键事实弹窗 -->
    <el-dialog v-model="showAddFact" title="添加关键事实" width="400px">
      <el-form :model="newFact" label-width="80px">
        <el-form-item label="键">
          <el-input v-model="newFact.fact_key" placeholder="例如：用户角色" />
        </el-form-item>
        <el-form-item label="值">
          <el-input v-model="newFact.fact_value" type="textarea" :rows="3" placeholder="例如：全栈工程师" />
        </el-form-item>
        <el-form-item label="重要性">
          <el-slider v-model="newFact.importance" :min="1" :max="10" show-stops />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddFact = false">取消</el-button>
        <el-button type="primary" @click="addFact">添加</el-button>
      </template>
    </el-dialog>

    <!-- 添加知识弹窗 -->
    <el-dialog v-model="showAddKnowledge" title="添加知识" width="500px">
      <el-form :model="newKnowledge" label-width="80px">
        <el-form-item label="类型">
          <el-select v-model="newKnowledge.knowledge_type" placeholder="选择类型">
            <el-option label="链接" value="link" />
            <el-option label="文档" value="document" />
            <el-option label="代码" value="code" />
            <el-option label="笔记" value="note" />
          </el-select>
        </el-form-item>
        <el-form-item label="内容">
          <el-input v-model="newKnowledge.content" type="textarea" :rows="6" placeholder="输入知识内容，或粘贴链接让系统自动抓取" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddKnowledge = false">取消</el-button>
        <el-button type="primary" :disabled="!newKnowledge.content.trim()" @click="addKnowledge">
          {{ newKnowledge.knowledge_type === 'link' ? '抓取并保存' : '保存' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Plus, Delete, FolderOpened } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api'

// 会话相关
const sessions = ref<any[]>([])
const selectedSession = ref('')
const identity = ref<any>(null)
const keyFacts = ref<any[]>([])
const stats = ref<any>({})

// 知识库相关
const knowledgeList = ref<any[]>([])
const knowledgeLoading = ref(false)
const currentProjectPath = ref('')

// 弹窗控制
const showAddFact = ref(false)
const showAddKnowledge = ref(false)

const newFact = ref({
  fact_key: '',
  fact_value: '',
  importance: 5,
})

const newKnowledge = ref({
  knowledge_type: 'note',
  content: '',
})

// 加载会话列表
async function loadSessions() {
  try {
    const res = await http.get('/chat/sessions')
    sessions.value = res.data || []
  } catch (e) {
    console.error('加载会话失败', e)
  }
}

// 加载会话记忆
async function loadSessionMemory() {
  if (!selectedSession.value) return

  try {
    // 加载身份记忆
    const ctxRes = await http.get(`/memory/sessions/${selectedSession.value}/context`)
    identity.value = ctxRes.data.identity
    keyFacts.value = ctxRes.data.key_facts || []

    // 加载统计信息
    const statsRes = await http.get(`/memory/sessions/${selectedSession.value}/stats`)
    stats.value = statsRes.data
  } catch (e) {
    console.error('加载会话记忆失败', e)
  }
}

// 添加关键事实
async function addFact() {
  if (!selectedSession.value || !newFact.value.fact_key.trim()) return

  try {
    await http.post(`/memory/sessions/${selectedSession.value}/facts`, newFact.value)
    ElMessage.success('已添加')
    showAddFact.value = false
    newFact.value = { fact_key: '', fact_value: '', importance: 5 }
    await loadSessionMemory()
  } catch (e) {
    ElMessage.error('添加失败')
  }
}

// 删除关键事实
async function deleteFact(factId: string) {
  try {
    await ElMessageBox.confirm('确定删除这条记忆？', '确认')
    await http.delete(`/memory/sessions/${selectedSession.value}/facts/${factId}`)
    ElMessage.success('已删除')
    await loadSessionMemory()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

// 压缩会话
async function compressSession() {
  if (!selectedSession.value) return

  try {
    const res = await http.post(`/memory/sessions/${selectedSession.value}/compress`, {
      compression_type: 'auto',
    })
    if (res.data.success) {
      ElMessage.success(`压缩完成，节省 ${res.data.tokens_saved} tokens`)
      await loadSessionMemory()
    } else {
      ElMessage.info('无需压缩')
    }
  } catch (e) {
    ElMessage.error('压缩失败')
  }
}

// 加载知识库
async function loadKnowledge() {
  if (!currentProjectPath.value) return

  knowledgeLoading.value = true
  try {
    const res = await http.get(`/memory/cross-session/${currentProjectPath.value}/retrieve`, {
      params: { query: '', top_k: 50 },
    })
    knowledgeList.value = res.data || []
  } catch (e) {
    console.error('加载知识库失败', e)
  } finally {
    knowledgeLoading.value = false
  }
}

// 添加知识
async function addKnowledge() {
  if (!newKnowledge.value.content.trim()) return

  // 如果是链接，使用 fetch-and-store 接口
  if (newKnowledge.value.knowledge_type === 'link' && newKnowledge.value.content.match(/^https?:\/\//)) {
    try {
      ElMessage.info('正在抓取链接内容并存储...')
      await http.post('/knowledge/fetch-and-store', {
        url: newKnowledge.value.content,
        project_path: currentProjectPath.value,
      })
      ElMessage.success('链接内容已抓取并存储到知识库')
      showAddKnowledge.value = false
      newKnowledge.value = { knowledge_type: 'note', content: '' }
      await loadKnowledge()
      return
    } catch (e: any) {
      ElMessage.warning(e.response?.data?.detail || '链接抓取失败，将保存原始链接')
    }
  }

  try {
    await http.post('/memory/cross-session/store', {
      project_path: currentProjectPath.value,
      knowledge_type: newKnowledge.value.knowledge_type,
      content: newKnowledge.value.content,
    })
    ElMessage.success('知识已保存')
    showAddKnowledge.value = false
    newKnowledge.value = { knowledge_type: 'note', content: '' }
    await loadKnowledge()
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

// 删除知识
async function deleteKnowledge(knowledgeId: string) {
  try {
    await ElMessageBox.confirm('确定删除这条知识？', '确认')
    await http.delete(`/memory/cross-session/${knowledgeId}`)
    ElMessage.success('已删除')
    await loadKnowledge()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

// 获取知识类型标签颜色
function getKnowledgeTypeTag(type: string) {
  const map: Record<string, string> = {
    link: 'primary',
    document: 'success',
    code: 'warning',
    note: 'info',
  }
  return map[type] || ''
}

// 格式化 JSON
function formatJson(obj: any) {
  if (!obj) return '无'
  return JSON.stringify(obj, null, 2)
}

// 格式化时间
function formatTime(time: string) {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN')
}

// 加载项目路径
async function loadProjectPath() {
  try {
    const res = await http.get('/filesystem/project-path')
    currentProjectPath.value = res.data.project_path
  } catch (e) {
    console.error('加载项目路径失败', e)
  }
}

onMounted(async () => {
  await Promise.all([loadSessions(), loadProjectPath()])
  await loadKnowledge()
})
</script>

<style scoped>
.memory-page {
  padding: 20px;
  height: 100%;
  overflow-y: auto;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.page-header h3 {
  margin: 0;
  font-size: 18px;
  color: var(--cn-ink, #2c2c2c);
}

.memory-layout {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.section-card {
  background: var(--cn-paper, #f7f3ed);
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 10px;
  padding: 16px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.section-header h4 {
  margin: 0;
  font-size: 15px;
  color: var(--cn-ink, #2c2c2c);
}

.memory-layers {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.layer-card {
  background: var(--cn-paper-dark, #efe8dc);
  border-radius: 8px;
  padding: 12px;
}

.layer-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.layer-title {
  font-weight: 500;
  font-size: 14px;
  color: var(--cn-ink, #2c2c2c);
}

.layer-desc {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  flex: 1;
}

.layer-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.layer-empty {
  text-align: center;
  color: var(--cn-ink-light, #5a5a5a);
  font-size: 13px;
  padding: 12px;
}

.fact-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 6px 8px;
  background: var(--cn-paper, #f7f3ed);
  border-radius: 6px;
}

.fact-key {
  font-weight: 500;
  font-size: 13px;
  color: var(--cn-ink, #2c2c2c);
  min-width: 80px;
  flex-shrink: 0;
}

.fact-value {
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  flex: 1;
  word-break: break-all;
}

.stat-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 6px 0;
  font-size: 13px;
  color: var(--cn-ink, #2c2c2c);
}

.empty-hint {
  text-align: center;
  color: var(--cn-ink-light, #5a5a5a);
  font-size: 13px;
  padding: 20px;
}

.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 600px;
  overflow-y: auto;
}

.knowledge-item {
  background: var(--cn-paper-dark, #efe8dc);
  border-radius: 8px;
  padding: 12px;
}

.knowledge-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.knowledge-time {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  flex: 1;
}

.knowledge-content {
  font-size: 13px;
  color: var(--cn-ink, #2c2c2c);
  line-height: 1.5;
  max-height: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
}

.knowledge-meta {
  display: flex;
  gap: 16px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
}

/* 暗色主题 */
.app-dark .memory-page {
  background: var(--cn-paper);
  color: var(--cn-ink);
}

.app-dark .page-header h3 {
  color: var(--cn-ink);
}

.app-dark .section-card {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
}

.app-dark .section-header h4 {
  color: var(--cn-ink);
}

.app-dark .layer-card {
  background: var(--cn-paper);
}

.app-dark .layer-title {
  color: var(--cn-ink);
}

.app-dark .layer-desc {
  color: var(--cn-ink-light);
}

.app-dark .layer-empty {
  color: var(--cn-ink-light);
}

.app-dark .fact-item {
  background: var(--cn-paper-dark);
}

.app-dark .fact-key {
  color: var(--cn-ink);
}

.app-dark .fact-value {
  color: var(--cn-ink-light);
}

.app-dark .stat-row {
  color: var(--cn-ink);
}

.app-dark .empty-hint {
  color: var(--cn-ink-light);
}

.app-dark .knowledge-item {
  background: var(--cn-paper-dark);
}
</style>
