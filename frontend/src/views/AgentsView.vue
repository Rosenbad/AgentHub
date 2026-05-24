<template>
  <div class="agents-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <h3>Agent 管理</h3>
      <div class="header-actions">
        <el-tag type="info" size="small">{{ totalInternal + totalExternal }} 个已注册</el-tag>
        <el-button type="primary" size="small" @click="addDialogVisible = true">
          <el-icon><Plus /></el-icon>
          添加 Agent
        </el-button>
      </div>
    </div>

    <!-- 左右两栏布局 -->
    <div class="agents-layout">
      <!-- 左侧导航栏 -->
      <AgentSidebar
        v-model:collapsed="sidebarCollapsed"
        v-model:search-query="searchQuery"
        :internal-agents="internalAgents"
        :external-agents="externalAgents"
        :agent-stats="agentStats"
        :active-category="activeCategory"
        @scroll-to="scrollToCategory"
      />

      <!-- 右侧内容区 -->
      <div class="agents-content" ref="contentRef">
        <!-- Agent 分组 -->
        <div v-if="Object.keys(filteredGroups).length === 0 && !loading" class="empty-state">
          <el-empty description="没有匹配的 Agent" :image-size="80" />
        </div>

        <template v-for="(group, key) in filteredGroups" :key="key">
          <AgentGroup
            :category="group.category"
            :total-count="Object.keys(group.internal).length + group.external.length"
            :internal-count="Object.keys(group.internal).length"
            :external-count="group.external.length"
            :collapsed="collapsedGroups.has(key)"
            @toggle="toggleGroup(key)"
          >
            <template #internal>
              <InternalAgentCard
                v-for="(desc, type) in group.internal"
                :key="type"
                :type="type"
                :description="desc"
                :color="getAgentColor(type)"
                :icon="getAgentIcon(type)"
                :stat="getAgentStat(type)"
                @playground="openPlayground(type)"
                @detail="showInternalDetail(type)"
                @action="(cmd) => handleInternalAction(cmd, type)"
              />
            </template>
            <template #external>
              <ExternalAgentCard
                v-for="agent in group.external"
                :key="agent.id"
                :agent="agent"
                @test="testExternal(agent.id)"
                @detail="showExternalDetail(agent)"
                @action="(cmd) => handleExternalAction(cmd, agent)"
              />
            </template>
          </AgentGroup>
        </template>
      </div>
    </div>

    <!-- 详情弹窗 -->
    <AgentDetailDialog
      v-model:visible="detailVisible"
      :agent-type="detailAgentType"
      :is-internal="detailIsInternal"
      :is-external="detailIsExternal"
      :internal-data="detailInternalData"
      :external-data="detailExternalData"
      :loading="detailLoading"
      :color="detailIsInternal ? getAgentColor(detailAgentType) : '#6366f1'"
      :model-services="modelServices"
      :agent-binding="getAgentBinding(detailAgentType)"
      @playground="openPlayground(detailAgentType)"
      @test="detailExternalData && testExternal(detailExternalData.id)"
      @edit="detailExternalData && openEditExternal(detailExternalData)"
      @delete="detailExternalData && deleteExternal(detailExternalData)"
      @binding-updated="loadModelServices"
    />

    <!-- Playground -->
    <AgentPlayground
      v-model:visible="playgroundVisible"
      :agent-type="playgroundAgentType"
      @close="playgroundAgentType = ''"
    />

    <!-- 添加/编辑 Agent 弹窗 -->
    <AddAgentDialog
      v-model:visible="addDialogVisible"
      :edit-agent="editingExternalAgent"
      @created="refresh"
      @updated="refresh"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { agentColors } from '@/constants/agentColors'
import { AGENT_ICON_MAP } from '@/constants/agentCategories'
import { useAgents } from '@/composables/useAgents'
import AgentSidebar from '@/components/agents/AgentSidebar.vue'
import AgentGroup from '@/components/agents/AgentGroup.vue'
import InternalAgentCard from '@/components/agents/InternalAgentCard.vue'
import ExternalAgentCard from '@/components/agents/ExternalAgentCard.vue'
import AgentDetailDialog from '@/components/agents/AgentDetailDialog.vue'
import AddAgentDialog from '@/components/agents/AddAgentDialog.vue'
import AgentPlayground from '@/components/AgentPlayground.vue'
import * as api from '@/api'
import type { ExternalAgent, AgentDetailEnhanced, AgentModelBinding, ModelService } from '@/types'
import {
  Monitor, ChatLineSquare, Search, FolderOpened, Cpu, Connection,
  EditPen, Promotion, DataLine, Printer, VideoCamera, SetUp,
  Calendar, TrendCharts, Picture, Coffee, View, Upload,
} from '@element-plus/icons-vue'

const {
  internalAgents, externalAgents, agentStats, modelServices, agentBindings,
  loading, searchQuery, categoryFilter, typeFilter, sortBy, collapsedGroups,
  totalInternal, totalExternal,
  filteredGroups,
  loadAll, refresh, toggleGroup, loadCollapsedState,
  getAgentStat, getAgentBinding,
} = useAgents()

