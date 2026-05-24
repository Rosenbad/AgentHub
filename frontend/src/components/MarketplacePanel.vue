<template>
  <div class="marketplace-panel">
    <div class="panel-header">
      <div class="header-title">
        <el-icon><Shop /></el-icon>
        <span>模板市场</span>
      </div>
      <div class="header-actions">
        <el-button size="small" @click="handleImport">
          <el-icon><Upload /></el-icon> 导入
        </el-button>
        <el-button type="primary" size="small" @click="openCreateDialog">
          <el-icon><Plus /></el-icon> 创建模板
        </el-button>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="marketplace-tabs">
      <el-tab-pane label="Agent 模板" name="agents">
        <template #label>
          <span class="tab-label">
            <el-icon><User /></el-icon>
            <span>Agent 模板</span>
            <el-tag size="small" type="info">{{ agentTemplates.length }}</el-tag>
          </span>
        </template>
      </el-tab-pane>
      <el-tab-pane label="工作流模板" name="workflows">
        <template #label>
          <span class="tab-label">
            <el-icon><Connection /></el-icon>
            <span>工作流模板</span>
            <el-tag size="small" type="info">{{ workflowTemplates.length }}</span>
          </span>
        </template>
      </el-tab-pane>
    </el-tabs>

    <div class="search-bar">
      <el-input
        v-model="searchQuery"
        placeholder="搜索模板名称或描述..."
        prefix-icon="Search"
        clearable
        size="default"
      />
      <el-select
        v-model="selectedTags"
        multiple
        placeholder="标签筛选"
        collapse-tags
        collapse-tags-tooltip
        style="width: 200px"
        clearable
      >
        <el-option
          v-for="tag in allTags"
          :key="tag"
          :label="tag"
          :value="tag"
        />
      </el-select>
    </div>

    <div class="template-list" v-loading="loading">
      <template v-if="activeTab === 'agents'">
        <div
          v-for="tpl in filteredAgentTemplates"
          :key="tpl.id"
          class="template-card"
          :class="{ 'builtin': tpl.is_builtin }"
          @click="openDetail('agent', tpl)"
        >
          <div class="card-header">
            <div class="card-title">
              <span class="template-name">{{ tpl.display_name }}</span>
              <el-tag v-if="tpl.is_builtin" size="small" type="success">内置</el-tag>
            </div>
            <div class="card-rating">
              <el-rate v-model="tpl.rating" disabled size="small" />
              <span class="rating-count">({{ tpl.rating_count }})</span>
            </div>
          </div>
          <div class="card-description">{{ tpl.description || '暂无描述' }}</div>
          <div class="card-tags">
            <el-tag
              v-for="tag in (tpl.tags || []).slice(0, 3)"
              :key="tag"
              size="small"
              effect="plain"
            >
              {{ tag }}
            </el-tag>
            <el-tag
              v-for="skill in (tpl.skill_tags || []).slice(0, 2)"
              :key="skill"
              size="small"
              type="info"
            >
              {{ skill }}
            </el-tag>
          </div>
          <div class="card-footer">
            <span class="use-count">
              <el-icon><Link /></el-icon>
              {{ tpl.use_count }} 次使用
            </span>
            <el-button type="primary" size="small" @click.stop="handleUseTemplate('agent', tpl)">
              使用
            </el-button>
          </div>
        </div>
      </template>

      <template v-else>
        <div
          v-for="tpl in filteredWorkflowTemplates"
          :key="tpl.id"
          class="template-card workflow-card"
          :class="{ 'builtin': tpl.is_builtin }"
          @click="openDetail('workflow', tpl)"
        >
          <div class="card-header">
            <div class="card-title">
              <span class="template-name">{{ tpl.display_name }}</span>
              <el-tag v-if="tpl.is_builtin" size="small" type="success">内置</el-tag>
              <el-tag size="small" type="warning">{{ tpl.pipeline_mode }}</el-tag>
            </div>
          </div>
          <div class="card-description">{{ tpl.description || '暂无描述' }}</div>
          <div class="card-agents-preview">
            <div class="agent-chips">
              <span
                v-for="(agent, idx) in (tpl.agents || []).slice(0, 4)"
                :key="idx"
                class="agent-chip"
              >
                {{ agent.name }}
              </span>
              <span v-if="(tpl.agents || []).length > 4" class="more-agents">
                +{{ tpl.agents.length - 4 }}
              </span>
            </div>
          </div>
          <div class="card-tags">
            <el-tag
              v-for="tag in (tpl.tags || []).slice(0, 3)"
              :key="tag"
              size="small"
              effect="plain"
            >
              {{ tag }}
            </el-tag>
          </div>
          <div class="card-footer">
            <span class="use-count">
              <el-icon><Link /></el-icon>
              {{ tpl.use_count }} 次使用
            </span>
            <el-button type="primary" size="small" @click.stop="handleUseTemplate('workflow', tpl)">
              使用
            </el-button>
          </div>
        </div>
      </template>

      <el-empty v-if="!loading && currentTemplates.length === 0" description="暂无模板" :image-size="60" />
    </div>

    <el-pagination
      v-if="totalCount > pageSize"
      v-model:current-page="currentPage"
      :page-size="pageSize"
      :total="totalCount"
      layout="prev, pager, next"
      class="pagination"
    />

    <el-dialog
      v-model="detailDialogVisible"
      :title="detailTemplate?.display_name || '模板详情'"
      width="700px"
    >
      <div v-if="detailTemplate" class="template-detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="名称">{{ detailTemplate.display_name }}</el-descriptions-item>
          <el-descriptions-item label="版本">{{ detailTemplate.version }}</el-descriptions-item>
          <el-descriptions-item label="作者">{{ detailTemplate.author || '未知' }}</el-descriptions-item>
          <el-descriptions-item label="使用次数">{{ detailTemplate.use_count }}</el-descriptions-item>
          <el-descriptions-item label="评分" :span="2">
            <el-rate v-model="detailTemplate.rating" disabled />
            ({{ detailTemplate.rating_count }} 人评分)
          </el-descriptions-item>
        </el-descriptions>

        <div class="detail-section">
          <h4>描述</h4>
          <p>{{ detailTemplate.description || '暂无描述' }}</p>
        </div>

        <div class="detail-section" v-if="detailType === 'agent' && detailTemplate.system_prompt">
          <h4>系统提示词</h4>
          <el-input
            v-model="detailTemplate.system_prompt"
            type="textarea"
            :rows="4"
            readonly
          />
        </div>

        <div class="detail-section" v-if="detailType === 'workflow' && detailTemplate.agents?.length">
          <h4>包含的 Agent</h4>
          <div class="agent-list">
            <div
              v-for="(agent, idx) in detailTemplate.agents"
              :key="idx"
              class="agent-item"
            >
              <el-tag>{{ agent.type }}</el-tag>
              <span>{{ agent.name }}</span>
            </div>
          </div>
        </div>

        <div class="detail-section" v-if="detailTemplate.tags?.length">
          <h4>标签</h4>
          <div class="tag-list">
            <el-tag v-for="tag in detailTemplate.tags" :key="tag" size="small">
              {{ tag }}
            </el-tag>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="handleExport">导出</el-button>
        <el-button @click="handleShare">分享</el-button>
        <el-button type="primary" @click="handleUseTemplate(detailType!, detailTemplate!)">
          使用此模板
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="createDialogVisible"
      :title="editingTemplate ? '编辑模板' : '创建模板'"
      width="600px"
    >
      <el-form :model="createForm" label-width="100px" size="default">
        <el-form-item label="模板类型" required>
          <el-radio-group v-model="createForm.type" :disabled="!!editingTemplate">
            <el-radio value="agent">Agent 模板</el-radio>
            <el-radio value="workflow">工作流模板</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="createForm.name" placeholder="模板唯一标识" :disabled="!!editingTemplate" />
        </el-form-item>
        <el-form-item label="显示名称" required>
          <el-input v-model="createForm.display_name" placeholder="中文显示名" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="createForm.description" type="textarea" :rows="3" placeholder="模板描述" />
        </el-form-item>
        <el-form-item label="作者">
          <el-input v-model="createForm.author" placeholder="作者名称" />
        </el-form-item>
        <el-form-item label="标签">
          <el-select v-model="createForm.tags" multiple placeholder="选择标签" style="width: 100%">
            <el-option label="前端" value="frontend" />
            <el-option label="后端" value="backend" />
            <el-option label="全栈" value="fullstack" />
            <el-option label="安全" value="security" />
            <el-option label="测试" value="testing" />
            <el-option label="DevOps" value="devops" />
            <el-option label="文档" value="docs" />
            <el-option label="数据分析" value="data" />
          </el-select>
        </el-form-item>

        <template v-if="createForm.type === 'agent'">
          <el-divider>Agent 配置</el-divider>
          <el-form-item label="Agent 类型">
            <el-input v-model="createForm.agent_type" placeholder="llm, code, search 等" />
          </el-form-item>
          <el-form-item label="系统提示词">
            <el-input v-model="createForm.system_prompt" type="textarea" :rows="5" placeholder="定义 Agent 角色的系统提示词" />
          </el-form-item>
          <el-form-item label="技能标签">
            <el-select v-model="createForm.skill_tags" multiple placeholder="选择技能">
              <el-option label="Vue" value="Vue" />
              <el-option label="React" value="React" />
              <el-option label="Python" value="Python" />
              <el-option label="TypeScript" value="TypeScript" />
              <el-option label="FastAPI" value="FastAPI" />
            </el-select>
          </el-form-item>
        </template>

        <template v-else>
          <el-divider>工作流配置</el-divider>
          <el-form-item label="执行模式">
            <el-radio-group v-model="createForm.execution_mode">
              <el-radio value="manual">手动</el-radio>
              <el-radio value="auto">自动</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="流水线模式">
            <el-select v-model="createForm.pipeline_mode" style="width: 100%">
              <el-option label="Flash 快速" value="flash" />
              <el-option label="Standard 标准" value="standard" />
              <el-option label="Enterprise 企业" value="enterprise" />
            </el-select>
          </el-form-item>
          <el-form-item label="包含 Agent">
            <el-select v-model="createForm.agents" multiple placeholder="选择 Agent" style="width: 100%">
              <el-option label="LLM" value="llm" />
              <el-option label="Code" value="code" />
              <el-option label="Search" value="search" />
              <el-option label="Print" value="print" />
            </el-select>
          </el-form-item>
        </template>
      </el-form>

      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleCreate">确认创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="shareDialogVisible" title="分享模板" width="500px">
      <div class="share-content">
        <p>生成分享链接：</p>
        <el-input v-model="shareLink" readonly>
          <template #append>
            <el-button @click="copyShareLink">复制</el-button>
          </template>
        </el-input>
        <p class="share-hint">链接有效期为 7 天</p>
      </div>
    </el-dialog>

    <el-dialog v-model="importDialogVisible" title="导入模板" width="500px">
      <el-form>
        <el-form-item label="模板 JSON">
          <el-input
            v-model="importJson"
            type="textarea"
            :rows="10"
            placeholder="粘贴导出的 JSON 内容"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmImport">确认导入</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="ratingDialogVisible" title="评分" width="400px">
      <div class="rating-form">
        <p>为 "{{ ratingTemplate?.display_name }}" 评分：</p>
        <el-rate v-model="ratingValue" show-text />
        <el-input
          v-model="ratingComment"
          type="textarea"
          :rows="3"
          placeholder="写下你的评价（可选）"
          style="margin-top: 16px"
        />
      </div>
      <template #footer>
        <el-button @click="ratingDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitRating">提交评分</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Shop, Upload, Plus, User, Connection, Link } from '@element-plus/icons-vue'
