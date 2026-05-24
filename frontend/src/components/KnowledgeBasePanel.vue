<template>
  <div class="knowledge-base-panel">
    <div class="panel-header">
      <h4>项目知识库</h4>
      <el-tag size="small" type="info">{{ projectInfo ? projectInfo.project_name : '未扫描' }}</el-tag>
    </div>

    <el-tabs v-model="activeTab" class="knowledge-tabs">
      <el-tab-pane label="项目概览" name="overview">
        <div class="tab-content-wrapper">
          <ProjectInfoCard v-if="projectInfo" :project-info="projectInfo" />
          <div v-else class="empty-state">
            <el-empty description="请先扫描项目以获取知识库信息" :image-size="60" />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="知识列表" name="knowledge">
        <div class="tab-content-wrapper">
          <div class="knowledge-header">
            <el-select v-model="selectedCategory" placeholder="全部类别" size="small" clearable style="width: 140px">
              <el-option label="全部" value="" />
              <el-option label="技术栈" value="tech_stack" />
              <el-option label="架构" value="architecture" />
              <el-option label="编码规范" value="convention" />
              <el-option label="依赖" value="dependency" />
              <el-option label="CI/CD" value="ci_cd" />
              <el-option label="命令" value="command" />
            </el-select>
            <div class="knowledge-actions">
              <el-select v-if="modelServices.length > 0" v-model="selectedEmbeddingService" size="small" placeholder="嵌入服务" style="width: 130px">
                <el-option v-for="svc in modelServices" :key="svc.id" :label="svc.display_name" :value="svc.id" />
              </el-select>
              <el-button size="small" text type="primary" @click="handleGenerateEmbeddings" :loading="generatingEmbeddings">
                生成嵌入
              </el-button>
              <span class="knowledge-count">{{ filteredKnowledge.length }} 条知识</span>
            </div>
          </div>

          <div class="knowledge-list">
            <KnowledgeItemCard
              v-for="item in filteredKnowledge"
              :key="item.id"
              :item="item"
              @delete="handleDeleteKnowledge"
            />
          </div>

          <div v-if="filteredKnowledge.length === 0" class="empty-state">
            <el-empty description="暂无知识项" :image-size="60" />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="知识检索" name="search">
        <div class="tab-content-wrapper">
          <div class="search-box">
            <el-input
              v-model="searchQuery"
              placeholder="输入自然语言查询..."
              size="default"
              clearable
              @keyup.enter="handleSearch"
            >
              <template #append>
                <el-button :icon="Search" @click="handleSearch" />
              </template>
            </el-input>
          </div>

          <div v-if="searchResults.length > 0" class="search-results">
            <div class="results-header">
              <span>找到 {{ searchResults.length }} 条相关知识</span>
            </div>
            <div class="results-list">
              <SearchResultCard
                v-for="result in searchResults"
                :key="result.id"
                :result="result"
              />
            </div>
          </div>

          <div v-else-if="hasSearched" class="empty-state">
            <el-empty description="未找到相关知识" :image-size="60" />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="添加知识" name="add">
        <div class="tab-content-wrapper">
          <el-form :model="addForm" label-position="top" size="default">
            <el-form-item label="类别" required>
              <el-select v-model="addForm.category" style="width: 100%">
                <el-option label="技术栈" value="tech_stack" />
                <el-option label="架构" value="architecture" />
                <el-option label="编码规范" value="convention" />
                <el-option label="依赖" value="dependency" />
                <el-option label="CI/CD" value="ci_cd" />
                <el-option label="命令" value="command" />
                <el-option label="其他" value="other" />
              </el-select>
            </el-form-item>

            <el-form-item label="标题" required>
              <el-input v-model="addForm.title" placeholder="知识标题" />
            </el-form-item>

            <el-form-item label="内容" required>
              <el-input
                v-model="addForm.content"
                type="textarea"
                :rows="4"
                placeholder="详细描述..."
              />
            </el-form-item>

            <el-form-item label="标签（多个用逗号分隔）">
              <el-input v-model="addForm.tagsInput" placeholder="例如: frontend, react, api" />
            </el-form-item>

            <el-form-item label="相关文件（多个用逗号分隔）">
              <el-input v-model="addForm.filesInput" placeholder="例如: src/App.vue, src/api.ts" />
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="handleAddKnowledge" :loading="addingKnowledge">
                添加知识
              </el-button>
            </el-form-item>
          </el-form>
        </div>
      </el-tab-pane>

      <el-tab-pane label="文档上传" name="upload">
        <div class="tab-content-wrapper">
          <el-form label-position="top" size="default">
            <el-form-item label="选择文件">
              <el-upload
                :auto-upload="false"
                :limit="1"
                :on-change="handleFileSelected"
                :on-remove="handleFileRemoved"
                accept=".txt,.md,.py,.js,.ts,.vue,.jsx,.tsx,.java,.go,.rs,.json,.yaml,.yml,.toml,.cfg,.ini,.sh,.bat,.sql,.html,.css,.scss,.less"
              >
                <el-button type="primary" plain>选择文件</el-button>
                <template #tip>
                  <div class="el-upload__tip">支持文本、代码、Markdown 等文件</div>
                </template>
              </el-upload>
            </el-form-item>

            <el-form-item label="或直接粘贴内容">
              <el-input
                v-model="uploadForm.content"
                type="textarea"
                :rows="6"
                placeholder="粘贴文档内容..."
              />
            </el-form-item>

            <el-form-item label="类别">
              <el-select v-model="uploadForm.category" style="width: 100%">
                <el-option label="文档" value="document" />
                <el-option label="代码" value="code" />
                <el-option label="配置" value="config" />
                <el-option label="规范" value="convention" />
                <el-option label="其他" value="other" />
              </el-select>
            </el-form-item>

            <el-form-item label="标签（多个用逗号分隔）">
              <el-input v-model="uploadForm.tags" placeholder="例如: api, backend, docs" />
            </el-form-item>

            <el-form-item label="块大小（字符数）">
              <el-input-number v-model="uploadForm.maxChunkSize" :min="100" :max="2000" :step="100" />
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="handleUploadDocument" :loading="uploading">
                上传并分块
              </el-button>
            </el-form-item>
          </el-form>

          <div v-if="uploadResult" class="upload-result">
            <el-alert
              :title="`上传完成: ${uploadResult.chunks_created} 个知识块已创建`"
              type="success"
              :closable="false"
              show-icon
            />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="注入日志" name="logs">
        <div class="tab-content-wrapper">
          <div class="logs-header">
            <span>最近的上下文注入记录</span>
            <el-button size="small" text @click="loadInjectionLogs">
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>

          <div v-if="injectionLogs.length > 0" class="logs-list">
            <InjectionLogCard
              v-for="log in injectionLogs"
              :key="log.id"
              :log="log"
            />
          </div>

          <div v-else class="empty-state">
            <el-empty description="暂无注入日志" :image-size="60" />
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Refresh } from '@element-plus/icons-vue'
import ProjectInfoCard from './ProjectInfoCard.vue'
import KnowledgeItemCard from './KnowledgeItemCard.vue'
import SearchResultCard from './SearchResultCard.vue'
import InjectionLogCard from './InjectionLogCard.vue'

