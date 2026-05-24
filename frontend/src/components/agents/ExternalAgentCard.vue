<template>
  <el-card class="agent-card external" shadow="hover">
    <div class="agent-card-top">
      <div class="agent-avatar" :style="{ background: avatarBg }">
        <el-icon :size="22"><Monitor /></el-icon>
      </div>
      <div class="agent-title-row">
        <span class="agent-name">{{ agent.name }}</span>
        <el-tag size="small" :type="adapterTypeColor" effect="plain">{{ agent.adapter_type }}</el-tag>
      </div>
    </div>

    <p class="agent-desc">{{ agent.description || '无描述' }}</p>

    <div v-if="agent.skill_tags?.length" class="agent-tags">
      <el-tag v-for="tag in agent.skill_tags" :key="tag" size="small" type="info" effect="plain">
        {{ tag }}
      </el-tag>
    </div>

    <div class="agent-meta">
      <span class="meta-item">
        <span class="meta-label">适配器：</span>
        <span>{{ agent.adapter_type }}</span>
      </span>
      <span class="meta-item">
        <span class="meta-label">状态：</span>
        <el-tag :type="statusColor" size="small" effect="plain">{{ agent.status || '未知' }}</el-tag>
      </span>
    </div>

    <div class="agent-card-actions">
      <el-tooltip content="测试连接" placement="top">
        <el-button size="small" type="success" plain @click.stop="$emit('test')">
          <el-icon><Connection /></el-icon>
          测试
        </el-button>
      </el-tooltip>

      <el-dropdown trigger="click" @command="(cmd: string) => $emit('action', cmd)">
        <el-button size="small" @click.stop>
          <el-icon><MoreFilled /></el-icon>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="edit">
              <el-icon><Edit /></el-icon>
              编辑配置
            </el-dropdown-item>
            <el-dropdown-item command="delete" divided>
              <el-icon><Delete /></el-icon>
              删除
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>

      <el-button size="small" text @click.stop="$emit('detail')">详情</el-button>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Monitor, Connection, MoreFilled, Edit, Delete } from '@element-plus/icons-vue'
import type { ExternalAgent } from '@/types'
import { ADAPTER_COLORS } from '@/constants/agentCategories'

const props = defineProps<{
  agent: ExternalAgent
}>()

defineEmits<{
  test: []
  detail: []
  action: [command: string]
}>()

const avatarBg = computed(() => ADAPTER_COLORS[props.agent.adapter_type] || '#6366f1')

const adapterTypeColor = computed(() => {
  const map: Record<string, string> = { claude_code: 'primary', codex: 'success', custom: 'warning' }
  return map[props.agent.adapter_type] || 'info'
})

const statusColor = computed(() => {
  const map: Record<string, string> = { online: 'success', offline: 'danger', unknown: 'info' }
  return map[props.agent.status || 'unknown'] || 'info'
})
</script>

<style scoped>
.agent-card {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.3s;
  background: var(--cn-paper-dark, linear-gradient(145deg, #faf6f0 0%, #fff 60%, #faf6f0 100%)) !important;
  border: 1px solid var(--cn-border, #d9d0c1) !important;
  border-radius: 12px !important;
  position: relative;
  overflow: hidden;
}

.agent-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--cn-indigo, #2e4a7a), var(--cn-jade, #3a8a7a));
  opacity: 0.7;
}

.agent-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 20px rgba(46, 74, 122, 0.08), 0 2px 8px rgba(0, 0, 0, 0.04);
}

.agent-card-top {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.agent-avatar {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  position: relative;
}

.agent-avatar::after {
  content: '';
  position: absolute;
  inset: -2px;
  border-radius: 12px;
  border: 1.5px solid rgba(255, 255, 255, 0.3);
}

.agent-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.agent-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--cn-ink, #2c2c2c);
}

.agent-desc {
  font-size: 13px;
  color: var(--cn-ink-light, #5a5a5a);
  margin: 0 0 10px;
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.agent-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 10px;
}

.agent-meta {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  padding: 8px 0;
  border-top: 1px solid var(--cn-border-light, #e8e0d4);
  margin-bottom: 10px;
}

.meta-label {
  font-weight: 500;
  color: var(--cn-ink, #2c2c2c);
}

.agent-card-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

/* ===== Dark Mode ===== */
.app-dark .agent-card {
  background: var(--cn-paper-dark) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .agent-card:hover {
  box-shadow: 0 6px 20px rgba(46, 74, 122, 0.12), 0 2px 8px rgba(0, 0, 0, 0.2);
}

.app-dark .agent-name {
  color: var(--cn-ink);
}

.app-dark .agent-desc {
  color: var(--cn-ink-light);
}

.app-dark .agent-meta {
  border-top-color: var(--cn-border);
}

.app-dark .meta-label {
  color: var(--cn-ink);
}
</style>
