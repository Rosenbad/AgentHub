<template>
  <div class="message-bubble" :class="[`msg-${msg.role}`, { 'msg-error': isError }]" :style="agentBorderStyle" @contextmenu.prevent="handleCtxMenu">
    <!-- 头像 + 发送者 -->
    <div class="msg-avatar">
      <div v-if="msg.role === 'user'" class="avatar avatar-user">
        <span class="avatar-text">U</span>
      </div>
      <div v-else-if="msg.role === 'system'" class="avatar avatar-system">
        <span class="avatar-text">S</span>
      </div>
      <div v-else class="avatar avatar-agent" :style="agentAvatarStyle">
        <span class="avatar-text">{{ agentInitial }}</span>
        <div v-if="streaming" class="avatar-thinking-ring"></div>
      </div>
    </div>

    <!-- 消息体 -->
    <div class="msg-body">
      <div class="msg-header">
        <span class="msg-sender">{{ senderLabel }}</span>
        <el-tag v-if="msg.metadata?.model" size="small" type="info" effect="plain" class="model-tag">
          {{ msg.metadata.model }}
        </el-tag>
        <span class="msg-time">{{ timeLabel }}</span>
        <el-tooltip v-if="msg.role !== 'user' && isLongMessage" :content="collapsed ? '展开内容' : '收起内容'" placement="top">
          <el-button
            size="small"
            text
            class="header-collapse-btn"
            @click="toggleCollapse"
          >
            <el-icon :class="{ 'is-collapsed': collapsed }"><ArrowDown /></el-icon>
          </el-button>
        </el-tooltip>
      </div>
      <!-- 消息内容：浏览模式 -->
      <template v-if="!isEditing">
        <!-- 折叠/展开按钮 -->
        <el-tooltip v-if="msg.role !== 'user' && isLongMessage" :content="collapsed ? '点击展开完整内容' : '点击收起内容'" placement="top">
          <div class="msg-collapse-toggle" @click="toggleCollapse">
            <el-icon :class="{ 'is-collapsed': collapsed }">
              <ArrowDown />
            </el-icon>
            <span class="collapse-label">{{ collapsed ? '展开内容' : '收起内容' }}</span>
            <span class="message-length">{{ messageLength }} 字</span>
            <span v-if="collapsed && streaming" class="streaming-indicator">
              <span class="streaming-dot"></span>
              正在输出...
            </span>
            <span v-else-if="collapsed && summaryText" class="collapsed-summary">{{ summaryText }}</span>
            <span v-if="collapsed && !streaming" class="expand-hint">点击展开</span>
          </div>
        </el-tooltip>
        <!-- 折叠时的预览内容 -->
        <div v-if="collapsed && !streaming && summaryText" class="collapsed-preview">
          <div class="preview-header">
            <span class="preview-agent">{{ senderLabel }}</span>
            <span class="preview-length">{{ messageLength }} 字</span>
          </div>
          <div class="preview-content">{{ summaryText }}</div>
          <div class="preview-hint">点击上方按钮展开完整内容</div>
        </div>
        <!-- 流式输出时的进度指示器 -->
        <div v-if="collapsed && streaming" class="streaming-progress">
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: Math.min(100, messageLength / 10) + '%' }"></div>
          </div>
          <span class="progress-text">{{ messageLength }} 字 已生成</span>
        </div>
        <div class="msg-content" :class="{ 'content-error': isError, 'streaming-cursor': streaming, 'msg-collapsed': collapsed }">
          <template v-for="(block, i) of parsedBlocks" :key="i">
            <!-- 代码块 -->
            <div v-if="block.type === 'code'" class="code-block-wrapper">
              <div class="code-header">
                <div class="code-header-left">
                  <span class="code-lang">{{ block.lang || 'code' }}</span>
                  <template v-if="showLineNumbers">
                    <el-tooltip content="显示行号" placement="bottom">
                      <el-switch
                        v-model="block.showLineNumbers"
                        size="small"
                        @change="toggleLineNumbers(block)"
                      />
                    </el-tooltip>
                  </template>
                </div>
                <div class="code-header-right">
                  <template v-if="block.lang && ['python','py','javascript','js','node','bash','shell','sh'].includes(block.lang.toLowerCase())">
                    <el-tooltip content="在沙箱中执行" placement="top">
                      <el-button size="small" text class="code-copy-btn" @click.stop="emit('open-sandbox', { code: block.text, language: block.lang })">
                        <el-icon><VideoPlay /></el-icon> 执行
                      </el-button>
                    </el-tooltip>
                  </template>
                  <el-tooltip content="复制代码" placement="top">
                    <el-button size="small" text class="code-copy-btn" @click.stop="copyText(block.text)">
                      <el-icon><CopyDocument /></el-icon>
                      <span v-if="block.copied" class="copied-text">已复制!</span>
                      <span v-else>复制</span>
                    </el-button>
                  </el-tooltip>
                </div>
              </div>
              <div class="code-content" :class="{ 'with-line-numbers': block.showLineNumbers }">
                <div v-if="block.showLineNumbers" class="line-numbers">
                  <span v-for="n in block.lineCount" :key="n" class="line-number">{{ n }}</span>
                </div>
                <pre class="code-block"><code v-html="block.html || escapeHtml(block.text)"></code></pre>
              </div>
            </div>
            <!-- 文本块：支持表格、任务列表、链接预览 -->
            <div v-else-if="block.type === 'text' && block.text" class="msg-text-block" v-html="renderMarkdown(block)" @click="handleTextClick" @mouseover="handleLinkHoverDelegate" @mouseout="handleLinkLeaveDelegate" />
            <!-- Orchestrator 协调器标记 -->
            <div v-else-if="block.type === 'orchestrator'" class="special-block orchestrator-block">
              <el-tag type="warning" effect="dark" size="small">
                <el-icon><Connection /></el-icon> 协调器
              </el-tag>
              <span class="special-label">Orchestrator 已分解任务并协调执行</span>
            </div>
            <!-- 代码 Diff 视图 -->
            <div v-else-if="block.type === 'diff'" class="special-block diff-block">
              <div class="special-header">
                <el-tag type="danger" effect="dark" size="small">
                  <el-icon><Tickets /></el-icon> 代码差异对比
                </el-tag>
                <span class="special-summary" v-if="block.meta?.summary">{{ block.meta.summary }}</span>
                <el-button size="small" type="danger" text class="special-action" @click.stop="emit('open-diff', {
                  filename: block.meta?.filename || 'diff',
                  diffBlocks: block.meta?.diff,
                  rawDiff: block.meta?.rawDiff,
                  summary: block.meta?.summary,
                })">
                  查看完整 Diff →
                </el-button>
              </div>
              <CodeDiffView :diff-blocks="block.meta?.diff" :raw-diff="block.meta?.rawDiff" />
            </div>
            <!-- 网页预览 -->
            <div v-else-if="block.type === 'preview'" class="special-block preview-block">
              <div class="special-header">
                <el-tag type="success" effect="dark" size="small">
                  <el-icon><Monitor /></el-icon> 网页预览
                </el-tag>
                <el-button size="small" type="success" text class="special-action" @click.stop="emit('open-preview', {
                  htmlContent: block.meta?.html,
                  previewUrl: block.meta?.previewUrl,
                  filename: block.meta?.filename,
                })">
                  在面板中打开 →
                </el-button>
              </div>
              <WebPreview :html-content="block.meta?.html" :filename="block.meta?.filename" />
            </div>
            <!-- 部署 -->
            <div v-else-if="block.type === 'deploy'" class="special-block deploy-block">
              <div class="special-header">
                <el-tag type="primary" effect="dark" size="small">
                  <el-icon><Upload /></el-icon> 一键部署
                </el-tag>
                <el-button size="small" type="primary" text class="special-action" @click.stop="emit('open-deploy')">
                  查看部署控制台 →
                </el-button>
              </div>
              <div class="deploy-info">
                <div class="deploy-field">
                  <span class="field-label">状态</span>
                  <el-tag size="small" type="success">已完成</el-tag>
                </div>
                <div v-if="block.meta?.access_url" class="deploy-field">
                  <span class="field-label">访问地址</span>
                  <a :href="block.meta.access_url" target="_blank" class="deploy-url">{{ block.meta.access_url }}</a>
                </div>
                <div v-if="block.meta?.deploy_dir" class="deploy-field">
                  <span class="field-label">部署目录</span>
                  <code class="deploy-dir">{{ block.meta.deploy_dir }}</code>
                </div>
                <div v-if="block.meta?.files" class="deploy-field">
                  <span class="field-label">部署文件</span>
                  <span>{{ (block.meta.files as string[]).join(', ') }}</span>
                </div>
              </div>
            </div>
          </template>
          <div v-if="streaming && !msg.content" class="msg-thinking">
            <div class="thinking-wave">
              <span></span><span></span><span></span><span></span><span></span>
            </div>
            <span class="thinking-hint">正在组织回复</span>
          </div>
        </div>
        <!-- 整条消息复制按钮 -->
        <el-button
          v-if="msg.role !== 'user' && msg.content"
          size="small"
          text
          class="msg-copy-all"
          @click.stop="copyText(msg.content)"
          title="复制消息"
        >
          <el-icon><CopyDocument /></el-icon>
        </el-button>
      </template>
      <!-- 编辑模式 -->
      <template v-else>
        <el-input v-model="editText" type="textarea" :rows="4" @keydown.ctrl.enter="saveEdit" />
        <div style="margin-top: 6px; display: flex; gap: 8px;">
          <el-button size="small" type="primary" @click="saveEdit">保存</el-button>
          <el-button size="small" @click="cancelEdit">取消</el-button>
        </div>
      </template>
      <!-- 右键菜单 -->
      <div v-if="ctxMenuVisible" class="msg-ctx-menu" :style="{ top: ctxMenuY + 'px', left: ctxMenuX + 'px' }" @click.stop="closeCtxMenu">
        <div class="msg-ctx-item" @click.stop="startEdit">
          <el-icon><EditPen /></el-icon> 编辑
        </div>
        <div class="msg-ctx-item msg-ctx-danger" @click.stop="emit('delete-msg'); closeCtxMenu()">
          <el-icon><Delete /></el-icon> 删除
        </div>
      </div>
    </div>

    <!-- 链接预览浮层 -->
    <div
      v-if="hoveredLink"
      class="link-preview-popup"
      :style="linkPopupStyle"
    >
      <div class="link-preview-header">
        <el-icon><Link /></el-icon>
        <span>链接预览</span>
      </div>
      <div class="link-preview-url">{{ hoveredLink }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, shallowRef, watch } from 'vue'