interface ModelServiceInfo {
  id: string
  name: string
  display_name: string
  service_type: string
}

interface ProjectInfo {
  project_path: string
  project_name: string
  tech_stack: string[]
  architecture: string
  source_dirs: string[]
  test_dirs: string[]
  config_files: Record<string, string>
  coding_conventions: Record<string, string>
  ci_cd_config: Record<string, string>
  key_dependencies: string[]
  build_commands: Record<string, string>
  last_modified: string | null
}

interface KnowledgeItem {
  id: string
  project_path: string
  category: string
  title: string
  content: string
  file_references: string[]
  relevance_tags: string[]
  created_at: string | null
  use_count: number
}

interface SearchResult {
  id: string
  title: string
  content: string
  category: string
  relevance_score: number
  file_references: string[]
  relevance_tags: string[]
}

interface InjectionLog {
  id: string
  agent_type: string
  task_description: string
  injected_knowledge_ids: string[]
  confidence: number
  created_at: string | null
}

const props = defineProps<{
  projectPath: string
}>()

const activeTab = ref('overview')
const projectInfo = ref<ProjectInfo | null>(null)
const knowledgeList = ref<KnowledgeItem[]>([])
const selectedCategory = ref('')
const searchQuery = ref('')
const searchResults = ref<SearchResult[]>([])
const hasSearched = ref(false)
const addingKnowledge = ref(false)
const injectionLogs = ref<InjectionLog[]>([])

const addForm = ref({
  category: 'other',
  title: '',
  content: '',
  tagsInput: '',
  filesInput: ''
})

