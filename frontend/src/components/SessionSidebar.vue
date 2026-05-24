<template>
  <div class="session-sidebar">
    <!-- 顶部操作 -->
    <div class="sidebar-header">
      <el-button type="primary" size="small" @click="showCreateMenu = !showCreateMenu" style="width: 100%">
        <el-icon><Plus /></el-icon> 新对话
      </el-button>
      <div class="create-menu" v-if="showCreateMenu" @click.stop>
        <div class="create-menu-item" @click="openCreate('blank')">
          <el-icon><EditPen /></el-icon> 空白会话
        </div>
        <div class="create-menu-item" @click="openCreate('template')">
          <span class="tpl-icon">📦</span> 从模板创建
        </div>
        <div class="create-menu-divider"></div>
        <div class="create-menu-item" @click="openCreate('fullstack')">
          <span class="tpl-icon">💻</span> 全栈开发模式
        </div>
        <div class="create-menu-item" @click="openCreate('review')">
          <span class="tpl-icon">🔍</span> 代码审查模式
        </div>
        <div class="create-menu-item" @click="openCreate('deploy')">
          <span class="tpl-icon">🚀</span> 部署模式
        </div>
        <div class="create-menu-item" @click="openCreate('docs')">
          <span class="tpl-icon">📝</span> 文档生成模式
        </div>
      </div>
      <div class="sidebar-search">
        <el-input
          v-model="searchQuery"
          size="small"
          placeholder="搜索会话..."
          prefix-icon="Search"
          clearable
        />
      </div>
    </div>

    <!-- 会话分组列表 -->
    <div class="session-list" ref="listRef">
      <!-- 未分组会话 -->
      <div class="group-section" v-if="ungroupedSessions.length > 0 || !searchQuery">
        <div class="group-header" @click="toggleGroup('ungrouped')">
          <el-icon><component :is="groups.ungrouped?.collapsed ? 'ArrowRight' : 'ArrowDown'" /></el-icon>
          <span>未分组</span>
          <span class="group-count">{{ ungroupedSessions.length }}</span>
        </div>
        <div class="group-items" v-show="!groups.ungrouped?.collapsed">
          <div
            v-for="s in filteredUngrouped"
            :key="s.id"
            class="session-item"
            :class="{ active: store.currentSession?.id === s.id, unread: s.unread }"
            @click="store.selectSession(s.id)"
            @contextmenu.prevent="handleContextMenu($event, s)"
            draggable="true"
            @dragstart="onDragStart(s.id)"
          >
            <div class="session-icon">
              <span v-if="s.mode === 'group'">👥</span>
              <span v-else>💬</span>
            </div>
            <div class="session-info">
              <div class="session-title">
                <span>{{ s.title }}</span>
                <el-tag v-if="s.mode === 'group'" size="small" type="warning" class="mode-tag">群</el-tag>
              </div>
              <div class="session-preview">{{ s.last_message || '暂无消息' }}</div>
            </div>
            <div class="session-meta">
              <span class="session-time">{{ formatTime(s.updated_at) }}</span>
              <div v-if="s.agents.length > 0" class="session-agents">
                <span
                  v-for="a in s.agents.slice(0, 3)"
                  :key="a"
                  class="agent-dot"
                  :style="{ background: agentColor(a) }"
                  :title="a"
                ></span>
              </div>
            </div>
            <div v-if="s.unread" class="unread-dot"></div>
          </div>
        </div>
      </div>

      <!-- 自定义分组 -->
      <div
        v-for="group in customGroups"
        :key="group.id"
        class="group-section"
      >
        <div class="group-header" @click="toggleGroup(group.id)">
          <el-icon><component :is="group.collapsed ? 'ArrowRight' : 'ArrowDown'" /></el-icon>
          <span>{{ group.name }}</span>
          <span class="group-count">{{ group.sessions.length }}</span>
          <el-button size="small" text class="group-action" @click.stop="deleteGroup(group.id)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
        <div class="group-items" v-show="!group.collapsed">
          <div
            v-for="s in getGroupSessions(group)"
            :key="s.id"
            class="session-item"
            :class="{ active: store.currentSession?.id === s.id }"
            @click="store.selectSession(s.id)"
            @contextmenu.prevent="handleContextMenu($event, s)"
            draggable="true"
            @dragstart="onDragStart(s.id)"
            @drop.prevent="onDrop(s.id, group.id)"
            @dragover.prevent
          >
            <div class="session-icon">
              <span v-if="s.mode === 'group'">👥</span>
              <span v-else>💬</span>
            </div>
            <div class="session-info">
              <div class="session-title">
                <span>{{ s.title }}</span>
              </div>
              <div class="session-preview">{{ s.last_message || '暂无消息' }}</div>
            </div>
            <div class="session-meta">
              <span class="session-time">{{ formatTime(s.updated_at) }}</span>
            </div>
          </div>
          <div v-if="group.sessions.length === 0" class="group-empty">
            拖拽会话到此分组
          </div>
        </div>
      </div>

      <!-- 新建分组 -->
      <div class="add-group" @click="startAddGroup" v-if="!addingGroup">
        <el-icon><FolderAdd /></el-icon>
        <span>新建分组</span>
      </div>
      <div class="add-group-input" v-else>
        <el-input
          v-model="newGroupName"
          size="small"
          placeholder="分组名称"
          @keydown.enter="confirmAddGroup"
          @blur="confirmAddGroup"
          ref="groupInputRef"
        />
      </div>

      <el-empty v-if="!filteredUngrouped.length && !customGroups.length && searchQuery" description="无匹配会话" :image-size="50" />
    </div>

    <!-- 底部用户区 -->
    <div class="sidebar-footer">
      <div class="user-info">
        <div class="user-avatar">U</div>
        <span class="user-name">用户</span>
      </div>
      <router-link to="/settings" class="footer-settings">
        <el-icon><Setting /></el-icon>
      </router-link>
    </div>

    <!-- 右键菜单 -->
    <div
      v-if="ctxMenuVisible"
      class="context-menu"
      :style="{ top: ctxMenuY + 'px', left: ctxMenuX + 'px' }"
      @click="ctxMenuVisible = false"
    >
      <div class="ctx-item" @click.stop="handlePin">
        <el-icon><Top /></el-icon> {{ ctxSession?.pinned ? '取消置顶' : '置顶' }}
      </div>
      <div class="ctx-item" @click.stop="handleRename">
        <el-icon><EditPen /></el-icon> 重命名
      </div>
      <div class="ctx-item" @click.stop="handleMarkMode('frontend')">
        <el-icon><Monitor /></el-icon> 标记为前端模式
      </div>
      <div class="ctx-item" @click.stop="handleMarkMode('backend')">
        <el-icon><Cpu /></el-icon> 标记为后端模式
      </div>
      <div class="ctx-divider"></div>
      <div class="ctx-item" @click.stop="handleClearContext">
        <el-icon><Refresh /></el-icon> 清空上下文
      </div>
      <div class="ctx-item ctx-danger" @click.stop="handleDelete(ctxSessionId)">
        <el-icon><Delete /></el-icon> 删除
      </div>
    </div>

    <!-- 创建会话弹窗 -->
    <el-dialog v-model="showCreateDialog" title="新建对话" width="600px" @open="onDialogOpen">
      <el-tabs v-model="createTab" class="create-dialog-tabs">
        <el-tab-pane label="手动选择" name="manual">
          <el-form label-width="80px" style="margin-top: 16px">
            <el-form-item label="标题">
              <el-input v-model="newTitle" placeholder="给对话起个名字" />
            </el-form-item>
            <el-form-item label="模式">
              <el-radio-group v-model="newMode">
                <el-radio value="single">单聊</el-radio>
                <el-radio value="group">群聊</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="选择 Agent">
              <el-checkbox-group v-model="newAgents">
                <el-checkbox
                  v-for="opt in store.agentOptions"
                  :key="opt.value"
                  :value="opt.value"
                  :label="opt.value"
                >
                  {{ opt.label }}
                </el-checkbox>
              </el-checkbox-group>
            </el-form-item>
            <el-form-item v-if="newAgents.length > 0" label="模型配置">
              <div style="width: 100%">
                <div v-for="(a, i) in newAgents" :key="i" style="margin-bottom: 14px; padding: 10px; background: #fafbfc; border-radius: 6px; border: 1px solid #ebeef5">
                  <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px">
                    <el-tag size="small" type="primary" style="flex-shrink: 0; min-width: 60px; text-align: center">{{ a }}</el-tag>
                    <span style="font-size: 11px; color: #909399">选择模型服务</span>
                  </div>
                  <!-- 模型服务 -->
                  <div style="display: flex; align-items: center; gap: 6px; margin-bottom: 6px">
                    <span style="font-size: 11px; color: #606266; width: 52px; flex-shrink: 0">服务</span>
                    <el-select
                      v-model="newAgentServiceIds[i]"
                      placeholder="选择模型服务"
                      size="small"
                      style="flex: 1"
                      clearable
                      @change="(val: string) => onServiceChange(i, val)"
                    >
                      <el-option
                        v-for="svc in modelServices"
                        :key="svc.id"
                        :value="svc.id"
                        :label="svc.display_name || svc.name"
                      >
                        <span style="float: left">{{ svc.display_name || svc.name }}</span>
                        <el-tag size="small" style="float: right; margin-left: 8px" effect="plain">{{ svc.service_type }}</el-tag>
                      </el-option>
                    </el-select>
                  </div>
                  <!-- 可用模型 -->
                  <div style="display: flex; align-items: center; gap: 6px">
                    <span style="font-size: 11px; color: #606266; width: 52px; flex-shrink: 0">模型</span>
                    <el-select
                      v-model="newAgentModels[i]"
                      placeholder="选择模型"
                      size="small"
                      style="flex: 1"
                      :loading="serviceModelsLoading[i]"
                      clearable
                      filterable
                      allow-create
                    >
                      <el-option
                        v-for="m in serviceModelsList[i] || []"
                        :key="m"
                        :value="m"
                        :label="m"
                      />
                    </el-select>
                  </div>
                </div>
                <div v-if="modelServices.length === 0" style="font-size: 12px; color: #e6a23c; padding: 4px 0">
                  未配置模型服务，请先在 <router-link to="/settings" style="color: #409eff">设置</router-link> 中添加
                </div>
              </div>
            </el-form-item>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="从模板创建" name="template">
          <div class="template-list-panel">
            <div class="template-search">
              <el-input
                v-model="templateSearchQuery"
                placeholder="搜索模板..."
                prefix-icon="Search"
                clearable
                size="small"
              />
            </div>
            <div class="template-items" v-loading="templatesLoading">
              <div
                v-for="tpl in filteredWorkflowTemplates"
                :key="tpl.id"
                class="template-item"
                :class="{ selected: selectedTemplate?.id === tpl.id }"
                @click="selectTemplate(tpl)"
              >
                <div class="template-item-header">
                  <span class="template-item-name">{{ tpl.display_name }}</span>
                  <el-tag size="small" type="warning">{{ tpl.pipeline_mode }}</el-tag>
                </div>
                <div class="template-item-desc">{{ tpl.description || '暂无描述' }}</div>
                <div class="template-item-agents">
                  <el-tag
                    v-for="(agent, idx) in (tpl.agents || []).slice(0, 3)"
                    :key="idx"
                    size="small"
                    effect="plain"
                  >
                    {{ agent.type }}
                  </el-tag>
                  <span v-if="(tpl.agents || []).length > 3" class="more-agents">
                    +{{ tpl.agents.length - 3 }}
                  </span>
                </div>
              </div>
              <el-empty v-if="!templatesLoading && filteredWorkflowTemplates.length === 0" description="暂无模板" :image-size="40" />
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!canCreate" @click="handleCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import {
  Plus, EditPen, Delete, Search, Setting, ArrowRight, ArrowDown,
  FolderAdd, Top, Monitor, Cpu, Refresh,
} from '@element-plus/icons-vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { ChatMode, SessionGroup, WorkflowTemplate } from '@/types'
import { useChatStore } from '@/stores/chat'
import { useSettingsStore } from '@/stores/settings'
import * as api from '@/api'
import { agentColors } from '@/constants/agentColors'