import type {
  AgentTemplate,
  WorkflowTemplate,
  PaginatedResponse,
  UseTemplateResult,
  TemplateExport,
  ImportResult,
  ShareLink,
} from '@/types'
import { useChatStore } from '@/stores/chat'
import * as api from '@/api'

const emit = defineEmits<{
  (e: 'template-used', sessionId: string): void
}>()

const chatStore = useChatStore()

const activeTab = ref<'agents' | 'workflows'>('agents')
const loading = ref(false)
const searchQuery = ref('')
const selectedTags = ref<string[]>([])
const currentPage = ref(1)
const pageSize = ref(20)

const agentTemplates = ref<AgentTemplate[]>([])
const workflowTemplates = ref<WorkflowTemplate[]>([])

const detailDialogVisible = ref(false)
const detailType = ref<'agent' | 'workflow' | null>(null)
const detailTemplate = ref<AgentTemplate | WorkflowTemplate | null>(null)

const createDialogVisible = ref(false)
const editingTemplate = ref<AgentTemplate | WorkflowTemplate | null>(null)
const createForm = ref({
  type: 'agent' as 'agent' | 'workflow',
  name: '',
  display_name: '',
  description: '',
  author: '',
  tags: [] as string[],
  agent_type: 'llm',
  system_prompt: '',
  skill_tags: [] as string[],
  execution_mode: 'manual',
  pipeline_mode: 'standard',
  agents: [] as string[],
})