const uploadForm = ref({
  filename: '',
  content: '',
  category: 'document',
  tags: '',
  maxChunkSize: 500,
})
const uploading = ref(false)
const uploadResult = ref<{ chunks_created: number; embeddings_generated: number } | null>(null)
const generatingEmbeddings = ref(false)
const modelServices = ref<ModelServiceInfo[]>([])
const selectedEmbeddingService = ref('')

const filteredKnowledge = computed(() => {
  if (!selectedCategory.value) {
    return knowledgeList.value
  }
  return knowledgeList.value.filter(item => item.category === selectedCategory.value)
})

async function loadProjectInfo() {
  try {
    const response = await fetch(`/api/knowledge/${encodeURIComponent(props.projectPath)}`)
    if (response.ok) {
      const data = await response.json()
      if (data.items && data.items.length > 0) {
        projectInfo.value = reconstructProjectInfo(data.items)
      }
    }
  } catch (error) {
    console.error('加载项目信息失败:', error)
  }
}

function reconstructProjectInfo(items: KnowledgeItem[]): ProjectInfo {
  const info: ProjectInfo = {
    project_path: props.projectPath,
    project_name: props.projectPath.split(/[/\\]/).pop() || 'Unknown',
    tech_stack: [],
    architecture: 'unknown',
    source_dirs: [],
    test_dirs: [],
    config_files: {},
    coding_conventions: {},
    ci_cd_config: {},
    key_dependencies: [],
    build_commands: {}
  }

  for (const item of items) {
    if (item.category === 'tech_stack') {
      const match = item.title.match(/技术栈: (.+)/)
      if (match) {
        info.tech_stack = match[1].split(',').map((s: string) => s.trim())
      }
    } else if (item.category === 'architecture') {
      const match = item.title.match(/架构类型: (.+)/)
      if (match) {
        info.architecture = match[1]
      }
      const sourceMatch = item.content.match(/源代码目录: (.+?)。/)
      if (sourceMatch) {
        info.source_dirs = sourceMatch[1].split(',').map((s: string) => s.trim())
      }
      const testMatch = item.content.match(/测试目录: (.+?)。/)
      if (testMatch) {
        info.test_dirs = testMatch[1].split(',').map((s: string) => s.trim())
      }
    } else if (item.category === 'convention') {
      info.coding_conventions = { convention: item.content }
    } else if (item.category === 'dependency') {
      const depsMatch = item.content.match(/主要依赖包括: (.+)/)
      if (depsMatch) {
        info.key_dependencies = depsMatch[1].split(',').map((s: string) => s.trim())
      }
    } else if (item.category === 'ci_cd') {
      info.ci_cd_config = { ci_cd: item.title }
    } else if (item.category === 'command') {
      info.build_commands = { commands: item.title.replace('构建命令: ', '') }
    }
  }

  return info
}

async function loadKnowledgeList() {
  try {
    const categoryParam = selectedCategory.value ? `?category=${selectedCategory.value}` : ''
    const response = await fetch(`/api/knowledge/${encodeURIComponent(props.projectPath)}${categoryParam}`)
    if (response.ok) {
      const data = await response.json()
      knowledgeList.value = data.items || []
    }
  } catch (error) {
    console.error('加载知识列表失败:', error)
  }
}

async function handleSearch() {
  if (!searchQuery.value.trim()) {
    ElMessage.warning('请输入查询内容')
    return
  }

  try {
    const response = await fetch('/api/knowledge/retrieve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_path: props.projectPath,
        query: searchQuery.value,
        top_k: 10
      })
    })

    if (response.ok) {
      searchResults.value = (await response.json()) || []
      hasSearched.value = true
    }
  } catch (error) {
    console.error('检索失败:', error)
    ElMessage.error('检索失败')
  }
}

async function handleAddKnowledge() {
  if (!addForm.value.title.trim() || !addForm.value.content.trim()) {
    ElMessage.warning('请填写标题和内容')
    return
  }

  addingKnowledge.value = true

  try {
    const tags = addForm.value.tagsInput
      .split(',')
      .map(s => s.trim())
      .filter(s => s.length > 0)

    const files = addForm.value.filesInput
      .split(',')
      .map(s => s.trim())
      .filter(s => s.length > 0)

    const response = await fetch('/api/knowledge/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_path: props.projectPath,
        category: addForm.value.category,
        title: addForm.value.title,
        content: addForm.value.content,
        tags,
        file_references: files
      })
    })

    if (response.ok) {
      ElMessage.success('知识添加成功')
      addForm.value = {
        category: 'other',
        title: '',
        content: '',
        tagsInput: '',
        filesInput: ''
      }
      await loadKnowledgeList()
    } else {
      ElMessage.error('添加失败')
    }
  } catch (error) {
    console.error('添加知识失败:', error)
    ElMessage.error('添加失败')
  } finally {
    addingKnowledge.value = false
  }
}

