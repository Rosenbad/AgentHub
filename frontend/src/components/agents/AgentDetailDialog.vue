<template>
  <el-dialog
    :model-value="visible"
    :title="dialogTitle"
    width="680px"
    @update:model-value="$emit('update:visible', $event)"
  >
    <template v-if="isInternal && internalData">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="详情" name="info">
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="类型标识">
              <el-tag size="small" :color="color" effect="dark">{{ agentType }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="类名">{{ internalData.class }}</el-descriptions-item>
            <el-descriptions-item label="说明">
              <pre class="detail-doc">{{ internalData.doc || '无描述' }}</pre>
            </el-descriptions-item>
            <el-descriptions-item label="能力标签">
              <div class="detail-tags">
                <el-tag v-for="cap in internalData.capabilities" :key="cap" size="small" type="info" effect="plain">
                  {{ cap }}
                </el-tag>
                <span v-if="!internalData.capabilities?.length" class="no-data">无</span>
              </div>
            </el-descriptions-item>
            <el-descriptions-item label="适用场景">
              <span v-if="internalData.use_cases?.length">{{ internalData.use_cases.join('、') }}</span>
              <span v-else class="no-data">无</span>
            </el-descriptions-item>
          </el-descriptions>
        </el-tab-pane>

        <el-tab-pane label="统计" name="stats">
          <div v-if="internalData.stats" class="stats-tab">
            <div class="stats-grid">
              <div class="stat-block">
                <div class="stat-block-label">调用次数</div>
                <div class="stat-block-value">{{ internalData.stats.call_count.toLocaleString() }}</div>
              </div>
              <div class="stat-block">
                <div class="stat-block-label">成功率</div>
                <div class="stat-block-value">
                  <el-progress
                    :percentage="Math.round(internalData.stats.success_rate * 100)"
                    :color="successRateColor(internalData.stats.success_rate)"
                    :stroke-width="16"
                  />
                </div>
              </div>
              <div class="stat-block">
                <div class="stat-block-label">平均耗时</div>
                <div class="stat-block-value">{{ formatDuration(internalData.stats.avg_duration_ms) }}</div>
              </div>
              <div class="stat-block">
                <div class="stat-block-label">Token 消耗</div>
                <div class="stat-block-value">{{ formatTokens(internalData.stats.token_usage) }}</div>
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无统计数据" :image-size="60" />
        </el-tab-pane>

        <el-tab-pane label="配置" name="config">
          <div v-if="internalData.config_schema && Object.keys(internalData.config_schema).length > 0">
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item
                v-for="(val, key) in internalData.config_schema"
                :key="key"
                :label="String(key)"
              >
                <code class="config-value">{{ JSON.stringify(val, null, 2) }}</code>
              </el-descriptions-item>
            </el-descriptions>
          </div>
          <el-empty v-else description="暂无配置信息" :image-size="60" />
        </el-tab-pane>

        <el-tab-pane label="模型绑定" name="binding">
          <div class="binding-tab">
            <p class="tab-desc">为此 Agent 指定模型服务。未绑定时使用全局默认配置。</p>
            <el-form label-width="100px" size="small">
              <el-form-item label="模型服务">
                <el-select
                  v-model="bindingForm.model_service_id"
                  placeholder="选择模型服务"
                  clearable
                  style="width: 100%"
                >
                  <el-option
                    v-for="svc in modelServices"
                    :key="svc.id"
                    :label="svc.display_name || svc.name"
                    :value="svc.id"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="覆盖模型">
                <el-input
                  v-model="bindingForm.override_model"
                  placeholder="可选，留空使用服务默认模型"
                />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" size="small" @click="handleSaveBinding" :loading="bindingSaving">
                  保存绑定
                </el-button>
                <el-button size="small" @click="handleUnbindBinding" :disabled="!bindingForm.has_binding">
                  解除绑定
                </el-button>
              </el-form-item>
            </el-form>
          </div>
        </el-tab-pane>

        <el-tab-pane label="LLM 配置" name="llm">
          <div class="llm-tab">
            <p class="tab-desc">配置此 Agent 的 API 连接参数。留空则使用默认值。保存在浏览器本地存储中。</p>
            <div class="llm-status">
              <el-tag
                v-if="llmStatus === 'customized'"
                size="small"
                type="warning"
                effect="light"
              >已自定义</el-tag>
              <el-tag v-else size="small" type="info" effect="light">默认配置</el-tag>
            </div>
            <el-form :model="llmForm" label-width="100px" size="small" class="llm-form">
              <el-form-item label="API 地址">
                <el-input v-model="llmForm.base_url" placeholder="http://localhost:11434" style="max-width: 400px" />
                <div class="form-hint">Ollama: http://localhost:11434 | OpenAI: https://api.openai.com/v1</div>
              </el-form-item>
              <el-form-item label="模型名称">
                <el-input v-model="llmForm.model" placeholder="qwen3.5:9b / gpt-4o" style="max-width: 320px" />
                <div class="form-hint">留空则使用后端默认模型</div>
              </el-form-item>
              <el-form-item label="API Key">
                <el-input v-model="llmForm.api_key" placeholder="sk-..." show-password style="max-width: 400px" />
                <div class="form-hint">云端 API 需要填写密钥</div>
              </el-form-item>
              <el-form-item label="Temperature">
                <el-slider v-model="llmForm.temperature" :min="0" :max="2" :step="0.1" show-input style="max-width: 380px" />
                <div class="form-hint">0=确定性，2=最大创造性</div>
              </el-form-item>
              <el-form-item label="最大 Token">
                <el-input-number v-model="llmForm.max_tokens" :min="64" :max="128000" :step="256" style="max-width: 200px" />
              </el-form-item>
              <el-form-item label="超时(秒)">
                <el-input-number v-model="llmForm.timeout" :min="5" :max="600" :step="10" style="max-width: 200px" />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" size="small" @click="handleSaveLlm">保存</el-button>
                <el-button size="small" @click="handleResetLlm">重置为默认</el-button>
              </el-form-item>
            </el-form>
          </div>
        </el-tab-pane>
      </el-tabs>
    </template>

    <template v-else-if="isExternal && externalData">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="详情" name="info">
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="名称">{{ externalData.name }}</el-descriptions-item>
            <el-descriptions-item label="适配器类型">
              <el-tag size="small" type="primary" effect="plain">{{ externalData.adapter_type }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="CLI 路径">
              <code>{{ externalData.cli_path || '默认' }}</code>
            </el-descriptions-item>
            <el-descriptions-item label="工作目录">
              <code>{{ externalData.working_dir || '默认' }}</code>
            </el-descriptions-item>
            <el-descriptions-item label="描述">{{ externalData.description || '无' }}</el-descriptions-item>
            <el-descriptions-item label="技能标签">
              <div class="detail-tags">
                <el-tag v-for="tag in externalData.skill_tags" :key="tag" size="small" type="info" effect="plain">
                  {{ tag }}
                </el-tag>
                <span v-if="!externalData.skill_tags?.length" class="no-data">无</span>
              </div>
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="externalData.status === 'online' ? 'success' : 'info'" size="small">
                {{ externalData.status || '未知' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ externalData.created_at }}</el-descriptions-item>
          </el-descriptions>
        </el-tab-pane>

        <el-tab-pane label="操作" name="actions">
          <div class="ext-actions">
            <el-button type="primary" @click="$emit('test')">
              <el-icon><Connection /></el-icon>
              测试连接
            </el-button>
            <el-button @click="$emit('edit')">
              <el-icon><Edit /></el-icon>
              编辑配置
            </el-button>
            <el-button type="danger" plain @click="$emit('delete')">
              <el-icon><Delete /></el-icon>
              删除
            </el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </template>

    <div v-else v-loading="loading" style="padding: 40px" />

    <template #footer>
      <el-button @click="$emit('update:visible', false)">关闭</el-button>
      <el-button v-if="isInternal" type="primary" @click="$emit('playground')" :disabled="!agentType">
        <el-icon><Promotion /></el-icon>
        Playground
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Connection, Edit, Delete, Promotion } from '@element-plus/icons-vue'
import { useSettingsStore } from '@/stores/settings'
import * as api from '@/api'
import type { AgentDetailEnhanced, ExternalAgent, ModelService, AgentModelBinding, AgentApiConfig } from '@/types'

const props = defineProps<{
  visible: boolean
  agentType: string
  isInternal: boolean
  isExternal: boolean
  internalData: AgentDetailEnhanced | null
  externalData: ExternalAgent | null
  loading: boolean
  color: string
  modelServices: ModelService[]
  agentBinding: AgentModelBinding | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  playground: []
  test: []
  edit: []
  delete: []
  'binding-updated': []
}>()

const settingsStore = useSettingsStore()
const activeTab = ref('info')
const dialogTitle = ref('')

// ===== Model Binding =====
const bindingSaving = ref(false)
const bindingForm = reactive({
  model_service_id: '',
  override_model: '',
  has_binding: false,
})

watch(() => props.visible, (val) => {
  if (val) {
    activeTab.value = 'info'
    dialogTitle.value = props.isInternal ? `Agent: ${props.agentType}` : `外部 Agent: ${props.externalData?.name || ''}`
    // Sync binding form
    bindingForm.model_service_id = props.agentBinding?.model_service_id || ''
    bindingForm.override_model = props.agentBinding?.override_model || ''
    bindingForm.has_binding = !!props.agentBinding
    // Sync LLM config
    loadLlmConfig()
  }
})

async function handleSaveBinding() {
  if (!bindingForm.model_service_id) {
    ElMessage.warning('请选择模型服务')
    return
  }
  bindingSaving.value = true
  try {
    await api.upsertAgentModelBinding(props.agentType, {
      agent_type: props.agentType,
      model_service_id: bindingForm.model_service_id,
      override_model: bindingForm.override_model,
    })
    bindingForm.has_binding = true
    ElMessage.success('绑定已保存')
    emit('binding-updated')
  } catch {
    ElMessage.error('保存绑定失败')
  } finally {
    bindingSaving.value = false
  }
}

async function handleUnbindBinding() {
  try {
    await api.deleteAgentModelBinding(props.agentType)
    bindingForm.model_service_id = ''
    bindingForm.override_model = ''
    bindingForm.has_binding = false
    ElMessage.success('已解除绑定')
    emit('binding-updated')
  } catch {
    ElMessage.error('解除绑定失败')
  }
}

// ===== LLM Config =====
const llmForm = reactive<AgentApiConfig>({
  base_url: '',
  model: '',
  api_key: '',
  temperature: 0.7,
  max_tokens: 4096,
  timeout: 120,
})

const llmStatus = computed(() => {
  return settingsStore.agentApiConfigs[props.agentType] ? 'customized' : 'default'
})

function loadLlmConfig() {
  const config = settingsStore.getAgentApiConfig(props.agentType)
  llmForm.base_url = config.base_url
  llmForm.model = config.model
  llmForm.api_key = config.api_key
  llmForm.temperature = config.temperature
  llmForm.max_tokens = config.max_tokens
  llmForm.timeout = config.timeout
}

function handleSaveLlm() {
  settingsStore.setAgentApiConfig(props.agentType, { ...llmForm })
  ElMessage.success(`已保存 ${props.agentType} 的 API 配置`)
}

function handleResetLlm() {
  settingsStore.resetAgentApiConfig(props.agentType)
  loadLlmConfig()
  ElMessage.success(`已恢复 ${props.agentType} 的默认配置`)
}

// ===== Helpers =====
function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

function formatTokens(count: number): string {
  if (count >= 1000000) return `${(count / 1000000).toFixed(1)}M`
  if (count >= 1000) return `${(count / 1000).toFixed(1)}K`
  return String(count)
}

function successRateColor(rate: number): string {
  if (rate >= 0.95) return '#67c23a'
  if (rate >= 0.8) return '#e6a23c'
  return '#f56c6c'
}
</script>

<style scoped>
.detail-doc {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.no-data {
  color: var(--cn-border, #d9d0c1);
  font-size: 13px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.stat-block {
  padding: 12px;
  background: var(--cn-paper, linear-gradient(135deg, #faf6f0 0%, #fff 100%));
  border-radius: 8px;
  border: 1px solid var(--cn-border-light, #e8e0d4);
}

.stat-block-label {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  margin-bottom: 6px;
}

.stat-block-value {
  font-size: 18px;
  font-weight: 700;
  color: var(--cn-ink, #2c2c2c);
  font-variant-numeric: tabular-nums;
}

.config-value {
  font-size: 12px;
  word-break: break-all;
}

.ext-actions {
  display: flex;
  gap: 12px;
  padding: 20px 0;
}

.binding-tab {
  padding: 8px 0;
}

.tab-desc {
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  margin: 0 0 16px;
}

.llm-tab {
  padding: 8px 0;
}

.llm-status {
  margin-bottom: 12px;
}

.llm-form {
  padding: 0;
}

.form-hint {
  font-size: 11px;
  color: var(--cn-ink-light, #5a5a5a);
  margin-top: 2px;
}

/* ===== Dark Mode ===== */
.app-dark .stat-block {
  background: var(--cn-paper) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .stat-block-label {
  color: var(--cn-ink-light) !important;
}

.app-dark .stat-block-value {
  color: var(--cn-ink) !important;
}

.app-dark .config-value {
  color: var(--cn-ink-light) !important;
}

.app-dark .tab-desc {
  color: var(--cn-ink-light) !important;
}

.app-dark .form-hint {
  color: var(--cn-ink-light) !important;
}

.app-dark .no-data {
  color: var(--cn-ink-light) !important;
}
</style>