const shareDialogVisible = ref(false)
const shareLink = ref('')

const importDialogVisible = ref(false)
const importJson = ref('')

const ratingDialogVisible = ref(false)
const ratingTemplate = ref<AgentTemplate | WorkflowTemplate | null>(null)
const ratingValue = ref(5)
const ratingComment = ref('')

const allTags = computed(() => {
  const tags = new Set<string>()
  agentTemplates.value.forEach(t => t.tags?.forEach(tag => tags.add(tag)))
  workflowTemplates.value.forEach(t => t.tags?.forEach(tag => tags.add(tag)))
  return Array.from(tags).sort()
})

const currentTemplates = computed(() => {
  if (activeTab.value === 'agents') {
    return agentTemplates.value
  }
  return workflowTemplates.value
})

const filteredAgentTemplates = computed(() => {
  let result = agentTemplates.value

  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(t =>
      t.name.toLowerCase().includes(q) ||
      t.display_name.toLowerCase().includes(q) ||
      (t.description || '').toLowerCase().includes(q)
    )
  }

  if (selectedTags.value.length > 0) {
    result = result.filter(t =>
      selectedTags.value.some(tag => t.tags?.includes(tag))
    )
  }

  return result
})

const filteredWorkflowTemplates = computed(() => {
  let result = workflowTemplates.value

  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(t =>
      t.name.toLowerCase().includes(q) ||
      t.display_name.toLowerCase().includes(q) ||
      (t.description || '').toLowerCase().includes(q)
    )
  }

  if (selectedTags.value.length > 0) {
    result = result.filter(t =>
      selectedTags.value.some(tag => t.tags?.includes(tag))
    )
  }

  return result
})