async function handleDeleteKnowledge(knowledgeId: string) {
  try {
    const response = await fetch(`/api/knowledge/${knowledgeId}`, {
      method: 'DELETE'
    })

    if (response.ok) {
      ElMessage.success('删除成功')
      await loadKnowledgeList()
      await loadProjectInfo()
    }
  } catch (error) {
    console.error('删除失败:', error)
    ElMessage.error('删除失败')
  }
}

async function loadInjectionLogs() {
  try {
    const response = await fetch(`/api/knowledge/logs/${encodeURIComponent(props.projectPath)}`)
    if (response.ok) {
      const data = await response.json()
      injectionLogs.value = data.logs || []
    }
  } catch (error) {
    console.error('加载注入日志失败:', error)
  }
}

function handleFileSelected(file: any) {
  if (file?.raw) {
    const reader = new FileReader()
    reader.onload = (e) => {
      uploadForm.value.content = (e.target?.result as string) || ''
      uploadForm.value.filename = file.name
    }
    reader.readAsText(file.raw)
  }
}

function handleFileRemoved() {
  uploadForm.value.filename = ''
  uploadForm.value.content = ''
}

async function handleUploadDocument() {
  if (!uploadForm.value.content.trim()) {
    ElMessage.warning('请选择文件或粘贴内容')
    return
  }

  uploading.value = true
  uploadResult.value = null

  try {
    const tags = uploadForm.value.tags
      .split(',')
      .map(s => s.trim())
      .filter(s => s.length > 0)

    const response = await fetch('/api/knowledge/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_path: props.projectPath,
        filename: uploadForm.value.filename || 'pasted_content.txt',
        content: uploadForm.value.content,
        category: uploadForm.value.category,
        tags,
        max_chunk_size: uploadForm.value.maxChunkSize,
      })
    })

    if (response.ok) {
      const data = await response.json()
      uploadResult.value = data
      ElMessage.success(`上传成功: ${data.chunks_created} 个知识块`)
      await loadKnowledgeList()
    } else {
      const err = await response.json()
      ElMessage.error(err.detail || '上传失败')
    }
  } catch (error) {
    console.error('文档上传失败:', error)
    ElMessage.error('上传失败')
  } finally {
    uploading.value = false
  }
}

async function loadModelServices() {
  try {
    const response = await fetch('/api/settings/model-services')
    if (response.ok) {
      const data = await response.json()
      modelServices.value = data.items || data || []
      if (modelServices.value.length > 0 && !selectedEmbeddingService.value) {
        selectedEmbeddingService.value = modelServices.value[0].id
      }
    }
  } catch {
    // silent
  }
}

async function handleGenerateEmbeddings() {
  if (!selectedEmbeddingService.value) {
    ElMessage.warning('请先配置模型服务以生成嵌入向量')
    return
  }

  generatingEmbeddings.value = true
  try {
    const response = await fetch('/api/knowledge/generate-embeddings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        project_path: props.projectPath,
        embedding_service_id: selectedEmbeddingService.value,
      })
    })

    if (response.ok) {
      const data = await response.json()
      ElMessage.success(`已为 ${data.updated} 条知识生成嵌入向量`)
    } else {
      const err = await response.json()
      ElMessage.error(err.detail || '生成嵌入失败')
    }
  } catch (error) {
    console.error('生成嵌入失败:', error)
    ElMessage.error('生成嵌入失败')
  } finally {
    generatingEmbeddings.value = false
  }
}

onMounted(async () => {
  await loadKnowledgeList()
  await loadProjectInfo()
  await loadInjectionLogs()
  await loadModelServices()
})
</script>

<style scoped>
.knowledge-base-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.panel-header h4 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}

.knowledge-tabs {
  flex: 1;
  overflow: hidden;
}

.knowledge-tabs :deep(.el-tabs__content) {
  padding: 0;
  height: calc(100% - 40px);
  overflow-y: auto;
}

.tab-content-wrapper {
  padding: 16px;
  height: 100%;
  overflow-y: auto;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
}

.knowledge-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.knowledge-count {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.knowledge-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.knowledge-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.upload-result {
  margin-top: 16px;
}

.search-box {
  margin-bottom: 16px;
}

.search-results {
  margin-top: 16px;
}

.results-header {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-bottom: 12px;
}

.results-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.logs-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.logs-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
</style>
