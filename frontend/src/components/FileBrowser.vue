<template>
  <div class="file-browser">
    <div class="file-browser-header">
      <div class="breadcrumb">
        <span class="breadcrumb-item root" @click="navigateTo('')">
          <el-icon><Folder /></el-icon>
          {{ projectName || '项目' }}
        </span>
        <span
          v-for="(part, idx) in pathParts"
          :key="idx"
          class="breadcrumb-item"
          @click="navigateToPath(idx)"
        >
          <span class="separator">/</span>
          {{ part }}
        </span>
      </div>
      <div class="header-actions">
        <el-tooltip content="返回上级" placement="bottom">
          <el-button size="small" text :disabled="!currentPath" @click="goBack">
            <el-icon><Back /></el-icon>
          </el-button>
        </el-tooltip>
        <el-tooltip content="刷新" placement="bottom">
          <el-button size="small" text @click="refresh">
            <el-icon><Refresh /></el-icon>
          </el-button>
        </el-tooltip>
        <el-tooltip content="关闭" placement="bottom">
          <el-button size="small" text @click="emit('close')">
            <el-icon><Close /></el-icon>
          </el-button>
        </el-tooltip>
      </div>
    </div>

    <div class="file-browser-content" v-loading="loading">
      <!-- 目录列表 -->
      <div v-if="!selectedFile" class="file-list">
        <div
          v-for="item in sortedItems"
          :key="item.path"
          class="file-item"
          :class="{ 'is-dir': item.is_dir }"
          @click="handleClick(item)"
        >
          <el-icon class="file-icon">
            <Folder v-if="item.is_dir" />
            <Document v-else />
          </el-icon>
          <span class="file-name">{{ item.name }}</span>
          <span class="file-size" v-if="!item.is_dir">{{ formatSize(item.size) }}</span>
        </div>
        <div v-if="items.length === 0 && !loading" class="empty-state">
          空目录
        </div>
      </div>

      <!-- 文件内容 -->
      <div v-else class="file-viewer">
        <div class="file-viewer-header">
          <span class="file-path">{{ selectedFile.path }}</span>
          <div class="file-actions">
            <el-button size="small" text @click="copyContent">
              <el-icon><CopyDocument /></el-icon>
              复制
            </el-button>
            <el-button size="small" text @click="insertToChat">
              <el-icon><ChatDotRound /></el-icon>
              引用
            </el-button>
            <el-button size="small" text @click="selectedFile = null">
              <el-icon><Close /></el-icon>
            </el-button>
          </div>
        </div>
        <div class="file-content">
          <pre><code>{{ selectedFile.content }}</code></pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { Folder, Document, Refresh, CopyDocument, ChatDotRound, Close, Back } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

interface FileItem {
  name: string
  path: string
  is_dir: boolean
  size: number
}

interface FileContent {
  path: string
  content: string
  size: number
  language: string
}

const props = defineProps<{
  projectPath?: string
}>()

const emit = defineEmits<{
  (e: 'insert-to-chat', content: string): void
  (e: 'close'): void
}>()

const loading = ref(false)
const items = ref<FileItem[]>([])
const currentPath = ref('')
const selectedFile = ref<FileContent | null>(null)
const projectPath = ref(props.projectPath || '')

const projectName = computed(() => {
  if (!projectPath.value) return ''
  const parts = projectPath.value.replace(/\\/g, '/').split('/')
  return parts[parts.length - 1] || ''
})

const pathParts = computed(() => {
  return currentPath.value ? currentPath.value.split('/').filter(Boolean) : []
})

const sortedItems = computed(() => {
  return [...items.value].sort((a, b) => {
    if (a.is_dir !== b.is_dir) return a.is_dir ? -1 : 1
    return a.name.localeCompare(b.name)
  })
})

async function loadDirectory(path: string) {
  if (!projectPath.value) return

  loading.value = true
  selectedFile.value = null

  try {
    const res = await fetch(`/api/filesystem/list?path=${encodeURIComponent(path)}&project_path=${encodeURIComponent(projectPath.value)}`)
    if (res.ok) {
      items.value = await res.json()
      currentPath.value = path
    } else {
      const err = await res.json()
      ElMessage.error(err.detail || '加载失败')
    }
  } catch (e) {
    ElMessage.error('网络错误')
  } finally {
    loading.value = false
  }
}

async function loadFile(path: string) {
  if (!projectPath.value) return

  loading.value = true

  try {
    const res = await fetch(`/api/filesystem/read?path=${encodeURIComponent(path)}&project_path=${encodeURIComponent(projectPath.value)}`)
    if (res.ok) {
      selectedFile.value = await res.json()
    } else {
      const err = await res.json()
      ElMessage.error(err.detail || '读取失败')
    }
  } catch (e) {
    ElMessage.error('网络错误')
  } finally {
    loading.value = false
  }
}

