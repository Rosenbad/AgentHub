<template>
  <el-dialog
    :model-value="visible"
    :title="editAgent ? '编辑外部 Agent' : '添加 Agent'"
    width="560px"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:visible', $event)"
  >
    <!-- 编辑模式：直接显示表单 -->
    <el-form v-if="editAgent" :model="form" label-position="top" size="small">
      <el-form-item label="Agent 名称" required>
        <el-input v-model="form.name" placeholder="例如：Claude Code 助手" />
      </el-form-item>
      <el-form-item label="适配器类型">
        <el-select v-model="form.adapter_type" style="width: 100%" disabled>
          <el-option label="Claude Code" value="claude_code" />
          <el-option label="Codex" value="codex" />
          <el-option label="自定义" value="custom" />
        </el-select>
      </el-form-item>
      <el-form-item label="CLI 路径">
        <el-input v-model="form.cli_path" placeholder="留空使用默认" />
        <div class="form-hint">CLI 可执行文件路径，需在系统 PATH 中或填写绝对路径</div>
      </el-form-item>
      <el-form-item label="工作目录">
        <el-input v-model="form.working_dir" placeholder="可选" />
      </el-form-item>
      <el-form-item label="API Key">
        <el-input v-model="form.api_key" placeholder="留空则不修改" show-password />
      </el-form-item>
      <el-form-item label="技能标签">
        <el-input v-model="skillTagsStr" placeholder="多个标签用逗号分隔" />
      </el-form-item>
      <el-form-item label="描述">
        <el-input v-model="form.description" type="textarea" :rows="2" placeholder="可选" />
      </el-form-item>
    </el-form>

    <!-- 创建模式：先选类型 -->
    <div v-else-if="!selectedType" class="type-selector">
      <div class="type-card" @click="selectedType = 'internal'">
        <div class="type-icon" style="background: #ecf5ff; color: #409eff">
          <el-icon :size="32"><Setting /></el-icon>
        </div>
        <div class="type-info">
          <h4>内部 Agent</h4>
          <p>系统内置的 Agent 类型，通过代码注册</p>
        </div>
      </div>
      <div class="type-card" @click="selectedType = 'external'">
        <div class="type-icon" style="background: #f0f9eb; color: #67c23a">
          <el-icon :size="32"><Monitor /></el-icon>
        </div>
        <div class="type-info">
          <h4>外部 Agent</h4>
          <p>通过 CLI 或 API 接入的外部 Agent</p>
        </div>
      </div>
    </div>

    <!-- 创建外部 Agent 表单 -->
    <el-form v-else-if="selectedType === 'external'" :model="form" label-position="top" size="small">
      <el-form-item label="Agent 名称" required>
        <el-input v-model="form.name" placeholder="例如：Claude Code 助手" />
      </el-form-item>
      <el-form-item label="适配器类型" required>
        <el-select v-model="form.adapter_type" style="width: 100%">
          <el-option label="Claude Code" value="claude_code" />
          <el-option label="Codex" value="codex" />
          <el-option label="自定义" value="custom" />
        </el-select>
      </el-form-item>
      <el-form-item label="CLI 路径">
        <el-input v-model="form.cli_path" placeholder="留空使用默认" />
      </el-form-item>
      <el-form-item label="工作目录">
        <el-input v-model="form.working_dir" placeholder="可选" />
      </el-form-item>
      <el-form-item label="API Key">
        <el-input v-model="form.api_key" placeholder="可选" show-password />
      </el-form-item>
      <el-form-item label="技能标签">
        <el-input v-model="skillTagsStr" placeholder="多个标签用逗号分隔" />
      </el-form-item>
      <el-form-item label="描述">
        <el-input v-model="form.description" type="textarea" :rows="2" placeholder="可选" />
      </el-form-item>
    </el-form>

    <div v-else class="internal-hint">
      <el-empty description="内部 Agent 通过代码注册，无法在此添加" :image-size="60">
        <el-button @click="selectedType = null">返回选择</el-button>
      </el-empty>
    </div>

    <template #footer>
      <el-button v-if="selectedType && !editAgent" @click="selectedType = null">返回</el-button>
      <el-button @click="$emit('update:visible', false)">取消</el-button>
      <el-button type="primary" @click="handleSubmit" :loading="submitting" :disabled="!canSubmit">
        {{ editAgent ? '保存修改' : '创建' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { Setting, Monitor } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as api from '@/api'
import type { ExternalAgent } from '@/types'

const props = defineProps<{
  visible: boolean
  editAgent?: ExternalAgent | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  created: []
  updated: []
}>()

const selectedType = ref<'internal' | 'external' | null>(null)
const submitting = ref(false)
const skillTagsStr = ref('')

const form = reactive({
  name: '',
  adapter_type: 'claude_code' as 'claude_code' | 'codex' | 'custom',
  cli_path: '',
  working_dir: '',
  api_key: '',
  description: '',
})

const canSubmit = computed(() => {
  if (props.editAgent) return form.name.trim().length > 0
  return selectedType.value === 'external' && form.name.trim().length > 0
})

watch(() => props.visible, (val) => {
  if (val) {
    if (props.editAgent) {
      // Edit mode: pre-fill
      selectedType.value = 'external'
      form.name = props.editAgent.name
      form.adapter_type = props.editAgent.adapter_type
      form.cli_path = props.editAgent.cli_path
      form.working_dir = props.editAgent.working_dir
      form.api_key = ''
      form.description = props.editAgent.description
      skillTagsStr.value = props.editAgent.skill_tags?.join(', ') || ''
    } else {
      // Create mode
      selectedType.value = null
      form.name = ''
      form.adapter_type = 'claude_code'
      form.cli_path = ''
      form.working_dir = ''
      form.api_key = ''
      form.description = ''
      skillTagsStr.value = ''
    }
  }
})

async function handleSubmit() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入 Agent 名称')
    return
  }

  const skillTags = skillTagsStr.value
    .split(',')
    .map(t => t.trim())
    .filter(t => t.length > 0)

  submitting.value = true
  try {
    if (props.editAgent) {
      await api.updateExternalAgent(props.editAgent.id, {
        name: form.name.trim(),
        cli_path: form.cli_path,
        working_dir: form.working_dir,
        api_key: form.api_key || undefined,
        skill_tags: skillTags,
        description: form.description,
      })
      ElMessage.success('外部 Agent 已更新')
      emit('update:visible', false)
      emit('updated')
    } else {
      await api.createExternalAgent({
        name: form.name.trim(),
        adapter_type: form.adapter_type,
        cli_path: form.cli_path,
        working_dir: form.working_dir,
        api_key: form.api_key,
        skill_tags: skillTags,
        description: form.description,
      })
      ElMessage.success('外部 Agent 创建成功')
      emit('update:visible', false)
      emit('created')
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.type-selector {
  display: flex;
  gap: 16px;
  padding: 16px 0;
}

.type-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px 16px;
  border: 2px solid #ebeef5;
  border-radius: 12px;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.type-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.15);
}

.type-icon {
  width: 56px;
  height: 56px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.type-info {
  text-align: center;
}

.type-info h4 {
  margin: 0 0 4px;
  font-size: 15px;
  color: #303133;
}

.type-info p {
  margin: 0;
  font-size: 12px;
  color: #909399;
}

.internal-hint {
  padding: 20px 0;
}

.form-hint {
  font-size: 11px;
  color: #c0c4cc;
  margin-top: 2px;
}

/* ===== Dark Mode ===== */
.app-dark .type-card {
  border-color: var(--cn-border) !important;
  background: var(--cn-paper) !important;
}

.app-dark .type-card:hover {
  border-color: var(--cn-indigo) !important;
  box-shadow: 0 2px 12px rgba(106, 143, 192, 0.15) !important;
}

.app-dark .type-info h4 {
  color: var(--cn-ink) !important;
}

.app-dark .type-info p {
  color: var(--cn-ink-light) !important;
}

.app-dark .form-hint {
  color: var(--cn-ink-light) !important;
}
</style>
