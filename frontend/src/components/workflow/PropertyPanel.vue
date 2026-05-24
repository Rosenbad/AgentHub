<template>
  <div class="property-panel" :class="{ collapsed }" :style="{ width: collapsed ? '40px' : width + 'px' }">
    <div class="pp-header">
      <span v-if="!collapsed" class="pp-title">属性面板</span>
      <el-button text @click="$emit('toggleCollapse')" class="pp-toggle-btn">
        <el-icon><component :is="collapsed ? DArrowLeft : DArrowRight" /></el-icon>
      </el-button>
    </div>
    <div v-if="!collapsed" class="pp-body">
      <template v-if="!selectedNode">
        <div class="pp-empty">
          <el-empty description="请在画布中选择一个节点" :image-size="80" />
        </div>
      </template>
      <template v-else>
        <div class="pp-form">
          <el-form label-width="80px" size="small">
            <el-form-item label="节点标签">
              <el-input v-model="localConfig.label" placeholder="节点显示名称" @change="emitUpdate" />
            </el-form-item>
          </el-form>

          <el-divider />

          <el-form label-width="80px" size="small">
            <template v-if="isAgent">
              <el-form-item label="Agent 类型">
                <el-select v-model="localConfig.agentType" placeholder="选择 Agent 类型" @change="emitUpdate">
                  <el-option label="代码生成" value="codeGen" />
                  <el-option label="代码审查" value="codeReview" />
                  <el-option label="部署" value="deploy" />
                  <el-option label="文档生成" value="doc" />
                  <el-option label="测试" value="test" />
                </el-select>
              </el-form-item>
              <el-form-item label="模型">
                <el-select v-model="localConfig.model" placeholder="选择模型" @change="emitUpdate">
                  <el-option label="GPT-4o" value="gpt-4o" />
                  <el-option label="GPT-4" value="gpt-4" />
                  <el-option label="GPT-3.5-Turbo" value="gpt-3.5-turbo" />
                  <el-option label="DeepSeek-Chat" value="deepseek-chat" />
                  <el-option label="Claude-3-Opus" value="claude-3-opus" />
                </el-select>
              </el-form-item>
              <el-form-item label="提示模板">
                <el-input
                  v-model="localConfig.promptTemplate"
                  type="textarea"
                  :rows="4"
                  placeholder="输入提示词模板..."
                  @change="emitUpdate"
                />
              </el-form-item>
              <el-form-item label="输出格式">
                <el-radio-group v-model="localConfig.outputFormat" @change="emitUpdate">
                  <el-radio value="json">JSON</el-radio>
                  <el-radio value="text">文本</el-radio>
                  <el-radio value="markdown">Markdown</el-radio>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="超时(s)">
                <el-input-number v-model="localConfig.timeoutSeconds" :min="1" :max="600" @change="emitUpdate" />
              </el-form-item>
              <el-form-item label="失败重试">
                <el-switch v-model="localConfig.retryEnabled" @change="emitUpdate" />
              </el-form-item>
              <el-form-item v-if="localConfig.retryEnabled" label="重试次数">
                <el-input-number v-model="localConfig.retryCount" :min="1" :max="10" @change="emitUpdate" />
              </el-form-item>
            </template>

            <template v-if="selectedNode.data?.type === 'httpRequest'">
              <el-form-item label="请求方法">
                <el-select v-model="localConfig.httpMethod" placeholder="选择方法" @change="emitUpdate">
                  <el-option label="GET" value="GET" />
                  <el-option label="POST" value="POST" />
                  <el-option label="PUT" value="PUT" />
                  <el-option label="DELETE" value="DELETE" />
                </el-select>
              </el-form-item>
              <el-form-item label="请求 URL">
                <el-input v-model="localConfig.httpUrl" placeholder="https://..." @change="emitUpdate" />
              </el-form-item>
              <el-form-item label="Headers">
                <el-input
                  v-model="localConfig.httpHeaders"
                  type="textarea"
                  :rows="3"
                  placeholder='{"Content-Type": "application/json"}'
                  @change="emitUpdate"
                />
              </el-form-item>
              <el-form-item label="Body">
                <el-input
                  v-model="localConfig.httpBody"
                  type="textarea"
                  :rows="4"
                  placeholder="请求体内容..."
                  @change="emitUpdate"
                />
              </el-form-item>
            </template>

            <template v-if="selectedNode.data?.type === 'codeExecute'">
              <el-form-item label="语言">
                <el-select v-model="localConfig.codeLanguage" placeholder="选择语言" @change="emitUpdate">
                  <el-option label="Python" value="python" />
                  <el-option label="JavaScript" value="javascript" />
                  <el-option label="Bash" value="bash" />
                </el-select>
              </el-form-item>
              <el-form-item label="代码">
                <el-input
                  v-model="localConfig.codeContent"
                  type="textarea"
                  :rows="8"
                  placeholder="在此输入代码..."
                  class="code-textarea"
                  @change="emitUpdate"
                />
              </el-form-item>
            </template>

            <template v-if="selectedNode.data?.type === 'fileOperation'">
              <el-form-item label="操作">
                <el-select v-model="localConfig.fileOperation" placeholder="选择操作" @change="emitUpdate">
                  <el-option label="读取" value="read" />
                  <el-option label="写入" value="write" />
                  <el-option label="删除" value="delete" />
                </el-select>
              </el-form-item>
              <el-form-item label="文件路径">
                <el-input v-model="localConfig.filePath" placeholder="/path/to/file" @change="emitUpdate" />
              </el-form-item>
            </template>

            <template v-if="selectedNode.data?.type === 'condition'">
              <el-form-item label="条件表达式">
                <el-input
                  v-model="localConfig.conditionExpression"
                  type="textarea"
                  :rows="3"
                  placeholder="例如: output.score > 80"
                  @change="emitUpdate"
                />
              </el-form-item>
              <el-divider content-position="left">分支配置</el-divider>
              <div class="branch-list">
                <div v-for="(branch, idx) in localConfig.branches" :key="idx" class="branch-item">
                  <div class="branch-header">
                    <span>分支 {{ idx + 1 }}</span>
                    <el-button text type="danger" size="small" @click="removeBranch(idx)">
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </div>
                  <el-input v-model="branch.label" placeholder="分支标签" size="small" class="branch-input" @change="emitUpdate" />
                  <el-input v-model="branch.expression" placeholder="分支条件" size="small" class="branch-input" @change="emitUpdate" />
                  <el-input v-model="branch.targetNodeId" placeholder="目标节点 ID" size="small" class="branch-input" @change="emitUpdate" />
                </div>
                <el-button size="small" text type="primary" @click="addBranch">+ 添加分支</el-button>
              </div>
            </template>

            <template v-if="selectedNode.data?.type === 'loop'">
              <el-form-item label="最大迭代">
                <el-input-number v-model="localConfig.loopMaxIterations" :min="1" :max="1000" @change="emitUpdate" />
              </el-form-item>
              <el-form-item label="循环条件">
                <el-input v-model="localConfig.loopCondition" placeholder="例如: item != null" @change="emitUpdate" />
              </el-form-item>
            </template>

            <template v-if="selectedNode.data?.type === 'parallel'">
              <el-form-item label="并行分支数">
                <el-input-number v-model="localConfig.parallelBranches" :min="2" :max="10" @change="emitUpdate" />
              </el-form-item>
            </template>

            <template v-if="isTrigger">
              <template v-if="selectedNode.data?.type === 'cronTrigger'">
                <el-form-item label="Cron 表达式">
                  <el-input v-model="localConfig.cronExpression" placeholder="0 0 * * *" @change="emitUpdate" />
                </el-form-item>
              </template>
              <template v-if="selectedNode.data?.type === 'webhookTrigger'">
                <el-form-item label="Webhook 路径">
                  <el-input v-model="localConfig.webhookPath" placeholder="/api/webhook/..." @change="emitUpdate" />
                </el-form-item>
              </template>
            </template>
          </el-form>

          <el-divider />

          <div class="pp-danger-zone">
            <el-button type="danger" size="small" @click="handleDelete" plain>
              <el-icon><Delete /></el-icon>
              删除节点
            </el-button>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, computed, watch } from 'vue'