const totalCount = computed(() => {
  if (activeTab.value === 'agents') {
    return filteredAgentTemplates.value.length
  }
  return filteredWorkflowTemplates.value.length
})

async function fetchAgentTemplates() {
  loading.value = true
  try {
    const res = await api.fetchAgentTemplates({
      search: searchQuery.value || undefined,
      tag: selectedTags.value[0] || undefined,
      page: currentPage.value,
      page_size: pageSize.value,
    })
    agentTemplates.value = res.items as AgentTemplate[]
  } catch (error) {
    console.error('获取 Agent 模板失败:', error)
    ElMessage.error('获取模板列表失败')
  } finally {
    loading.value = false
  }
}

async function fetchWorkflowTemplates() {
  loading.value = true
  try {
    const res = await api.fetchWorkflowTemplates({
      search: searchQuery.value || undefined,
      tag: selectedTags.value[0] || undefined,
      page: currentPage.value,
      page_size: pageSize.value,
    })
    workflowTemplates.value = res.items as WorkflowTemplate[]
  } catch (error) {
    console.error('获取工作流模板失败:', error)
    ElMessage.error('获取模板列表失败')
  } finally {
    loading.value = false
  }
}

function openDetail(type: 'agent' | 'workflow', tpl: AgentTemplate | WorkflowTemplate) {
  detailType.value = type
  detailTemplate.value = tpl
  detailDialogVisible.value = true
}