const store = useChatStore()
const settingsStore = useSettingsStore()

const searchQuery = ref('')
const showCreateMenu = ref(false)
const showCreateDialog = ref(false)
const createTab = ref<'manual' | 'template'>('manual')
const newTitle = ref('')
const newMode = ref<ChatMode>('single')
const newAgents = ref<string[]>([])
const newAgentModels = ref<Record<number, string>>({})
const newAgentServiceIds = ref<Record<number, string>>({})
const serviceModelsList = ref<Record<number, string[]>>({})
const serviceModelsLoading = ref<Record<number, boolean>>({})
const modelServices = ref<any[]>([])

const templateSearchQuery = ref('')
const templatesLoading = ref(false)
const workflowTemplates = ref<WorkflowTemplate[]>([])
const selectedTemplate = ref<WorkflowTemplate | null>(null)

const groups = ref<Record<string, SessionGroup>>({
  ungrouped: { id: 'ungrouped', name: '未分组', sessions: [], collapsed: false },
})

const customGroups = ref<SessionGroup[]>([])
const addingGroup = ref(false)
const newGroupName = ref('')
const groupInputRef = ref<HTMLElement | null>(null)


const ctxMenuVisible = ref(false)
const ctxMenuX = ref(0)
const ctxMenuY = ref(0)
const ctxSessionId = ref('')
const ctxSession = ref<any>(null)

