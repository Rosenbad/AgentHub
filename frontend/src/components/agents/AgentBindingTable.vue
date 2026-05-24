<template>
  <div class="binding-table-section">
    <div class="section-header">
      <span class="section-title">Agent 模型绑定</span>
      <el-button size="small" @click="$emit('refresh')" :loading="loading" style="margin-left: auto">
        <el-icon><Refresh /></el-icon> 刷新
      </el-button>
    </div>
    <p class="section-desc">为每个 Agent 类型指定使用的模型服务。未绑定的 Agent 将使用全局默认配置。</p>

    <el-table :data="rows" size="small" v-if="rows.length" style="margin-bottom: 16px">
      <el-table-column prop="agent_type" label="Agent 类型" width="120" />
      <el-table-column label="模型服务" min-width="180">
        <template #default="{ row }">
          <el-select v-model="row.model_service_id" size="small" placeholder="选择模型服务" style="width: 100%" clearable>
            <el-option v-for="svc in modelServices" :key="svc.id" :label="svc.display_name" :value="svc.id" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="覆盖模型" width="160">
        <template #default="{ row }">
          <el-input v-model="row.override_model" size="small" placeholder="可选" />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="140" align="center">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="handleSave(row)" :disabled="!row.model_service_id">保存</el-button>
          <el-button size="small" text type="danger" @click="handleUnbind(row)" :disabled="!row.has_binding">解绑</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div v-else class="empty-block">
      <el-empty description="暂无 Agent 类型" :image-size="40" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import * as api from '@/api'
import type { ModelService, AgentModelBinding } from '@/types'

defineProps<{
  rows: Array<{ agent_type: string; model_service_id: string; override_model: string; has_binding: boolean }>
  modelServices: ModelService[]
  loading: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

async function handleSave(row: { agent_type: string; model_service_id: string; override_model: string }) {
  try {
    await api.upsertAgentModelBinding(row.agent_type, {
      model_service_id: row.model_service_id,
      override_model: row.override_model || undefined,
    })
    ElMessage.success(`${row.agent_type} 绑定已保存`)
    emit('refresh')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

async function handleUnbind(row: { agent_type: string }) {
  try {
    await api.deleteAgentModelBinding(row.agent_type)
    ElMessage.success(`${row.agent_type} 已解绑`)
    emit('refresh')
  } catch {
    ElMessage.error('解绑失败')
  }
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

/* ===== Dark Mode ===== */
.app-dark .section-title {
  color: var(--cn-ink) !important;
}

.app-dark .section-desc {
  color: var(--cn-ink-light) !important;
}
</style>