function handleClick(item: FileItem) {
  if (item.is_dir) {
    loadDirectory(item.path)
  } else {
    loadFile(item.path)
  }
}

function navigateTo(path: string) {
  loadDirectory(path)
}

function navigateToPath(idx: number) {
  const path = pathParts.value.slice(0, idx + 1).join('/')
  loadDirectory(path)
}

function goBack() {
  if (currentPath.value) {
    const parts = currentPath.value.split('/')
    parts.pop()
    loadDirectory(parts.join('/'))
  }
}

function refresh() {
  loadDirectory(currentPath.value)
}

function formatSize(bytes: number): string {
  if (bytes === 0) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function copyContent() {
  if (selectedFile.value) {
    navigator.clipboard.writeText(selectedFile.value.content)
    ElMessage.success('已复制到剪贴板')
  }
}

function insertToChat() {
  if (selectedFile.value) {
    emit('insert-to-chat', selectedFile.value.path)
    ElMessage.success('已引用文件路径')
  }
}

async function loadProjectPath() {
  if (props.projectPath) {
    projectPath.value = props.projectPath
  } else {
    try {
      const res = await fetch('/api/filesystem/project-path')
      if (res.ok) {
        const data = await res.json()
        projectPath.value = data.project_path
      }
    } catch {
      // 静默失败
    }
  }
}

watch(() => props.projectPath, (newPath) => {
  if (newPath) {
    projectPath.value = newPath
    loadDirectory('')
  }
})

onMounted(async () => {
  await loadProjectPath()
  if (projectPath.value) {
    loadDirectory('')
  }
})
</script>

<style scoped>
.file-browser {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--cn-paper, #f7f3ed);
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 10px;
  overflow: hidden;
}

.file-browser-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: var(--cn-paper-dark, #efe8dc);
  border-bottom: 1px solid var(--cn-border, #d9d0c1);
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  overflow-x: auto;
  flex: 1;
  min-width: 0;
}

.breadcrumb-item {
  display: flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  color: var(--cn-ink-light, #5a5a5a);
  white-space: nowrap;
}

.breadcrumb-item:hover {
  color: var(--cn-vermilion, #c23a2b);
}

.breadcrumb-item.root {
  font-weight: 500;
}

.separator {
  color: var(--cn-border, #d9d0c1);
}

.header-actions {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.file-browser-content {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.file-list {
  padding: 4px 0;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  cursor: pointer;
  transition: background 0.15s;
}

.file-item:hover {
  background: var(--cn-paper-dark, #efe8dc);
}

.file-icon {
  font-size: 16px;
  color: var(--cn-ink-light, #5a5a5a);
  flex-shrink: 0;
}

.file-item.is-dir .file-icon {
  color: var(--cn-gold, #c9a84c);
}

.file-name {
  flex: 1;
  font-size: 13px;
  color: var(--cn-ink, #2c2c2c);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  flex-shrink: 0;
}

.empty-state {
  padding: 24px;
  text-align: center;
  color: var(--cn-ink-light, #5a5a5a);
  font-size: 13px;
}

.file-viewer {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.file-viewer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: var(--cn-paper-dark, #efe8dc);
  border-bottom: 1px solid var(--cn-border, #d9d0c1);
}

.file-path {
  font-size: 13px;
  color: var(--cn-ink, #2c2c2c);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.file-actions {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}

.file-content {
  flex: 1;
  overflow: auto;
  padding: 12px;
}

.file-content pre {
  margin: 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-wrap: break-word;
}

.file-content code {
  color: var(--cn-ink, #2c2c2c);
}

/* 深色模式 */
.app-dark .file-browser {
  background: var(--cn-paper);
  border-color: var(--cn-border);
}

.app-dark .file-browser-header {
  background: var(--cn-paper-dark);
  border-bottom-color: var(--cn-border);
}

.app-dark .breadcrumb-item {
  color: var(--cn-ink-light);
}

.app-dark .breadcrumb-item:hover {
  color: var(--cn-vermilion);
}

.app-dark .separator {
  color: var(--cn-border);
}

.app-dark .file-item:hover {
  background: var(--cn-paper-dark);
}

.app-dark .file-icon {
  color: var(--cn-ink-light);
}

.app-dark .file-item.is-dir .file-icon {
  color: var(--cn-gold);
}

.app-dark .file-name {
  color: var(--cn-ink);
}

.app-dark .file-size {
  color: var(--cn-ink-light);
}

.app-dark .empty-state {
  color: var(--cn-ink-light);
}

.app-dark .file-viewer-header {
  background: var(--cn-paper-dark);
  border-bottom-color: var(--cn-border);
}

.app-dark .file-path {
  color: var(--cn-ink);
}

.app-dark .file-content pre {
  color: var(--cn-ink);
}
</style>