import { CopyDocument, EditPen, Delete, Connection, Monitor, Upload, Tickets, Link, VideoPlay, ArrowDown } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { ChatMessage } from '@/types'
import { agentColors } from '@/constants/agentColors'
import CodeDiffView from './CodeDiffView.vue'
import WebPreview from './WebPreview.vue'

const emit = defineEmits<{
  'delete-msg': []
  'save-msg': [payload: { id: string; content: string }]
  'open-diff': [payload: { filename: string; diffBlocks?: any[]; rawDiff?: string; summary?: string }]
  'open-preview': [payload: { htmlContent?: string; previewUrl?: string; filename?: string }]
  'open-deploy': []
  'open-sandbox': [payload: { code: string; language: string }]
}>()

const props = withDefaults(defineProps<{
  msg: ChatMessage
  streaming?: boolean
  searchKeyword?: string
  showLineNumbers?: boolean
}>(), {
  showLineNumbers: false,
})

const showLineNumbersGlobal = ref(props.showLineNumbers)
const hoveredLink = ref<string | null>(null)
const linkPopupStyle = ref({ top: '0px', left: '0px' })

// 折叠/展开状态
const collapsed = ref(false)
const isLongMessage = computed(() => {
  const content = props.msg.content || ''
  return content.length > 800 || (content.match(/\n/g) || []).length > 20
})