import { DArrowLeft, DArrowRight, Delete } from '@element-plus/icons-vue'
import type { WfNodeConfig, WfBranchCondition } from '@/constants/workflowNodes'

const props = withDefaults(defineProps<{
  collapsed?: boolean
  width?: number
  selectedNode?: any | null
}>(), {
  collapsed: false,
  width: 280,
  selectedNode: null,
})

const emit = defineEmits<{
  toggleCollapse: []
  updateConfig: [nodeId: string, config: object]
  deleteNode: [nodeId: string]
}>()

const localConfig = reactive<WfNodeConfig>({
  label: '',
  agentType: 'codeGen',
  model: 'gpt-4o',
  promptTemplate: '',
  outputFormat: 'text',
  timeoutSeconds: 60,
  retryCount: 3,
  retryEnabled: false,
  conditionExpression: '',
  branches: [],
  httpMethod: 'GET',
  httpUrl: '',
  httpHeaders: undefined,
  httpBody: '',
  codeLanguage: 'python',
  codeContent: '',
  fileOperation: 'read',
  filePath: '',
  loopMaxIterations: 10,
  loopCondition: '',
  parallelBranches: 3,
  cronExpression: '',
  webhookPath: '',
})

const nodeType = computed(() => {
  if (!props.selectedNode) return ''
  return props.selectedNode.data?.type || props.selectedNode.type || ''
})