// ===== Sidebar =====
const sidebarCollapsed = ref(false)
const contentRef = ref<HTMLElement | null>(null)
const activeCategory = ref('')

function scrollToCategory(key: string) {
  activeCategory.value = key
  categoryFilter.value = key
  // Scroll to the group element
  nextTick(() => {
    const el = contentRef.value?.querySelector(`[data-category="${key}"]`)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  })
}

// ===== Icon mapping =====
const ICON_COMPONENTS: Record<string, any> = {
  Monitor, ChatLineSquare, Search, FolderOpened, Cpu, Connection,
  EditPen, Promotion, DataLine, Printer, VideoCamera, SetUp,
  Calendar, TrendCharts, Picture, Coffee, View, Upload,
}

function getAgentColor(type: string): string {
  return agentColors[type] || '#409eff'
}

function getAgentIcon(type: string): any {
  const iconName = AGENT_ICON_MAP[type] || 'Monitor'
  return ICON_COMPONENTS[iconName] || Monitor
}

// ===== Model services =====
async function loadModelServices() {
  try {
    const [services, bindings] = await Promise.all([
      api.fetchModelServices(),
      api.fetchAgentModelBindings(),
    ])
    modelServices.value = services
    agentBindings.value = bindings
  } catch {
    // silent
  }
}

// ===== Detail dialog =====
const detailVisible = ref(false)
const detailAgentType = ref('')
const detailIsInternal = ref(false)
const detailIsExternal = ref(false)
const detailInternalData = ref<AgentDetailEnhanced | null>(null)
const detailExternalData = ref<ExternalAgent | null>(null)
const detailLoading = ref(false)

async function showInternalDetail(type: string) {
  detailAgentType.value = type
  detailIsInternal.value = true
  detailIsExternal.value = false
  detailExternalData.value = null
  detailVisible.value = true
  detailLoading.value = true
  detailInternalData.value = null
  try { detailInternalData.value = await api.fetchAgentDetail(type) }
  catch { ElMessage.error('获取 Agent 详情失败') }
  finally { detailLoading.value = false }
}

function showExternalDetail(agent: ExternalAgent) {
  detailAgentType.value = agent.name
  detailIsInternal.value = false
  detailIsExternal.value = true
  detailInternalData.value = null
  detailExternalData.value = agent
  detailVisible.value = true
  detailLoading.value = false
}

// ===== Playground =====
const playgroundVisible = ref(false)
const playgroundAgentType = ref('')

function openPlayground(type: string) {
  playgroundAgentType.value = type
  playgroundVisible.value = true
}

// ===== Internal agent actions =====
function handleInternalAction(command: string, type: string) {
  switch (command) {
    case 'template': ElMessage.info(`保存 "${type}" 为模板（功能开发中）`); break
    case 'versions': ElMessage.info(`查看 "${type}" 版本（功能开发中）`); break
    case 'export': ElMessage.info(`导出 "${type}" 配置（功能开发中）`); break
  }
}

// ===== External agent actions =====
const addDialogVisible = ref(false)
const editingExternalAgent = ref<ExternalAgent | null>(null)

function openEditExternal(agent: ExternalAgent) {
  editingExternalAgent.value = agent
  addDialogVisible.value = true
}

async function testExternal(id: string) {
  try {
    const result = await api.testExternalAgent(id)
    if (result.success) ElMessage.success(result.message || '连接测试成功')
    else ElMessage.warning(result.message || '连接测试失败')
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '测试失败')
  }
}

async function deleteExternal(agent: ExternalAgent) {
  try {
    await ElMessageBox.confirm(`确定删除外部 Agent "${agent.name}"？`, '确认删除', {
      confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning',
    })
    await api.deleteExternalAgent(agent.id)
    ElMessage.success('删除成功')
    detailVisible.value = false
    await refresh()
  } catch { /* cancelled */ }
}

function handleExternalAction(command: string, agent: ExternalAgent) {
  switch (command) {
    case 'edit': openEditExternal(agent); break
    case 'delete': deleteExternal(agent); break
  }
}

// ===== Init =====
onMounted(() => {
  loadCollapsedState()
  loadAll()
  loadModelServices()
})
</script>

<style scoped>
.agents-page {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--cn-paper, #f7f3ed);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px 12px;
  flex-shrink: 0;
  border-bottom: 1px solid #ebeef5;
}

.page-header h3 {
  margin: 0;
  font-size: 18px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.agents-layout {
  flex: 1;
  display: flex;
  min-height: 0;
  overflow: hidden;
}

.agents-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px 24px 24px;
  min-width: 0;
}

.empty-state {
  padding: 60px 0;
}

/* 深色模式 */
.app-dark .agents-page {
  background: var(--cn-paper) !important;
  color: var(--cn-ink) !important;
}

.app-dark .page-header {
  border-bottom-color: var(--cn-border) !important;
  background: var(--cn-paper-dark) !important;
}

.app-dark .page-header h3 {
  color: var(--cn-ink) !important;
}

.app-dark .agents-content {
  background: var(--cn-paper) !important;
}

.app-dark .empty-state {
  color: var(--cn-ink-light) !important;
}
</style>
