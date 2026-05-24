<template>
  <div class="model-service-section">
    <div class="section-header">
      <span class="section-title">模型服务</span>
      <el-tag size="small" type="info">{{ services.length }} 个服务</el-tag>
      <el-button size="small" @click="$emit('refresh')" :loading="loading" style="margin-left: auto">
        <el-icon><Refresh /></el-icon>
      </el-button>
      <el-button type="primary" size="small" @click="openAdd">
        <el-icon><Plus /></el-icon> 添加
      </el-button>
    </div>

    <div v-if="services.length === 0 && !loading" class="empty-block">
      <el-empty description="暂无模型服务" :image-size="48" />
    </div>

    <div v-else class="service-cards">
      <div v-for="svc in services" :key="svc.id" class="service-card">
        <div class="svc-top">
          <span class="svc-name">{{ svc.display_name }}</span>
          <el-tag size="small" :type="svc.service_type === 'ollama' ? 'success' : svc.service_type === 'anthropic' ? 'danger' : 'warning'" effect="plain">
            {{ svc.service_type === 'ollama' ? 'Ollama' : svc.service_type === 'anthropic' ? 'Anthropic' : 'OpenAI 兼容' }}
          </el-tag>
        </div>
        <div class="svc-meta">
          <span class="svc-url">{{ svc.base_url }}</span>
          <el-tag v-if="svc.default_model" size="small" type="info" effect="plain">{{ svc.default_model }}</el-tag>
        </div>
        <div v-if="svc.description" class="svc-desc">{{ svc.description }}</div>
        <div class="svc-actions">
          <el-button size="small" text type="primary" @click="openEdit(svc)">编辑</el-button>
          <el-button size="small" text type="danger" @click="handleDelete(svc.id)">删除</el-button>
        </div>
      </div>
    </div>

    <!-- 添加/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑模型服务' : '添加模型服务'"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form :model="form" label-position="top" size="small">
        <!-- 服务商预设（仅添加模式） -->
        <el-form-item v-if="!editing" label="选择服务商">
          <div class="provider-grid">
            <div
              v-for="p in providerPresets"
              :key="p.id"
              class="provider-card"
              :class="{ active: selectedProvider === p.id }"
              @click="selectProvider(p)"
            >
              <span class="provider-icon">{{ p.icon }}</span>
              <span class="provider-label">{{ p.label }}</span>
            </div>
          </div>
        </el-form-item>

        <el-form-item label="标识名称" required>
          <el-input v-model="form.name" placeholder="例如：local-ollama" :disabled="!!editing" />
        </el-form-item>
        <el-form-item label="显示名称" required>
          <el-input v-model="form.display_name" placeholder="例如：本地 Ollama" />
        </el-form-item>
        <el-form-item label="服务类型" required>
          <el-select v-model="form.service_type" style="width: 100%">
            <el-option label="Ollama (本地)" value="ollama" />
            <el-option label="OpenAI 兼容 API" value="openai_compatible" />
            <el-option label="Anthropic (Claude)" value="anthropic" />
          </el-select>
        </el-form-item>
        <el-form-item label="API 地址" required>
          <el-input v-model="form.base_url" placeholder="http://localhost:11434" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="form.api_key" placeholder="云端 API 需要填写密钥" show-password />
        </el-form-item>
        <el-form-item label="默认模型">
          <div style="display: flex; gap: 8px; width: 100%">
            <el-select
              v-model="form.default_model"
              filterable
              allow-create
              placeholder="输入或选择模型"
              style="flex: 1"
              :loading="modelsLoading"
            >
              <el-option
                v-for="m in availableModels"
                :key="m"
                :label="m"
                :value="m"
              />
            </el-select>
            <el-button
              :icon="Refresh"
              :loading="modelsLoading"
              @click="fetchModels"
              title="从远程服务获取可用模型列表"
            />
          </div>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="可选" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSave" :disabled="!form.name.trim() || !form.display_name.trim() || !form.base_url.trim()">
          {{ editing ? '保存' : '添加' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import * as api from '@/api'
import type { ModelService } from '@/types'

defineProps<{
  services: ModelService[]
  loading: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

interface ProviderPreset {
  id: string
  label: string
  icon: string
  name: string
  display_name: string
  service_type: 'ollama' | 'openai_compatible' | 'anthropic'
  base_url: string
  default_model: string
  suggested_models: string[]
}

const providerPresets: ProviderPreset[] = [
  {
    id: 'ollama',
    label: 'Ollama',
    icon: '🦙',
    name: 'local-ollama',
    display_name: '本地 Ollama',
    service_type: 'ollama',
    base_url: 'http://localhost:11434',
    default_model: 'qwen3:8b',
    suggested_models: ['qwen3:8b', 'qwen3:14b', 'llama3.1:8b', 'deepseek-r1:8b', 'mistral:7b'],
  },
  {
    id: 'openai',
    label: 'OpenAI',
    icon: '🤖',
    name: 'openai',
    display_name: 'OpenAI',
    service_type: 'openai_compatible',
    base_url: 'https://api.openai.com',
    default_model: 'gpt-4o',
    suggested_models: ['gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo', 'gpt-3.5-turbo', 'o1-mini'],
  },
  {
    id: 'deepseek',
    label: 'DeepSeek',
    icon: '🔮',
    name: 'deepseek',
    display_name: 'DeepSeek',
    service_type: 'openai_compatible',
    base_url: 'https://api.deepseek.com',
    default_model: 'deepseek-chat',
    suggested_models: ['deepseek-chat', 'deepseek-reasoner'],
  },
  {
    id: 'anthropic',
    label: 'Claude',
    icon: '🧠',
    name: 'anthropic',
    display_name: 'Anthropic (Claude)',
    service_type: 'anthropic',
    base_url: 'https://api.anthropic.com',
    default_model: 'claude-sonnet-4-20250514',
    suggested_models: ['claude-opus-4-20250514', 'claude-sonnet-4-20250514', 'claude-haiku-4-20250514', 'claude-3-5-sonnet-20241022'],
  },
  {
    id: 'mimo',
    label: 'MiMo',
    icon: '📱',
    name: 'mimo',
    display_name: '小米 MiMo',
    service_type: 'anthropic',
    base_url: 'https://token-plan-cn.xiaomimimo.com/anthropic',
    default_model: 'mimo-v2.5-pro',
    suggested_models: ['mimo-v2.5-pro'],
  },
  {
    id: 'qwen',
    label: '通义千问',
    icon: '☁️',
    name: 'qwen',
    display_name: '通义千问 (阿里云)',
    service_type: 'openai_compatible',
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode',
    default_model: 'qwen-plus',
    suggested_models: ['qwen-plus', 'qwen-turbo', 'qwen-max', 'qwen-long'],
  },
  {
    id: 'custom',
    label: '自定义',
    icon: '⚙️',
    name: '',
    display_name: '',
    service_type: 'openai_compatible',
    base_url: '',
    default_model: '',
    suggested_models: [],
  },
]

const dialogVisible = ref(false)
const editing = ref<ModelService | null>(null)
const availableModels = ref<string[]>([])
const modelsLoading = ref(false)
const selectedProvider = ref('')
const form = reactive({
  name: '',
  display_name: '',
  service_type: 'ollama' as 'ollama' | 'openai_compatible' | 'anthropic',
  base_url: 'http://localhost:11434',
  api_key: '',
  default_model: '',
  description: '',
})

function selectProvider(preset: ProviderPreset) {
  selectedProvider.value = preset.id
  form.name = preset.name
  form.display_name = preset.display_name
  form.service_type = preset.service_type
  form.base_url = preset.base_url
  form.default_model = preset.default_model
  availableModels.value = preset.suggested_models
}

function openAdd() {
  editing.value = null
  selectedProvider.value = ''
  form.name = ''
  form.display_name = ''
  form.service_type = 'ollama'
  form.base_url = 'http://localhost:11434'
  form.api_key = ''
  form.default_model = ''
  form.description = ''
  availableModels.value = []
  dialogVisible.value = true
}

function openEdit(svc: ModelService) {
  editing.value = svc
  selectedProvider.value = ''
  form.name = svc.name
  form.display_name = svc.display_name
  form.service_type = svc.service_type
  form.base_url = svc.base_url
  form.api_key = svc.api_key
  form.default_model = svc.default_model
  form.description = svc.description
  availableModels.value = []
  dialogVisible.value = true
}

async function fetchModels() {
  if (!editing.value) {
    ElMessage.warning('请先保存模型服务，再获取模型列表')
    return
  }
  modelsLoading.value = true
  try {
    const result = await api.fetchServiceModels(editing.value.id)
    availableModels.value = result.models
    if (result.models.length === 0) {
      ElMessage.info(result.hint || '该服务未返回模型列表，请手动输入模型名称')
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '获取模型列表失败')
  } finally {
    modelsLoading.value = false
  }
}

async function handleSave() {
  try {
    if (editing.value) {
      await api.updateModelService(editing.value.id, {
        display_name: form.display_name,
        service_type: form.service_type,
        base_url: form.base_url,
        api_key: form.api_key,
        default_model: form.default_model,
        description: form.description,
      })
      ElMessage.success('模型服务已更新')
    } else {
      await api.createModelService({
        name: form.name,
        display_name: form.display_name,
        service_type: form.service_type,
        base_url: form.base_url,
        api_key: form.api_key,
        default_model: form.default_model,
        description: form.description,
      })
      ElMessage.success('模型服务已添加')
    }
    dialogVisible.value = false
    emit('refresh')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

async function handleDelete(id: string) {
  try {
    await ElMessageBox.confirm('确定要删除此模型服务吗？关联的 Agent 绑定也会被删除。', '删除模型服务', { type: 'warning' })
    await api.deleteModelService(id)
    ElMessage.success('已删除')
    emit('refresh')
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}
</script>

<style scoped>
.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.empty-block {
  padding: 20px 0;
}

.service-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}

.service-card {
  padding: 14px;
  background: var(--cn-paper, rgba(255, 255, 255, 0.6));
  backdrop-filter: blur(12px) saturate(160%);
  -webkit-backdrop-filter: blur(12px) saturate(160%);
  border: 1px solid var(--cn-border, rgba(235, 238, 245, 0.5));
  border-radius: 10px;
  transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s;
}

.service-card:hover {
  border-color: rgba(192, 196, 204, 0.6);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
  transform: translateY(-1px);
}

.svc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.svc-name {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
}

.svc-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  margin-bottom: 4px;
}

.svc-url {
  color: #909399;
  font-family: monospace;
}

.svc-desc {
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}

.svc-actions {
  display: flex;
  gap: 4px;
  margin-top: 8px;
}

.provider-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  width: 100%;
}

.provider-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 10px 6px;
  border: 1px solid var(--cn-border, #e4e7ed);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  background: var(--cn-paper, #fff);
}

.provider-card:hover {
  border-color: #409eff;
  background: #ecf5ff;
}

.provider-card.active {
  border-color: #409eff;
  background: #ecf5ff;
  box-shadow: 0 0 0 1px #409eff;
}

.provider-icon {
  font-size: 22px;
  line-height: 1;
}

.provider-label {
  font-size: 11px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

/* ===== Dark Mode ===== */
.app-dark .section-title {
  color: var(--cn-ink) !important;
}

.app-dark .service-card {
  background: var(--cn-paper) !important;
  border-color: var(--cn-border) !important;
  backdrop-filter: none !important;
}

.app-dark .service-card:hover {
  border-color: var(--cn-vermilion) !important;
  box-shadow: 0 2px 12px rgba(232, 93, 78, 0.08) !important;
}

.app-dark .svc-name {
  color: var(--cn-ink) !important;
}

.app-dark .svc-url {
  color: var(--cn-ink-light) !important;
}

.app-dark .svc-desc {
  color: var(--cn-ink-light) !important;
}

.app-dark .provider-card {
  background: var(--cn-paper-dark) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .provider-card:hover {
  background: var(--cn-cloud) !important;
  border-color: var(--cn-indigo) !important;
}

.app-dark .provider-card.active {
  background: var(--cn-cloud) !important;
  border-color: var(--cn-indigo) !important;
  box-shadow: 0 0 0 1px var(--cn-indigo) !important;
}

.app-dark .provider-label {
  color: var(--cn-ink-light) !important;
}
</style>