// 自动折叠：流式输出时长消息自动折叠
const shouldAutoCollapse = computed(() => {
  return props.streaming && isLongMessage.value && !collapsed.value
})

// 摘要文本（折叠时显示）
const summaryText = computed(() => {
  const content = props.msg.content || ''
  if (!content) return ''
  // 取前150个字符作为摘要
  const lines = content.split('\n').filter(l => l.trim())
  const firstMeaningful = lines.find(l => !l.startsWith('```') && !l.startsWith('#')) || lines[0] || ''
  return firstMeaningful.slice(0, 150) + (firstMeaningful.length > 150 ? '...' : '')
})

// 消息长度统计
const messageLength = computed(() => {
  const content = props.msg.content || ''
  return content.length
})

function toggleCollapse() {
  collapsed.value = !collapsed.value
}

// 自动折叠：流式输出时长消息自动折叠
watch(() => props.streaming, (isStreaming) => {
  if (isStreaming && isLongMessage.value) {
    collapsed.value = true
  }
  // 流式结束后自动展开（如果用户没有手动操作过）
  if (!isStreaming && collapsed.value) {
    // 延迟展开，让用户看到完整内容
    setTimeout(() => {
      collapsed.value = false
    }, 300)
  }
})

// 内容变长时自动折叠（流式输出过程中）
watch(() => props.msg.content, (newContent) => {
  if (props.streaming && !collapsed.value && newContent && newContent.length > 800) {
    collapsed.value = true
  }
})

const ctxMenuVisible = ref(false)
const ctxMenuX = ref(0)
const ctxMenuY = ref(0)
function handleCtxMenu(e: MouseEvent) {
  ctxMenuX.value = e.clientX
  ctxMenuY.value = e.clientY
  ctxMenuVisible.value = true
}
function closeCtxMenu() {
  ctxMenuVisible.value = false
}

const isEditing = ref(false)
const editText = ref('')
function startEdit() {
  editText.value = props.msg.content
  isEditing.value = true
  closeCtxMenu()
}
function cancelEdit() {
  isEditing.value = false
}
function saveEdit() {
  if (editText.value.trim() && editText.value !== props.msg.content) {
    emit('save-msg', { id: props.msg.id, content: editText.value })
  }
  isEditing.value = false
}

const isError = computed(() => props.msg.metadata?.error === true)

const agentInitial = computed(() => {
  const s = props.msg.sender
  return s ? s.charAt(0).toUpperCase() : '?'
})

const senderLabel = computed(() => {
  if (props.msg.role === 'user') return '你'
  if (props.msg.role === 'system') return '系统'
  return props.msg.sender || 'Agent'
})

const agentColor = computed(() => agentColors[props.msg.sender || ''] || '#909399')

const agentBorderStyle = computed(() => {
  if (props.msg.role === 'user' || props.msg.role === 'system') return {}
  return { borderLeftColor: agentColor.value }
})

const agentAvatarStyle = computed(() => {
  if (props.msg.role === 'user' || props.msg.role === 'system') return {}
  const color = agentColor.value
  return {
    background: `linear-gradient(135deg, ${color} 0%, ${lightenColor(color, 25)} 100%)`,
    boxShadow: props.streaming
      ? `0 0 16px ${color}80, 0 0 4px ${color}40`
      : `0 2px 8px ${color}30`,
  }
})

function lightenColor(hex: string, percent: number): string {
  const num = parseInt(hex.replace('#', ''), 16)
  const r = Math.min(255, (num >> 16) + Math.round(255 * percent / 100))
  const g = Math.min(255, ((num >> 8) & 0x00FF) + Math.round(255 * percent / 100))
  const b = Math.min(255, (num & 0x0000FF) + Math.round(255 * percent / 100))
  return `#${(r << 16 | g << 8 | b).toString(16).padStart(6, '0')}`
}

const timeLabel = computed(() => {
  const d = new Date(props.msg.created_at)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
})

interface ContentBlock {
  type: 'text' | 'code' | 'diff' | 'preview' | 'orchestrator' | 'deploy'
  text: string
  lang?: string
  html?: string
  meta?: Record<string, any>
  showLineNumbers?: boolean
  lineCount?: number
  copied?: boolean
}

