<template>
  <div class="stats-row">
    <div class="stat-card" v-for="item in statItems" :key="item.label">
      <div class="stat-icon" :style="{ background: item.bgColor, color: item.color }">
        <el-icon :size="20"><component :is="item.icon" /></el-icon>
      </div>
      <div class="stat-content">
        <div class="stat-value">{{ item.value }}</div>
        <div class="stat-label">{{ item.label }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Monitor, TrendCharts, CircleCheck, Coin } from '@element-plus/icons-vue'

const props = defineProps<{
  agentCount: number
  totalCalls: number
  avgSuccessRate: string
  formattedTokens: string
}>()

const statItems = computed(() => [
  { icon: Monitor, value: props.agentCount, label: '已注册 Agent', bgColor: 'rgba(194, 58, 43, 0.08)', color: '#c23a2b' },
  { icon: TrendCharts, value: props.totalCalls, label: '今日调用次数', bgColor: 'rgba(58, 138, 122, 0.08)', color: '#3a8a7a' },
  { icon: CircleCheck, value: props.avgSuccessRate, label: '平均成功率', bgColor: 'rgba(201, 168, 76, 0.08)', color: '#c9a84c' },
  { icon: Coin, value: props.formattedTokens, label: 'Token 总消耗', bgColor: 'rgba(46, 74, 122, 0.08)', color: '#2e4a7a' },
])
</script>

<style scoped>
.stats-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 20px;
  background: var(--cn-paper-dark, linear-gradient(145deg, #faf6f0 0%, #fff 60%, #faf6f0 100%));
  border-radius: 12px;
  border: 1px solid var(--cn-border, #d9d0c1);
  transition: box-shadow 0.3s, transform 0.3s;
  position: relative;
  overflow: hidden;
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  width: 3px;
  background: linear-gradient(180deg, var(--cn-vermilion, #c23a2b), var(--cn-gold, #c9a84c));
  opacity: 0.6;
}

.stat-card:hover {
  box-shadow: 0 4px 16px rgba(194, 58, 43, 0.06);
  transform: translateY(-1px);
}

.stat-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-content {
  flex: 1;
  min-width: 0;
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
  color: var(--cn-ink, #2c2c2c);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.stat-label {
  font-size: 12px;
  color: var(--cn-ink-light, #5a5a5a);
  margin-top: 2px;
}

@media (max-width: 900px) {
  .stats-row { grid-template-columns: repeat(2, 1fr); }
}

@media (max-width: 500px) {
  .stats-row { grid-template-columns: 1fr; }
}

/* ===== Dark Mode ===== */
.app-dark .stat-card {
  background: var(--cn-paper-dark) !important;
  border-color: var(--cn-border) !important;
}

.app-dark .stat-card:hover {
  box-shadow: 0 4px 16px rgba(232, 93, 78, 0.08) !important;
}

.app-dark .stat-value {
  color: var(--cn-ink) !important;
}

.app-dark .stat-label {
  color: var(--cn-ink-light) !important;
}
</style>