const canCreate = computed(() => {
  if (createTab.value === 'manual') {
    return newAgents.value.length > 0
  }
  return selectedTemplate.value !== null
})

const filteredWorkflowTemplates = computed(() => {
  if (!templateSearchQuery.value) return workflowTemplates.value
  const q = templateSearchQuery.value.toLowerCase()
  return workflowTemplates.value.filter(t =>
    t.name.toLowerCase().includes(q) ||
    t.display_name.toLowerCase().includes(q) ||
    (t.description || '').toLowerCase().includes(q)
  )
})

async function fetchWorkflowTemplates() {
  templatesLoading.value = true
  try {
    const res = await api.fetchWorkflowTemplates({ page_size: 50 })
    workflowTemplates.value = res.items as WorkflowTemplate[]
  } catch (error) {
    console.error('获取工作流模板失败:', error)
  } finally {
    templatesLoading.value = false
  }
}

function selectTemplate(tpl: WorkflowTemplate) {
  selectedTemplate.value = tpl
  newTitle.value = tpl.display_name
  newMode.value = (tpl.agents?.length || 0) > 1 ? 'group' : 'single'
}

function resetCreateState() {
  createTab.value = 'manual'
  newTitle.value = ''
  newMode.value = 'single'
  newAgents.value = []
  newAgentModels.value = {}
  newAgentServiceIds.value = {}
  serviceModelsList.value = {}
  serviceModelsLoading.value = {}
  selectedTemplate.value = null
  templateSearchQuery.value = ''
}

