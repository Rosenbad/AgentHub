<template>
  <el-card class="agent-card" shadow="hover">
    <div class="agent-card-top">
      <div class="agent-avatar" :style="{ background: color }">
        <el-icon :size="22"><component :is="icon" /></el-icon>
      </div>
      <div class="agent-title-row">
        <span class="agent-name">{{ type }}</span>
        <span class="status-dot" :class="isActive ? 'active' : 'inactive'" :title="isActive ? '活跃' : '无数据'" />
      </div>
    </div>

    <p class="agent-desc">{{ description }}</p>

    <div v-if="capabilities.length > 0" class="agent-tags">
      <el-tag v-for="cap in capabilities" :key="cap" size="small" type="info" effect="plain">
        {{ cap }}
      </el-tag>
    </div>

    <div v-if="useCases.length > 0" class="agent-usecases">
      <span class="usecase-label">适用场景：</span>
      <span class="usecase-text">{{ useCases.join('、') }}</span>
    </div>

    <div v-if="stat" class="agent-stats">
      <div class="stat-item">
        <span class="stat-num">{{ stat.call_count }}</span>
        <span class="stat-title">调用</span>
      </div>
      <div class="stat-item">
        <span class="stat-num">{{ (stat.success_rate * 100).toFixed(0) }}%</span>
        <span class="stat-title">成功率</span>
      </div>
      <div class="stat-item">
        <span class="stat-num">{{ formatDuration(stat.avg_duration_ms) }}</span>
        <span class="stat-title">耗时</span>
      </div>
    </div>

    <div class="agent-card-actions">
      <el-tooltip content="在 Playground 中测试" placement="top">
        <el-button size="small" type="primary" plain @click.stop="$emit('playground')">
          <el-icon><Promotion /></el-icon>
          Playground
        </el-button>
      </el-tooltip>

      <el-dropdown trigger="click" @command="(cmd: string) => $emit('action', cmd)">
        <el-button size="small" @click.stop>
          <el-icon><MoreFilled /></el-icon>
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="template">
              <el-icon><Files /></el-icon>
              保存为模板
            </el-dropdown-item>
            <el-dropdown-item command="versions">
              <el-icon><Clock /></el-icon>
              查看版本
            </el-dropdown-item>
            <el-dropdown-item command="export" divided>
              <el-icon><Upload /></el-icon>
              导出配置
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
import { MoreFilled, Promotion, Files, Clock, Upload } from '@element-plus/icons-vue'
import type { AgentStatInfo } from '@/types'

const props = defineProps<{
  type: string
  description: string
  color: string
  icon: any
  stat: AgentStatInfo | null
}>()

defineEmits<{
  playground: []
  detail: []
  action: [command: string]
}>()

const isActive = computed(() => !!props.stat)
const capabilities = computed(() => props.stat?.capabilities || [])
const useCases = computed(() => props.stat?.use_cases || [])

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}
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
  background: linear-gradient(90deg, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c));
  opacity: 0.7;
}

.agent-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 20px rgba(194, 58, 43, 0.08), 0 2px 8px rgba(0, 0, 0, 0.04);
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
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-dot.active {
  background: var(--cn-jade, #3a8a7a);
  box-shadow: 0 0 6px rgba(58, 138, 122, 0.5);
}

.status-dot.inactive {
  background: var(--cn-border, #d9d0c1);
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
  margin-bottom: 8px;
}

.agent-usecases {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  margin-bottom: 8px;
}

.usecase-label {
  font-weight: 500;
  color: var(--cn-ink, #2c2c2c);
}

.agent-stats {
  display: flex;
  gap: 16px;
  padding: 8px 0;
  border-top: 1px solid var(--cn-border-light, #e8e0d4);
  margin-bottom: 10px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.stat-num {
  font-size: 15px;
  font-weight: 700;
  color: var(--cn-ink, #2c2c2c);
  font-variant-numeric: tabular-nums;
}

.stat-title {
  font-size: 11px;
  color: var(--cn-ink-light, #5a5a5a);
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
  box-shadow: 0 6px 20px rgba(194, 58, 43, 0.12), 0 2px 8px rgba(0, 0, 0, 0.2);
}

.app-dark .agent-name {
  color: var(--cn-ink);
}

.app-dark .agent-desc {
  color: var(--cn-ink-light);
}

.app-dark .usecase-label {
  color: var(--cn-ink);
}

.app-dark .agent-stats {
  border-top-color: var(--cn-border);
}

.app-dark .stat-num {
  color: var(--cn-ink);
}

.app-dark .stat-title {
  color: var(--cn-ink-light);
}
</style>
