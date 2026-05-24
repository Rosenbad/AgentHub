<template>
  <div class="llm-config-section">
    <div class="section-header">
      <span class="section-title">LLM 配置</span>
      <el-tag size="small" type="info">{{ agentTypes.length }} 个 Agent</el-tag>
      <el-button size="small" @click="$emit('reload')" :loading="loading" style="margin-left: auto">
        <el-icon><Refresh /></el-icon> 刷新
      </el-button>
    </div>
    <p class="section-desc">为每个 Agent 配置独立的 API 连接参数。留空则使用默认值。配置保存在浏览器本地存储中。</p>

    <div v-if="agentTypes.length === 0 && !loading" class="empty-block">
      <el-empty description="暂无已注册的 Agent 类型" :image-size="48" />
    </div>

    <el-collapse v-else v-model="activePanels" class="llm-collapse">
      <el-collapse-item
        v-for="agent in agentTypes"
        :key="agent.type"
        :name="agent.type"
      >
        <template #title>
          <div class="llm-agent-header">
            <span class="llm-agent-type">{{ agent.type }}</span>
            <el-tag size="small" effect="plain" type="info">{{ agent.doc || '暂无描述' }}</el-tag>
            <el-tag
              v-if="getStatus(agent.type) === 'customized'"
              size="small"
              type="warning"
              effect="light"
            >已自定义</el-tag>
            <el-tag v-else size="small" type="info" effect="light">默认配置</el-tag>
          </div>
        </template>

        <el-form :model="getConfig(agent.type)" label-width="100px" size="small" class="llm-form">
          <el-form-item label="API 地址">
            <el-input v-model="getConfig(agent.type).base_url" placeholder="http://localhost:11434" style="max-width: 400px" />
            <div class="form-hint">Ollama: http://localhost:11434 | OpenAI: https://api.openai.com/v1</div>
          </el-form-item>
          <el-form-item label="模型名称">
            <el-input v-model="getConfig(agent.type).model" placeholder="qwen3.5:9b / gpt-4o" style="max-width: 320px" />
            <div class="form-hint">留空则使用后端默认模型</div>
          </el-form-item>
          <el-form-item label="API Key">
            <el-input v-model="getConfig(agent.type).api_key" placeholder="sk-..." show-password style="max-width: 400px" />
            <div class="form-hint">云端 API 需要填写密钥</div>
          </el-form-item>
          <el-form-item label="Temperature">
            <el-slider v-model="getConfig(agent.type).temperature" :min="0" :max="2" :step="0.1" show-input style="max-width: 380px" />
            <div class="form-hint">0=确定性，2=最大创造性</div>
          </el-form-item>
          <el-form-item label="最大 Token">
            <el-input-number v-model="getConfig(agent.type).max_tokens" :min="64" :max="128000" :step="256" style="max-width: 200px" />
          </el-form-item>
          <el-form-item label="超时(秒)">
            <el-input-number v-model="getConfig(agent.type).timeout" :min="5" :max="600" :step="10" style="max-width: 200px" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" size="small" @click="handleSave(agent.type)">保存</el-button>
            <el-button size="small" @click="handleReset(agent.type)">重置为默认</el-button>
          </el-form-item>
        </el-form>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useSettingsStore } from '@/stores/settings'
import type { AgentApiConfig } from '@/types'

defineProps<{
  agentTypes: Array<{ type: string; doc: string }>
  loading: boolean
}>()

defineEmits<{
  reload: []
}>()

const settingsStore = useSettingsStore()
const activePanels = ref<string[]>([])
const editingConfigs = ref<Record<string, AgentApiConfig>>({})

function getConfig(agentType: string): AgentApiConfig {
  if (!editingConfigs.value[agentType]) {
    editingConfigs.value[agentType] = { ...settingsStore.getAgentApiConfig(agentType) }
  }
  return editingConfigs.value[agentType]
}

function getStatus(agentType: string): 'customized' | 'default' {
  return settingsStore.agentApiConfigs[agentType] ? 'customized' : 'default'
}

function handleSave(agentType: string) {
  const config = editingConfigs.value[agentType]
  if (config) {
    settingsStore.setAgentApiConfig(agentType, { ...config })
    ElMessage.success(`已保存 ${agentType} 的 API 配置`)
  }
}

function handleReset(agentType: string) {
  settingsStore.resetAgentApiConfig(agentType)
  delete editingConfigs.value[agentType]
  ElMessage.success(`已恢复 ${agentType} 的默认配置`)
}
</script>

<style scoped>
.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.section-desc {
  font-size: 13px;
  color: #909399;
  margin: 0 0 12px;
}

.empty-block {
  padding: 20px 0;
}

.llm-collapse {
  border: none;
}

.llm-agent-header {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.llm-agent-type {
  font-weight: 600;
  text-transform: uppercase;
}

.llm-form {
  padding: 8px 0;
}

.form-hint {
  font-size: 11px;
  color: #c0c4cc;
  margin-top: 2px;
}

/* ===== Dark Mode ===== */
.app-dark .section-title {
  color: var(--cn-ink) !important;
}

.app-dark .section-desc {
  color: var(--cn-ink-light) !important;
}

.app-dark .form-hint {
  color: var(--cn-ink-light) !important;
}

.app-dark .llm-agent-type {
  color: var(--cn-ink) !important;
}
</style>