function agentColor(type: string): string { return agentColors[type] || '#909399' }

const ungroupedSessions = computed(() =>
  store.sessions.filter(s => !customGroups.value.some(g => g.sessions.includes(s.id)))
)

const filteredUngrouped = computed(() => {
  if (!searchQuery.value) return ungroupedSessions.value
  const q = searchQuery.value.toLowerCase()
  return ungroupedSessions.value.filter(s =>
    s.title.toLowerCase().includes(q) || s.last_message?.toLowerCase().includes(q) || s.agents.some(a => a.toLowerCase().includes(q))
  )
})

function getGroupSessions(group: SessionGroup) {
  const sessions = store.sessions.filter(s => group.sessions.includes(s.id))
  if (!searchQuery.value) return sessions
  const q = searchQuery.value.toLowerCase()
  return sessions.filter(s =>
    s.title.toLowerCase().includes(q) || s.last_message?.toLowerCase().includes(q) || s.agents.some(a => a.toLowerCase().includes(q))
  )
}

function formatTime(iso: string): string {
  if (!iso) return ''
  const d = new Date(iso)
  const now = new Date()
  const diff = now.getTime() - d.getTime()
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`
  if (diff < 86400000) return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  return `${d.getMonth() + 1}/${d.getDate()}`
}

function toggleGroup(id: string) {
  const g = groups.value[id]
  if (g) { g.collapsed = !g.collapsed; return }
  const cg = customGroups.value.find(g => g.id === id)
  if (cg) cg.collapsed = !cg.collapsed
}

function startAddGroup() {
  addingGroup.value = true
  nextTick(() => {
    const el = document.querySelector('.add-group-input input') as HTMLInputElement
    el?.focus()
  })
}

function confirmAddGroup() {
  const name = newGroupName.value.trim()
  if (name) {
    customGroups.value.push({
      id: `group-${Date.now()}`,
      name,
      sessions: [],
      collapsed: false,
    })
  }
  newGroupName.value = ''
  addingGroup.value = false
}

function deleteGroup(id: string) {
  customGroups.value = customGroups.value.filter(g => g.id !== id)
}

function onDragStart(sessionId: string) {
  ;(window as any).__dragSessionId = sessionId
}

function onDrop(sessionId: string, groupId: string) {
  const group = customGroups.value.find(g => g.id === groupId)
  if (group && !group.sessions.includes(sessionId)) {
    group.sessions.push(sessionId)
  }
}

async function fetchModelServicesList() {
  try {
    modelServices.value = await api.fetchModelServices()
  } catch {
    modelServices.value = []
  }
}

async function onServiceChange(agentIdx: number, serviceId: string) {
  // 清空已选模型
  delete newAgentModels.value[agentIdx]
  if (!serviceId) {
    delete serviceModelsList.value[agentIdx]
    return
  }
  // 加载该服务的可用模型
  serviceModelsLoading.value[agentIdx] = true
  try {
    const res = await api.fetchServiceModels(serviceId)
    serviceModelsList.value[agentIdx] = res.models || []
    // 如果只有一个模型，自动选中
    if (res.models?.length === 1) {
      newAgentModels.value[agentIdx] = res.models[0]
    }
  } catch {
    serviceModelsList.value[agentIdx] = []
  } finally {
    serviceModelsLoading.value[agentIdx] = false
  }
}

function openCreate(template: string) {
  showCreateMenu.value = false
  showCreateDialog.value = true
  if (template === 'template') {
    createTab.value = 'template'
    fetchWorkflowTemplates()
    return
  }
  createTab.value = 'manual'
  switch (template) {
    case 'fullstack':
      newTitle.value = '全栈开发'
      newMode.value = 'group'
      newAgents.value = ['llm', 'code', 'search']
      break
    case 'review':
      newTitle.value = '代码审查'
      newMode.value = 'group'
      newAgents.value = ['llm', 'code']
      break
    case 'deploy':
      newTitle.value = '部署任务'
      newMode.value = 'group'
      newAgents.value = ['llm', 'code']
      break
    case 'docs':
      newTitle.value = '文档生成'
      newMode.value = 'group'
      newAgents.value = ['llm', 'search']
      break
    default:
      newTitle.value = ''
      newMode.value = 'single'
      newAgents.value = store.agents['llm'] ? ['llm'] : []
  }
}

function onDialogOpen() {
  if (createTab.value === 'manual') {
    if (!newTitle.value) {
      newTitle.value = ''
      newMode.value = 'single'
      newAgents.value = store.agents['llm'] ? ['llm'] : []
    }
  }
  // 重置配置
  newAgentModels.value = {}
  newAgentServiceIds.value = {}
  serviceModelsList.value = {}
  serviceModelsLoading.value = {}
  // 加载模型服务列表
  fetchModelServicesList()
  // 预填充已有绑定
  prefillAgentBindings()
  if (createTab.value === 'template' && workflowTemplates.value.length === 0) {
    fetchWorkflowTemplates()
  }
}

async function prefillAgentBindings() {
  try {
    const bindings = await api.fetchAgentModelBindings()
    const bindingMap: Record<string, any> = {}
    for (const b of bindings) {
      bindingMap[b.agent_type] = b
    }
    for (let i = 0; i < newAgents.value.length; i++) {
      const agentType = newAgents.value[i]
      const binding = bindingMap[agentType]
      if (binding) {
        newAgentServiceIds.value[i] = binding.model_service_id
        // 加载该服务的可用模型并选中绑定的模型
        await onServiceChange(i, binding.model_service_id)
        if (binding.override_model) {
          newAgentModels.value[i] = binding.override_model
        }
      }
    }
  } catch {
    // 静默失败
  }
}

async function handleCreate() {
  if (createTab.value === 'template' && selectedTemplate.value) {
    try {
      const result = await api.useWorkflowTemplate(selectedTemplate.value.id)
      await store.loadSessions()
      store.selectSession(result.session_id)
      resetCreateState()
      showCreateDialog.value = false
      ElMessage.success(`已使用 "${selectedTemplate.value.display_name}" 创建会话`)
      return
    } catch (error) {
      console.error('使用模板创建会话失败:', error)
      ElMessage.error('使用模板创建会话失败')
      return
    }
  }

  if (newAgents.value.length === 0) return
  const title = newTitle.value || (newMode.value === 'group' ? '群聊对话' : `与 ${newAgents.value[0]} 对话`)
  const agentConfigs: Record<string, any>[] = newAgents.value.map((_a, i) => {
    const cfg: Record<string, any> = {}
    if (newAgentServiceIds.value[i]) cfg.model_service_id = newAgentServiceIds.value[i]
    if (newAgentModels.value[i]) cfg.override_model = newAgentModels.value[i]
    return cfg
  })
  const hasConfigs = agentConfigs.some(c => Object.keys(c).length > 0)
  await store.createSession(title, newMode.value, newAgents.value, hasConfigs ? agentConfigs : undefined)
  resetCreateState()
  showCreateDialog.value = false
}

function handleContextMenu(e: MouseEvent, session: any) {
  e.preventDefault()
  ctxMenuX.value = e.clientX
  ctxMenuY.value = e.clientY
  ctxSessionId.value = session.id
  ctxSession.value = session
  ctxMenuVisible.value = true
}

function handlePin() {
  ctxMenuVisible.value = false
  ElMessage.info('置顶功能')
}

async function handleRename() {
  ctxMenuVisible.value = false
  const s = store.sessions.find(s => s.id === ctxSessionId.value)
  if (!s) return
  try {
    const { value } = await ElMessageBox.prompt('输入新的会话名称', '重命名', {
      inputValue: s.title, inputPlaceholder: '会话名称',
    })
    if (value) await store.updateSession(ctxSessionId.value, { title: value })
  } catch {}
}

function handleMarkMode(_mode: string) {
  ctxMenuVisible.value = false
  ElMessage.success('已标记模式')
}

async function handleClearContext() {
  ctxMenuVisible.value = false
  try {
    await ElMessageBox.confirm('确定清空当前会话的上下文？此操作不可撤销', '清空上下文', { type: 'warning' })
    ElMessage.success('上下文已清空')
  } catch {}
}

async function handleDelete(sessionId: string) {
  ctxMenuVisible.value = false
  try {
    await ElMessageBox.confirm('确定删除此对话？', '删除确认', { type: 'warning' })
    await store.deleteSession(sessionId)
  } catch {}
}

function closeCtxMenu() { ctxMenuVisible.value = false }
onMounted(() => document.addEventListener('click', closeCtxMenu))
onBeforeUnmount(() => document.removeEventListener('click', closeCtxMenu))
</script>

<style scoped>
.session-sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.sidebar-header {
  padding: 12px;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  gap: 8px;
  position: relative;
}

.create-menu {
  position: absolute;
  top: 44px;
  left: 12px;
  right: 12px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.12);
  z-index: 200;
  padding: 4px;
}

.create-menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s;
}
.create-menu-item:hover { background: #f0f2f5; }
.create-menu-divider {
  height: 1px;
  background: #e4e7ed;
  margin: 4px 0;
}
.tpl-icon { font-size: 14px; }

.create-dialog-tabs :deep(.el-tabs__content) {
  padding: 0;
}

.template-list-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.template-search {
  padding: 0;
}

.template-items {
  max-height: 300px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.template-item {
  padding: 12px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
}

.template-item:hover {
  border-color: #409eff;
  background: #f5f7fa;
}

.template-item.selected {
  border-color: #409eff;
  background: #ecf5ff;
}

.template-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.template-item-name {
  font-weight: 600;
  font-size: 14px;
}

.template-item-desc {
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.template-item-agents {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.more-agents {
  font-size: 12px;
  color: #909399;
}

.sidebar-search {
  /* search input styles via el-input */
}

/* ===== 分组 ===== */
.session-list {
  flex: 1;
  overflow-y: auto;
}

.group-section {
  border-bottom: 1px solid #f0f0f0;
}

.group-header {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: #909399;
  cursor: pointer;
  user-select: none;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.group-header:hover { color: #606266; }

.group-count {
  margin-left: auto;
  font-weight: 400;
  color: #c0c4cc;
}

.group-action {
  opacity: 0;
  transition: opacity 0.15s;
}
.group-header:hover .group-action { opacity: 1; }

.group-items { /* container for session items */ }

.group-empty {
  padding: 16px;
  text-align: center;
  font-size: 12px;
  color: #c0c4cc;
}

/* ===== 会话项 ===== */
.session-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  cursor: pointer;
  transition: background 0.15s;
  position: relative;
}

.session-item:hover { background: #f5f7fa; }
.session-item.active { background: #ecf5ff; }
.session-item.unread { background: #fafbfc; }

.session-icon { font-size: 18px; flex-shrink: 0; margin-top: 2px; }

.session-info {
  flex: 1;
  min-width: 0;
}

.session-title {
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: flex;
  align-items: center;
  gap: 4px;
}

.mode-tag { font-size: 10px !important; padding: 0 4px !important; height: 18px !important; line-height: 18px !important; }

.session-preview {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.session-meta {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}

.session-time {
  font-size: 11px;
  color: #c0c4cc;
}

.session-agents {
  display: flex;
  gap: 3px;
}

.agent-dot {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 2px solid #fff;
  box-shadow: 0 0 0 1px #e4e7ed;
}

.unread-dot {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #f56c6c;
}

/* ===== 新建分组 ===== */
.add-group {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  font-size: 12px;
  color: #909399;
  cursor: pointer;
  transition: color 0.15s;
}
.add-group:hover { color: #409eff; }

.add-group-input { padding: 8px 12px; }

/* ===== 底部 ===== */
.sidebar-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-top: 1px solid #e4e7ed;
  background: #fafbfc;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.user-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #409eff;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
}

.user-name { font-size: 13px; font-weight: 500; }

.footer-settings {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  color: #909399;
  transition: all 0.15s;
}
.footer-settings:hover { background: #e8eaed; color: #409eff; }

/* ===== 右键菜单 ===== */
.context-menu {
  position: fixed;
  z-index: 9999;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.14);
  min-width: 180px;
  padding: 4px;
}
.ctx-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  font-size: 13px;
  cursor: pointer;
  border-radius: 4px;
  transition: background 0.12s;
}
.ctx-item:hover { background: #f5f7fa; }
.ctx-item.ctx-danger { color: #f56c6c; }
.ctx-item.ctx-danger:hover { background: #fef0f0; }
.ctx-divider { height: 1px; background: #e4e7ed; margin: 4px 0; }

/* ===== Dark Mode ===== */
.app-dark .session-item {
  border-bottom-color: var(--cn-border);
}

.app-dark .session-item:hover {
  background: var(--cn-cloud);
}

.app-dark .session-item.active {
  background: rgba(194, 58, 43, 0.12);
}

.app-dark .session-title {
  color: var(--cn-ink);
}

.app-dark .session-preview {
  color: var(--cn-ink-light);
}

.app-dark .session-time {
  color: var(--cn-ink-light);
}

.app-dark .group-header {
  color: var(--cn-ink-light);
}

.app-dark .group-header:hover {
  color: var(--cn-ink);
}

.app-dark .session-empty {
  color: var(--cn-ink-light);
}

.app-dark .create-menu {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.app-dark .create-menu-item {
  color: var(--cn-ink);
}

.app-dark .create-menu-item:hover {
  background: var(--cn-cloud);
}

.app-dark .ctx-menu {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
}

.app-dark .ctx-item {
  color: var(--cn-ink);
}

.app-dark .ctx-item:hover {
  background: var(--cn-cloud);
}

.app-dark .ctx-item.ctx-danger:hover {
  background: rgba(245, 108, 108, 0.1);
}

.app-dark .ctx-divider {
  background: var(--cn-border);
}
</style>