async function handleUseTemplate(type: 'agent' | 'workflow', tpl: AgentTemplate | WorkflowTemplate) {
  try {
    let result: UseTemplateResult
    if (type === 'agent') {
      result = await api.useAgentTemplate(tpl.id)
    } else {
      result = await api.useWorkflowTemplate(tpl.id)
    }

    await chatStore.loadSessions()
    chatStore.selectSession(result.session_id)

    detailDialogVisible.value = false
    emit('template-used', result.session_id)
    ElMessage.success(`已使用 "${tpl.display_name}" 创建会话`)
  } catch (error) {
    console.error('使用模板失败:', error)
    ElMessage.error('使用模板失败')
  }
}

function openCreateDialog() {
  editingTemplate.value = null
  createForm.value = {
    type: activeTab.value === 'agents' ? 'agent' : 'workflow',
    name: '',
    display_name: '',
    description: '',
    author: '',
    tags: [],
    agent_type: 'llm',
    system_prompt: '',
    skill_tags: [],
    execution_mode: 'manual',
    pipeline_mode: 'standard',
    agents: [],
  }
  createDialogVisible.value = true
}

async function handleCreate() {
  if (!createForm.value.name || !createForm.value.display_name) {
    ElMessage.warning('请填写名称和显示名称')
    return
  }

  try {
    if (createForm.value.type === 'agent') {
      await api.createAgentTemplate({
        name: createForm.value.name,
        display_name: createForm.value.display_name,
        description: createForm.value.description,
        author: createForm.value.author,
        tags: createForm.value.tags,
        agent_type: createForm.value.agent_type,
        system_prompt: createForm.value.system_prompt,
        skill_tags: createForm.value.skill_tags,
      })
    } else {
      await api.createWorkflowTemplate({
        name: createForm.value.name,
        display_name: createForm.value.display_name,
        description: createForm.value.description,
        author: createForm.value.author,
        tags: createForm.value.tags,
        agents: createForm.value.agents.map(type => ({ type, name: type, config: {} })),
        execution_mode: createForm.value.execution_mode,
        pipeline_mode: createForm.value.pipeline_mode,
      })
    }

    ElMessage.success('模板创建成功')
    createDialogVisible.value = false
    await fetchAgentTemplates()
    await fetchWorkflowTemplates()
  } catch (error) {
    console.error('创建模板失败:', error)
    ElMessage.error('创建模板失败')
  }
}