function escapeHtml(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

function highlightText(text: string, keyword: string): string {
  const escaped = escapeHtml(text)
  if (!keyword) return escaped
  const kw = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return escaped.replace(new RegExp(`(${kw})`, 'gi'), '<mark>$1</mark>')
}

function toggleLineNumbers(block: ContentBlock) {
  if (block.showLineNumbers) {
    block.lineCount = (block.text.match(/\n/g) || []).length + 1
  }
}

function copyText(text: string) {
  navigator.clipboard.writeText(text).then(() => {
    ElMessage.success('已复制')
  }).catch(() => {
    ElMessage.warning('复制失败')
  })
}

function handleTextClick(e: MouseEvent) {
  const target = e.target as HTMLElement
  if (target.tagName === 'A') {
    const href = target.getAttribute('href')
    if (href) {
      window.open(href, '_blank')
    }
  }
}

function handleLinkHover(e: MouseEvent, href: string) {
  const rect = (e.target as HTMLElement).getBoundingClientRect()
  const containerRect = (e.currentTarget as HTMLElement).closest('.message-bubble')?.getBoundingClientRect()
  if (containerRect) {
    linkPopupStyle.value = {
      top: `${rect.bottom - containerRect.top + 8}px`,
      left: `${Math.max(0, rect.left - containerRect.left)}px`,
    }
  }
  hoveredLink.value = href
}

function handleLinkLeave() {
  hoveredLink.value = null
}

function handleLinkHoverDelegate(e: MouseEvent) {
  const target = (e.target as HTMLElement).closest('a.md-link')
  if (target) {
    const href = target.getAttribute('data-link-url') || target.getAttribute('href')
    if (href) handleLinkHover(e, href)
  }
}

function handleLinkLeaveDelegate(e: MouseEvent) {
  const target = (e.target as HTMLElement).closest('a.md-link')
  if (target) handleLinkLeave()
}

function renderMarkdown(block: ContentBlock): string {
  let html = block.html || escapeHtml(block.text)

  // 渲染标题 (h1-h6)
  html = html.replace(/^######\s+(.+)$/gm, '<h6>$1</h6>')
  html = html.replace(/^#####\s+(.+)$/gm, '<h5>$1</h5>')
  html = html.replace(/^####\s+(.+)$/gm, '<h4>$1</h4>')
  html = html.replace(/^###\s+(.+)$/gm, '<h3>$1</h3>')
  html = html.replace(/^##\s+(.+)$/gm, '<h2>$1</h2>')
  html = html.replace(/^#\s+(.+)$/gm, '<h1>$1</h1>')

  // 渲染粗体和斜体
  html = html.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  html = html.replace(/\*(.+?)\*/g, '<em>$1</em>')

  // 渲染行内代码
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>')

  // 渲染引用块
  html = html.replace(/^>\s+(.+)$/gm, '<blockquote>$1</blockquote>')

  // 渲染水平线
  html = html.replace(/^---+$/gm, '<hr>')
  html = html.replace(/^\*\*\*+$/gm, '<hr>')

  // 渲染无序列表
  html = html.replace(/^[\s]*[-*]\s+(.+)$/gm, '<li>$1</li>')
  html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>')

  // 渲染有序列表
  html = html.replace(/^[\s]*\d+\.\s+(.+)$/gm, '<li>$1</li>')

  // 渲染换行
  html = html.replace(/\n\n/g, '</p><p>')
  html = html.replace(/\n/g, '<br>')

  // 包装在段落中
  if (!html.startsWith('<')) {
    html = '<p>' + html + '</p>'
  }

  html = renderTables(html)
  html = renderTaskLists(html)
  html = renderLinks(html)

  return html
}

function renderTables(html: string): string {
  const tableRegex = /\|(.+)\|\n\|[-:\s|]+\|\n((?:\|.+\|\n?)+)/g

  return html.replace(tableRegex, (match, header, body) => {
    const headers = header.split('|').map((h: string) => h.trim()).filter(Boolean)
    const rows = body.trim().split('\n').map((row: string) =>
      row.split('|').map((cell: string) => cell.trim()).filter(Boolean)
    )

    let tableHtml = '<div class="md-table-wrapper"><table class="md-table">'

    tableHtml += '<thead><tr>'
    headers.forEach((h: string) => {
      tableHtml += `<th>${h}</th>`
    })
    tableHtml += '</tr></thead>'

    tableHtml += '<tbody>'
    rows.forEach((row: string[]) => {
      tableHtml += '<tr>'
      row.forEach((cell: string) => {
        tableHtml += `<td>${cell}</td>`
      })
      tableHtml += '</tr>'
    })
    tableHtml += '</tbody></table></div>'

    return tableHtml
  })
}

function renderTaskLists(html: string): string {
  const taskRegex = /^(\s*)-\s*\[([ xX])\]\s*(.+)$/gm

  return html.replace(taskRegex, (match, indent, checked, text) => {
    const isChecked = checked.toLowerCase() === 'x'
    const checkboxId = `task-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    return `${indent}<label class="md-task-item ${isChecked ? 'checked' : ''}">
      <input type="checkbox" ${isChecked ? 'checked' : ''} data-task-id="${checkboxId}" class="md-task-checkbox" />
      <span class="md-task-text">${text}</span>
    </label>`
  })
}

function renderLinks(html: string): string {
  const linkRegex = /\[([^\]]+)\]\(([^)]+)\)/g

  return html.replace(linkRegex, (match, text, url) => {
    // 过滤 javascript: 等危险协议
    const trimmedUrl = url.trim().toLowerCase()
    if (trimmedUrl.startsWith('javascript:') || trimmedUrl.startsWith('data:') || trimmedUrl.startsWith('vbscript:')) {
      return escapeHtml(match)
    }
    const safeUrl = escapeHtml(url)
    const safeText = text // already escaped by upstream escapeHtml
    return `<a href="${safeUrl}" class="md-link" target="_blank" rel="noopener noreferrer" data-link-url="${safeUrl}">${safeText}</a>`
  })
}

const parsedBlocks = computed<ContentBlock[]>(() => {
  const content = props.msg.content
  const keyword = props.searchKeyword
  const meta = props.msg.metadata || {}
  const blocks: ContentBlock[] = []

  const sender = props.msg.sender || ''
  const blockType = meta.block_type as string | undefined

  if (sender === 'orchestrator' || blockType === 'orchestrator') {
    blocks.push({ type: 'orchestrator', text: '🤖 协调执行', meta: meta })
  } else if ((sender === 'code' || blockType === 'code') && meta.diff) {
    blocks.push({ type: 'diff', text: '', meta: meta })
  } else if ((sender === 'preview' || blockType === 'preview') && meta.html) {
    blocks.push({ type: 'preview', text: '', meta: meta })
  } else if (sender === 'deploy' || blockType === 'deploy') {
    blocks.push({ type: 'deploy', text: '', meta: meta })
  }

  const regex = /```(\w*)\s*\n([\s\S]*?)```/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = regex.exec(content)) !== null) {
    if (match.index > lastIndex) {
      const text = content.slice(lastIndex, match.index)
      blocks.push({ type: 'text', text, html: highlightText(text, keyword) })
    }

    const codeText = match[2]
    const lineCount = (codeText.match(/\n/g) || []).length + 1

    blocks.push({
      type: 'code',
      text: codeText,
      lang: match[1] || undefined,
      html: keyword ? highlightText(codeText, keyword) : undefined,
      showLineNumbers: showLineNumbersGlobal.value,
      lineCount: showLineNumbersGlobal.value ? lineCount : undefined,
      copied: false,
    })
    lastIndex = regex.lastIndex
  }

  if (lastIndex < content.length) {
    const text = content.slice(lastIndex)
    blocks.push({ type: 'text', text, html: highlightText(text, keyword) })
  }

  if (blocks.length === 0 && content.trim()) {
    const text = content
    blocks.push({ type: 'text', text, html: highlightText(text, keyword) })
  }

  return blocks
})
</script>

<style scoped>
.message-bubble {
  display: flex;
  gap: 10px;
  padding: 8px 16px;
  max-width: 85%;
  position: relative;
  animation: msg-slide-in 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes msg-slide-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-bubble.msg-user {
  margin-left: auto;
  flex-direction: row-reverse;
}

.message-bubble.msg-agent {
  margin-right: auto;
  border-left: 3px solid transparent;
  padding-left: 13px;
  transition: border-color 0.2s;
}

.message-bubble.msg-system {
  margin: 0 auto;
  max-width: 70%;
  opacity: 0.7;
}

.msg-avatar {
  flex-shrink: 0;
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  position: relative;
  transition: box-shadow 0.3s;
}

.avatar-text {
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
  z-index: 1;
}

.avatar-user {
  background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.3);
}

.avatar-agent {
  transition: all 0.3s;
}

.avatar-system {
  background: linear-gradient(135deg, #909399 0%, #b1b3b8 100%);
  box-shadow: 0 2px 8px rgba(144, 147, 153, 0.3);
}

.avatar-thinking-ring {
  position: absolute;
  inset: -3px;
  border-radius: 12px;
  border: 2px solid currentColor;
  opacity: 0.4;
  animation: thinking-pulse 1.5s ease-in-out infinite;
}

@keyframes thinking-pulse {
  0%, 100% { transform: scale(1); opacity: 0.4; }
  50% { transform: scale(1.15); opacity: 0; }
}

.msg-body {
  min-width: 0;
  position: relative;
}

.msg-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.header-collapse-btn {
  margin-left: auto;
  padding: 2px;
  color: var(--cn-ink-light, #909399);
  transition: all 0.2s;
}

.header-collapse-btn:hover {
  color: var(--cn-vermilion, #c23a2b);
  background: rgba(194, 58, 43, 0.1);
}

.header-collapse-btn .el-icon {
  transition: transform 0.3s;
  font-size: 14px;
}

.header-collapse-btn .el-icon.is-collapsed {
  transform: rotate(-90deg);
}

.msg-sender {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
}

.model-tag {
  font-size: 10px;
  padding: 0 6px;
  line-height: 18px;
  height: 18px;
}
.msg-time {
  font-size: 11px;
  color: #909399;
}

.msg-content {
  background: linear-gradient(135deg, #faf6f0 0%, #fff 100%);
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
  border: 1px solid rgba(217, 208, 193, 0.3);
}

.msg-user .msg-content {
  background: linear-gradient(135deg, var(--cn-vermilion, #c23a2b) 0%, var(--cn-vermilion-light, #e85d4e) 100%);
  color: #fff;
  border: none;
}

.msg-system .msg-content {
  background: var(--cn-paper-dark, #efe8dc);
  color: var(--cn-ink-light, #5a5a5a);
  font-style: italic;
  border: none;
}

.content-error {
  border-left: 3px solid #f56c6c;
}

/* ===== 代码块增强 ===== */
.code-block-wrapper {
  margin: 8px 0;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}

.code-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #2d2d2d;
  padding: 6px 12px;
  font-size: 12px;
  color: #ccc;
}

.code-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.code-lang {
  background: #3d3d3d;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  color: #9cdcfe;
  text-transform: uppercase;
}

.code-copy-btn {
  font-size: 12px;
  color: #ccc;
  padding: 2px 8px;
}

.code-copy-btn:hover {
  color: #fff;
  background: #3d3d3d;
}

.copied-text {
  color: #67c23a;
}

.code-content {
  position: relative;
  overflow-x: auto;
}

.code-content.with-line-numbers {
  display: flex;
}

.line-numbers {
  display: flex;
  flex-direction: column;
  padding: 12px 0;
  background: #2d2d2d;
  border-right: 1px solid #3d3d3d;
  user-select: none;
  min-width: 40px;
}

.line-number {
  padding: 0 12px;
  text-align: right;
  color: #606266;
  font-size: 13px;
  line-height: 1.5;
  font-family: 'Consolas', 'Monaco', monospace;
}

.code-block {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 12px 16px;
  margin: 0;
  overflow-x: auto;
  font-size: 13px;
  line-height: 1.5;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  flex: 1;
}

.code-block code {
  background: none;
  padding: 0;
  color: inherit;
  font-size: inherit;
}

.code-block code mark {
  background: #ffd54f;
  color: #1e1e1e;
  border-radius: 2px;
  padding: 0 2px;
}

.msg-user .code-block {
  background: #1a1a2e;
}

.msg-user .code-header {
  background: #252540;
  color: #aaa;
}

.msg-user .line-numbers {
  background: #1a1a2e;
}

/* ===== Markdown 增强 ===== */
.msg-text-block :deep(h1),
.msg-text-block :deep(h2),
.msg-text-block :deep(h3),
.msg-text-block :deep(h4),
.msg-text-block :deep(h5),
.msg-text-block :deep(h6) {
  margin: 16px 0 8px 0;
  font-weight: 600;
  line-height: 1.4;
  color: #1a1a1a;
}

.msg-text-block :deep(h1) { font-size: 1.5em; }
.msg-text-block :deep(h2) { font-size: 1.3em; }
.msg-text-block :deep(h3) { font-size: 1.15em; }
.msg-text-block :deep(h4) { font-size: 1.05em; }

.msg-text-block :deep(h1:first-child),
.msg-text-block :deep(h2:first-child),
.msg-text-block :deep(h3:first-child) {
  margin-top: 0;
}

.msg-text-block :deep(p) {
  margin: 8px 0;
  line-height: 1.7;
}

.msg-text-block :deep(ul),
.msg-text-block :deep(ol) {
  margin: 8px 0;
  padding-left: 24px;
}

.msg-text-block :deep(li) {
  margin: 4px 0;
  line-height: 1.6;
}

.msg-text-block :deep(strong) {
  font-weight: 600;
  color: #1a1a1a;
}

.msg-text-block :deep(em) {
  font-style: italic;
}

.msg-text-block :deep(blockquote) {
  margin: 12px 0;
  padding: 8px 16px;
  border-left: 3px solid #c23a2b;
  background: rgba(194, 58, 43, 0.05);
  color: #5a5a5a;
  border-radius: 0 4px 4px 0;
}

.msg-text-block :deep(hr) {
  margin: 16px 0;
  border: none;
  border-top: 1px solid #e4e7ed;
}

.msg-text-block :deep(code) {
  background: #f5f5f5;
  padding: 2px 6px;
  border-radius: 3px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 0.9em;
  color: #c23a2b;
}

.msg-text-block :deep(pre) {
  margin: 12px 0;
  padding: 12px;
  background: #f8f8f8;
  border-radius: 6px;
  overflow-x: auto;
}

.msg-text-block :deep(pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
}

.msg-text-block :deep(.md-table-wrapper) {
  margin: 12px 0;
  overflow-x: auto;
}

.msg-text-block :deep(.md-table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}

.msg-text-block :deep(.md-table th) {
  background: #f5f7fa;
  padding: 10px 12px;
  text-align: left;
  font-weight: 600;
  color: #303133;
  border-bottom: 2px solid #e4e7ed;
}

.msg-text-block :deep(.md-table td) {
  padding: 8px 12px;
  border-bottom: 1px solid #ebeef5;
  color: #606266;
}

.msg-text-block :deep(.md-table tr:last-child td) {
  border-bottom: none;
}

.msg-text-block :deep(.md-table tr:hover td) {
  background: #fafafa;
}

.msg-text-block :deep(.md-task-item) {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 4px 0;
  cursor: pointer;
}

.msg-text-block :deep(.md-task-checkbox) {
  margin-top: 4px;
  cursor: pointer;
  width: 16px;
  height: 16px;
  accent-color: #409eff;
}

.msg-text-block :deep(.md-task-item.checked .md-task-text) {
  text-decoration: line-through;
  color: #909399;
}

.msg-text-block :deep(.md-link) {
  color: #409eff;
  text-decoration: none;
  border-bottom: 1px dashed #409eff;
  transition: all 0.2s;
}

.msg-text-block :deep(.md-link:hover) {
  color: #66b1ff;
  border-bottom-color: #66b1ff;
}

.msg-user .msg-text-block :deep(.md-table th),
.msg-user .msg-text-block :deep(.md-table td) {
  color: rgba(255, 255, 255, 0.9);
}

.msg-user .msg-text-block :deep(.md-table th) {
  background: rgba(255, 255, 255, 0.1);
}

.msg-user .msg-text-block :deep(.md-table tr:hover td) {
  background: rgba(255, 255, 255, 0.05);
}

.msg-user .msg-text-block :deep(.md-link) {
  color: #fff;
  border-bottom-color: rgba(255, 255, 255, 0.5);
}

/* ===== 链接预览浮层 ===== */
.link-preview-popup {
  position: absolute;
  z-index: 100;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  padding: 8px 12px;
  max-width: 300px;
  pointer-events: none;
}

.link-preview-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #409eff;
  margin-bottom: 4px;
}

.link-preview-url {
  font-size: 11px;
  color: #909399;
  word-break: break-all;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

/* ===== 复制按钮 ===== */
.msg-copy-all {
  margin-top: 4px;
  color: var(--cn-border, #d9d0c1);
  transition: color 0.2s;
}
.msg-body:hover .msg-copy-all {
  color: var(--cn-vermilion, #c23a2b);
}

.msg-thinking {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 0 4px;
}

.thinking-wave {
  display: flex;
  align-items: center;
  gap: 3px;
}

.thinking-wave span {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--cn-vermilion, #c23a2b);
  animation: wave-bounce 1.4s ease-in-out infinite;
}

.thinking-wave span:nth-child(1) { animation-delay: 0s; }
.thinking-wave span:nth-child(2) { animation-delay: 0.1s; }
.thinking-wave span:nth-child(3) { animation-delay: 0.2s; }
.thinking-wave span:nth-child(4) { animation-delay: 0.3s; }
.thinking-wave span:nth-child(5) { animation-delay: 0.4s; }

@keyframes wave-bounce {
  0%, 60%, 100% { transform: translateY(0); opacity: 0.3; }
  30% { transform: translateY(-8px); opacity: 1; }
}

.thinking-hint {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  animation: hint-fade 2s ease-in-out infinite;
}

@keyframes hint-fade {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

/* ===== 搜索高亮 ===== */
.msg-text-block mark {
  background: #ffd54f;
  color: inherit;
  border-radius: 2px;
  padding: 0 2px;
}

.msg-user .msg-text-block mark {
  background: rgba(255, 213, 79, 0.7);
  color: #fff;
}

mark.search-active {
  background: #ff9800 !important;
  color: #fff !important;
  transition: background 0.3s;
}

/* ===== 右键菜单 ===== */
.msg-ctx-menu {
  position: fixed;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.12);
  z-index: 1000;
  min-width: 120px;
  padding: 4px 0;
}
.msg-ctx-item {
  padding: 8px 16px;
  font-size: 13px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #303133;
}
.msg-ctx-item:hover {
  background: #f5f7fa;
}
.msg-ctx-danger {
  color: #f56c6c;
}
.msg-ctx-danger:hover {
  background: #fef0f0;
}

/* ===== 特殊块样式 ===== */
.special-block {
  margin-block: 12px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
  background: #fafafa;
}

.special-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid #e4e7ed;
  background: #f5f7fa;
}

.special-summary {
  font-size: 12px;
  color: #909399;
  flex: 1;
}

.special-action {
  margin-left: auto;
  font-size: 12px;
}

.orchestrator-block {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  background: linear-gradient(135deg, #fdf6ec 0%, #fef0f0 100%);
  border-color: #e6a23c;
  border-radius: 8px;
}

.orchestrator-block .special-label {
  font-size: 13px;
  color: #7c5a1f;
}

.diff-block { border-color: #f56c6c; }
.preview-block { border-color: #67c23a; }
.deploy-block { border-color: #409eff; }

.deploy-info {
  padding: 12px 16px;
}

.deploy-field {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 13px;
}

.deploy-field .field-label {
  font-weight: 600;
  color: #606266;
  min-width: 64px;
}

.deploy-url {
  color: #409eff;
  text-decoration: none;
}

.deploy-url:hover {
  text-decoration: underline;
}

.deploy-dir {
  background: #f0f0f0;
  padding: 1px 6px;
  border-radius: 3px;
  font-size: 12px;
}

/* ===== Dark Mode ===== */
.app-dark .msg-content {
  background: var(--cn-paper-dark);
  color: var(--cn-ink);
  border-color: var(--cn-border);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
}

.app-dark .msg-user .msg-content {
  background: linear-gradient(135deg, rgba(194, 58, 43, 0.25) 0%, rgba(232, 93, 78, 0.2) 100%);
  color: var(--cn-ink);
}

.app-dark .msg-system .msg-content {
  background: var(--cn-paper-dark);
  color: var(--cn-ink-light);
}

.app-dark .msg-sender {
  color: var(--cn-ink-light);
}

.app-dark .msg-time {
  color: var(--cn-ink-light);
}

.app-dark .msg-text-block {
  color: var(--cn-ink);
}

.app-dark .msg-text-block :deep(h1),
.app-dark .msg-text-block :deep(h2),
.app-dark .msg-text-block :deep(h3),
.app-dark .msg-text-block :deep(h4) {
  color: var(--cn-ink);
}

.app-dark .msg-text-block :deep(strong) {
  color: var(--cn-ink);
}

.app-dark .msg-text-block :deep(blockquote) {
  border-left-color: var(--cn-vermilion);
  background: rgba(194, 58, 43, 0.1);
  color: var(--cn-ink-light);
}

.app-dark .msg-text-block :deep(hr) {
  border-top-color: var(--cn-border);
}

.app-dark .msg-text-block :deep(code) {
  background: var(--cn-paper);
  color: var(--cn-gold);
}

.app-dark .msg-text-block :deep(pre) {
  background: var(--cn-paper);
}

.app-dark .msg-text-block :deep(.md-link) {
  color: var(--cn-indigo);
}

.app-dark .msg-text-block :deep(.md-table th) {
  background: var(--cn-paper);
  border-color: var(--cn-border);
  color: var(--cn-ink);
}

.app-dark .msg-text-block :deep(.md-table td) {
  border-color: var(--cn-border);
  color: var(--cn-ink);
}

.app-dark .msg-text-block :deep(.md-table tr:hover td) {
  background: var(--cn-cloud);
}

.app-dark .code-block-wrapper {
  border-color: var(--cn-border);
}

.app-dark .code-header {
  background: var(--cn-paper-dark);
  color: var(--cn-ink-light);
}

.app-dark .copy-btn {
  color: var(--cn-ink-light);
}

.app-dark .copy-btn:hover {
  color: var(--cn-ink);
  background: var(--cn-cloud);
}

.app-dark .line-numbers {
  color: var(--cn-ink-light);
  border-right-color: var(--cn-border);
}

.app-dark .special-block {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
}

.app-dark .special-header {
  background: var(--cn-paper);
  border-bottom-color: var(--cn-border);
}

.app-dark .special-summary {
  color: var(--cn-ink-light);
}

.app-dark .content-error {
  border-left-color: #f56c6c;
}

.app-dark .deploy-url {
  color: var(--cn-indigo);
}

.app-dark .deploy-dir {
  background: var(--cn-paper);
  color: var(--cn-ink-light);
}

.app-dark .orchestrator-block {
  border-color: var(--cn-border);
}

.app-dark .orchestrator-header {
  background: var(--cn-paper-dark);
  border-bottom-color: var(--cn-border);
}

.app-dark .orchestrator-header-text {
  color: var(--cn-ink);
}

.app-dark .orchestrator-status {
  color: var(--cn-ink-light);
}

/* ===== 折叠/展开功能 ===== */
.msg-collapse-toggle {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  margin-bottom: 4px;
  background: var(--cn-paper, #faf6f0);
  border: 1px dashed var(--cn-border, #d9d0c1);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
}

.msg-collapse-toggle:hover {
  background: var(--cn-cloud, #f5f0e8);
  border-color: var(--cn-vermilion, #c23a2b);
  color: var(--cn-vermilion, #c23a2b);
}

.msg-collapse-toggle .el-icon {
  transition: transform 0.3s;
  font-size: 14px;
}

.msg-collapse-toggle .el-icon.is-collapsed {
  transform: rotate(-90deg);
}

.collapse-label {
  font-weight: 500;
}

.message-length {
  font-size: 10px;
  color: var(--cn-ink-light, #909399);
  background: var(--cn-cloud, #f5f0e8);
  padding: 1px 6px;
  border-radius: 4px;
}

.expand-hint {
  font-size: 10px;
  color: var(--cn-vermilion, #c23a2b);
  margin-left: auto;
  opacity: 0;
  transition: opacity 0.2s;
}

.msg-collapse-toggle:hover .expand-hint {
  opacity: 1;
}

.collapsed-summary {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  opacity: 0.7;
  font-size: 11px;
}

.streaming-indicator {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--cn-vermilion, #c23a2b);
}

.streaming-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--cn-vermilion, #c23a2b);
  animation: streaming-pulse 1.5s ease-in-out infinite;
}

@keyframes streaming-pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.8); }
}

.collapsed-preview {
  background: var(--cn-paper, #faf6f0);
  border: 1px solid var(--cn-border, #d9d0c1);
  border-radius: 6px;
  padding: 8px 12px;
  margin-top: 4px;
}

.preview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.preview-agent {
  font-size: 12px;
  font-weight: 600;
  color: var(--cn-ink, #303133);
}

.preview-length {
  font-size: 10px;
  color: var(--cn-ink-light, #909399);
}

.preview-content {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  line-height: 1.5;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
}

.preview-hint {
  font-size: 10px;
  color: var(--cn-ink-light, #909399);
  margin-top: 4px;
  font-style: italic;
}

.streaming-progress {
  margin-top: 6px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-bar {
  flex: 1;
  height: 4px;
  background: var(--cn-cloud, #f5f0e8);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--cn-vermilion, #c23a2b) 0%, var(--cn-vermilion-light, #e85d4e) 100%);
  border-radius: 2px;
  transition: width 0.3s ease;
}

.progress-text {
  font-size: 10px;
  color: var(--cn-ink-light, #909399);
  white-space: nowrap;
}

.msg-collapsed {
  max-height: 0;
  overflow: hidden;
  padding: 0 14px;
  margin: 0;
  border: none;
  opacity: 0;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.msg-content:not(.msg-collapsed) {
  max-height: none;
  opacity: 1;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* 流式输出时的折叠状态 - 保留思考动画 */
.msg-collapsed .msg-thinking {
  display: none;
}

.app-dark .msg-collapse-toggle {
  background: var(--cn-paper-dark);
  border-color: var(--cn-border);
  color: var(--cn-ink-light);
}

.app-dark .msg-collapse-toggle:hover {
  background: var(--cn-paper);
  border-color: var(--cn-vermilion);
  color: var(--cn-vermilion);
}
</style>