const isAgent = computed(() => {
  if (!props.selectedNode) return false
  const t = props.selectedNode.data?.type || props.selectedNode.type
  const agentTypes = ['codeGenAgent', 'codeReviewAgent', 'deployAgent', 'docAgent', 'testAgent']
  return agentTypes.includes(t)
})

const isTrigger = computed(() => {
  if (!props.selectedNode) return false
  const t = props.selectedNode.data?.type || props.selectedNode.type
  const triggerTypes = ['manualTrigger', 'cronTrigger', 'webhookTrigger']
  return triggerTypes.includes(t)
})

watch(() => props.selectedNode, (node) => {
  if (!node) {
    Object.assign(localConfig, {
      label: '',
      agentType: 'codeGen',
      model: 'gpt-4o',
      promptTemplate: '',
      outputFormat: 'text',
      timeoutSeconds: 60,
      retryCount: 3,
      retryEnabled: false,
      conditionExpression: '',
      branches: [],
      httpMethod: 'GET',
      httpUrl: '',
      httpHeaders: undefined,
      httpBody: '',
      codeLanguage: 'python',
      codeContent: '',
      fileOperation: 'read',
      filePath: '',
      loopMaxIterations: 10,
      loopCondition: '',
      parallelBranches: 3,
      cronExpression: '',
      webhookPath: '',
    })
    return
  }
  const config = node.config || node.data?.config || {}
  Object.assign(localConfig, {
    label: config.label || node.label || '',
    agentType: config.agentType || 'codeGen',
    model: config.model || 'gpt-4o',
    promptTemplate: config.promptTemplate || '',
    outputFormat: config.outputFormat || 'text',
    timeoutSeconds: config.timeoutSeconds ?? 60,
    retryCount: config.retryCount ?? 3,
    retryEnabled: config.retryEnabled ?? false,
    conditionExpression: config.conditionExpression || '',
    branches: config.branches ? [...config.branches] : [],
    httpMethod: config.httpMethod || 'GET',
    httpUrl: config.httpUrl || '',
    httpHeaders: config.httpHeaders,
    httpBody: config.httpBody || '',
    codeLanguage: config.codeLanguage || 'python',
    codeContent: config.codeContent || '',
    fileOperation: config.fileOperation || 'read',
    filePath: config.filePath || '',
    loopMaxIterations: config.loopMaxIterations ?? 10,
    loopCondition: config.loopCondition || '',
    parallelBranches: config.parallelBranches ?? 3,
    cronExpression: config.cronExpression || '',
    webhookPath: config.webhookPath || '',
  })
}, { immediate: true })

function emitUpdate() {
  if (!props.selectedNode) return
  const config = { ...localConfig }
  if (config.httpHeaders === undefined) {
    delete (config as any).httpHeaders
  }
  emit('updateConfig', props.selectedNode.id, config)
}

function handleDelete() {
  if (!props.selectedNode) return
  emit('deleteNode', props.selectedNode.id)
}

function addBranch() {
  localConfig.branches = [...(localConfig.branches || []), { label: '', expression: '', targetNodeId: '' }]
  emitUpdate()
}

function removeBranch(idx: number) {
  const branches = [...(localConfig.branches || [])]
  branches.splice(idx, 1)
  localConfig.branches = branches
  emitUpdate()
}
</script>

<style scoped>
.property-panel {
  height: 100%;
  background: #fafbfc;
  border-left: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: width 0.2s ease;
  flex-shrink: 0;
}

.property-panel.collapsed {
  align-items: center;
}

.pp-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
  min-height: 44px;
}

.pp-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.pp-toggle-btn {
  padding: 4px;
}

.pp-body {
  flex: 1;
  overflow-y: auto;
}

.pp-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  padding: 20px;
}

.pp-form {
  padding: 12px;
}

.code-textarea :deep(textarea) {
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
}

.branch-list {
  padding: 0 0 8px 0;
}

.branch-item {
  padding: 8px;
  margin-bottom: 8px;
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
}

.branch-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 500;
  color: #606266;
  margin-bottom: 6px;
}

.branch-input {
  margin-bottom: 6px;
}

.branch-input:last-child {
  margin-bottom: 0;
}

.pp-danger-zone {
  padding: 0 12px 12px;
}

.pp-danger-zone .el-button {
  width: 100%;
}
</style>