async function handleExport() {
  if (!detailTemplate.value || !detailType.value) return

  try {
    const exportData = await api.exportTemplate(detailType.value, detailTemplate.value.id)
    const jsonStr = JSON.stringify(exportData, null, 2)

    const blob = new Blob([jsonStr], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${exportData.name}_template.json`
    a.click()
    URL.revokeObjectURL(url)

    ElMessage.success('模板已导出')
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败')
  }
}

async function handleShare() {
  if (!detailTemplate.value || !detailType.value) return

  try {
    const shareInfo = await api.shareTemplate(detailType.value, detailTemplate.value.id)
    shareLink.value = `${window.location.origin}/marketplace?code=${shareInfo.share_code}`
    shareDialogVisible.value = true
  } catch (error) {
    console.error('生成分享链接失败:', error)
    ElMessage.error('生成分享链接失败')
  }
}

function copyShareLink() {
  navigator.clipboard.writeText(shareLink.value)
  ElMessage.success('已复制到剪贴板')
}

function handleImport() {
  importJson.value = ''
  importDialogVisible.value = true
}

async function confirmImport() {
  if (!importJson.value.trim()) {
    ElMessage.warning('请输入模板 JSON')
    return
  }

  try {
    const result = await api.importTemplate(importJson.value)
    if (result.success) {
      ElMessage.success('模板导入成功')
      importDialogVisible.value = false
      await fetchAgentTemplates()
      await fetchWorkflowTemplates()
    } else {
      ElMessage.error(result.message || '导入失败')
    }
  } catch (error) {
    console.error('导入失败:', error)
    ElMessage.error('导入失败')
  }
}

function submitRating() {
  if (!ratingTemplate.value || !detailType.value) return

  api.rateTemplate(detailType.value, ratingTemplate.value.id, {
    rating: ratingValue.value,
    comment: ratingComment.value || undefined,
  }).then(() => {
    ElMessage.success('评分成功')
    ratingDialogVisible.value = false
    if (detailType.value === 'agent') {
      fetchAgentTemplates()
    } else {
      fetchWorkflowTemplates()
    }
  }).catch(() => {
    ElMessage.error('评分失败')
  })
}

watch(activeTab, () => {
  currentPage.value = 1
  if (activeTab.value === 'agents' && agentTemplates.value.length === 0) {
    fetchAgentTemplates()
  } else if (activeTab.value === 'workflows' && workflowTemplates.value.length === 0) {
    fetchWorkflowTemplates()
  }
})

watch([searchQuery, selectedTags], () => {
  currentPage.value = 1
  if (activeTab.value === 'agents') {
    fetchAgentTemplates()
  } else {
    fetchWorkflowTemplates()
  }
})

onMounted(() => {
  fetchAgentTemplates()
  fetchWorkflowTemplates()
})
</script>

<style scoped>
.marketplace-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #e4e7ed;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.marketplace-tabs {
  padding: 0 20px;
}

.marketplace-tabs :deep(.el-tabs__header) {
  margin-bottom: 0;
}

.tab-label {
  display: flex;
  align-items: center;
  gap: 6px;
}

.search-bar {
  display: flex;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid #f0f0f0;
}

.search-bar :deep(.el-input) {
  flex: 1;
  max-width: 300px;
}

.template-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.template-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  cursor: pointer;
  transition: all 0.2s;
}

.template-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.15);
}

.template-card.builtin {
  border-left: 3px solid #67c23a;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 8px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.template-name {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.card-rating {
  display: flex;
  align-items: center;
  gap: 4px;
}

.rating-count {
  font-size: 12px;
  color: #909399;
}

.card-description {
  font-size: 13px;
  color: #606266;
  margin-bottom: 12px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}

.card-agents-preview {
  margin-bottom: 12px;
}

.agent-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.agent-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  background: #f0f2f5;
  border-radius: 4px;
  font-size: 12px;
  color: #606266;
}

.more-agents {
  font-size: 12px;
  color: #909399;
}

.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.use-count {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #909399;
}

.pagination {
  padding: 12px 20px;
  justify-content: center;
}

.template-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail-section {
  margin-top: 8px;
}

.detail-section h4 {
  margin: 0 0 8px 0;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.detail-section p {
  margin: 0;
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}

.agent-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.agent-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 4px;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.share-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.share-hint {
  font-size: 12px;
  color: #909399;
  margin: 0;
}

.rating-form {
  text-align: center;
}

.rating-form p {
  margin-bottom: 12px;
  font-size: 14px;
}
</style>
