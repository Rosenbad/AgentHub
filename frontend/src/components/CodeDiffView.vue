<template>
  <div class="code-diff-view">
    <div v-for="(fileDiff, fi) in diffBlocks" :key="fi" class="diff-file">
      <div class="diff-file-header">
        <el-icon><Document /></el-icon>
        <span>{{ fileDiff.filename }}</span>
        <el-tag size="small" :type="fileDiff.status === 'added' ? 'success' : fileDiff.status === 'removed' ? 'danger' : 'info'" effect="plain">
          {{ fileDiff.status === 'added' ? '新增' : fileDiff.status === 'removed' ? '删除' : '修改' }}
        </el-tag>
        <span class="diff-stats">
          <span class="diff-add">+{{ fileDiff.additions }}</span>
          <span class="diff-remove">-{{ fileDiff.deletions }}</span>
        </span>
      </div>
      <div class="diff-content">
        <div v-for="(line, li) in fileDiff.lines" :key="li" 
             class="diff-line" 
             :class="{
               'diff-line-add': line.startsWith('+'),
               'diff-line-remove': line.startsWith('-'),
               'diff-line-header': line.startsWith('@@'),
               'diff-line-info': line.startsWith('---') || line.startsWith('+++'),
             }">
          <span class="diff-line-num">{{ li + 1 }}</span>
          <span class="diff-line-prefix">{{ line.charAt(0) }}</span>
          <span class="diff-line-text">{{ line.substring(1) }}</span>
        </div>
      </div>
    </div>
    <!-- 纯文本 diff 回退 -->
    <div v-if="diffBlocks.length === 0 && diffText" class="diff-raw">
      <pre><code>{{ diffText }}</code></pre>
    </div>
    <div v-if="!diffBlocks.length && !diffText" class="diff-empty">
      <el-empty description="无差异内容" :image-size="60" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Document } from '@element-plus/icons-vue'

interface DiffLine {
  type: 'add' | 'remove' | 'header' | 'info'
  content: string
}

interface FileDiff {
  filename: string
  status: 'added' | 'removed' | 'modified'
  additions: number
  deletions: number
  lines: string[]
}

const props = defineProps<{
  diffBlocks?: FileDiff[]
  diffText?: string
  rawDiff?: string
}>()

// 处理原始 diff 字符串（前端解析 unified diff）
const parsedDiff = computed(() => {
  if (props.diffBlocks && props.diffBlocks.length > 0) {
    return props.diffBlocks
  }
  if (props.rawDiff) {
    return parseUnifiedDiff(props.rawDiff)
  }
  return []
})

function parseUnifiedDiff(diff: string): FileDiff[] {
  const files: FileDiff[] = []
  let currentFile: FileDiff | null = null

  for (const line of diff.split('\n')) {
    if (line.startsWith('--- a/')) {
      // 前面的文件结束
      if (currentFile && currentFile.lines.length > 0) {
        files.push(currentFile)
      }
      currentFile = {
        filename: line.substring(6),
        status: 'modified',
        additions: 0,
        deletions: 0,
        lines: [line],
      }
    } else if (line.startsWith('+++ b/')) {
      if (currentFile) {
        currentFile.filename = line.substring(6)
        currentFile.lines.push(line)
      }
    } else if (line.startsWith('@@')) {
      if (currentFile) {
        currentFile.lines.push(line)
      }
    } else if (line.startsWith('+')) {
      if (currentFile) {
        currentFile.lines.push(line)
        currentFile.additions++
      }
    } else if (line.startsWith('-')) {
      if (currentFile) {
        currentFile.lines.push(line)
        currentFile.deletions++
      }
    } else {
      if (currentFile) {
        currentFile.lines.push(line)
      }
    }
  }

  if (currentFile && currentFile.lines.length > 0) {
    files.push(currentFile)
  }

  return files
}
</script>

<style scoped>
.code-diff-view {
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  overflow: hidden;
  font-family: 'Fira Code', 'Consolas', 'Monaco', monospace;
  font-size: 13px;
}

.diff-file {
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.diff-file:last-child {
  border-bottom: none;
}

.diff-file-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--el-fill-color-light);
  border-bottom: 1px solid var(--el-border-color-lighter);
  font-size: 13px;
  font-weight: 500;
}

.diff-stats {
  margin-left: auto;
  font-size: 12px;
  font-weight: 600;
}

.diff-add {
  color: var(--el-color-success);
  margin-right: 6px;
}

.diff-remove {
  color: var(--el-color-danger);
}

.diff-content {
  overflow-x: auto;
}

.diff-line {
  display: flex;
  align-items: stretch;
  line-height: 1.6;
  min-height: 22px;
}

.diff-line-add {
  background: #e6ffed;
}

.diff-line-remove {
  background: #ffeef0;
}

.diff-line-header {
  background: #f0f0f0;
  color: #666;
  font-weight: 500;
}

.diff-line-info {
  background: #f8f8f8;
  color: #999;
}

.diff-line-num {
  min-width: 32px;
  text-align: right;
  padding: 0 8px;
  color: #999;
  user-select: none;
  border-right: 1px solid var(--el-border-color-lighter);
}

.diff-line-prefix {
  min-width: 20px;
  text-align: center;
  color: #666;
  font-weight: 600;
}

.diff-line-text {
  padding-left: 8px;
  white-space: pre;
}

.diff-raw {
  padding: 12px;
  overflow-x: auto;
}

.diff-raw pre {
  margin: 0;
}

.diff-empty {
  padding: 20px;
}
</style>
