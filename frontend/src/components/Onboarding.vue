<template>
  <Teleport to="body">
    <div class="onboarding-overlay" v-if="visible" @click.self="skip">
      <div class="onboarding-spotlight" :style="spotlightStyle" />

      <div class="onboarding-bubble" :class="`bubble-${currentStep.position}`" :style="bubbleStyle">
        <div class="onboarding-step-indicator">
          <span
            v-for="i in steps.length"
            :key="i"
            class="step-dot"
            :class="{ active: i === currentStepIndex + 1, done: i < currentStepIndex + 1 }"
          />
        </div>

        <div class="onboarding-content">
          <h3 class="onboarding-title">{{ currentStep.title }}</h3>
          <p class="onboarding-description">{{ currentStep.description }}</p>
        </div>

        <div class="onboarding-actions">
          <el-button size="small" text @click="skip">跳过引导</el-button>
          <el-button
            v-if="currentStepIndex < steps.length - 1"
            size="small"
            type="primary"
            @click="next"
          >
            下一步
          </el-button>
          <el-button
            v-else
            size="small"
            type="primary"
            @click="finish"
          >
            开始使用
          </el-button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useSettingsStore } from '@/stores/settings'

interface Step {
  title: string
  description: string
  position: 'center' | 'left' | 'right' | 'bottom-left' | 'bottom-right'
  targetSelector?: string
}

const settingsStore = useSettingsStore()

const steps: Step[] = [
  {
    title: '欢迎使用 AgentHub！',
    description: 'AI 多 Agent 协作平台，在这里你可以与多个 AI Agent 同时协作，完成代码开发、审查、部署等任务。',
    position: 'center',
  },
  {
    title: '创建你的第一个对话',
    description: '点击左侧边栏的"新对话"按钮，可以选择空白会话或使用预设模板（全栈开发、代码审查等）。',
    position: 'left',
    targetSelector: '.sidebar-header',
  },
  {
    title: '开始单聊',
    description: '选择一个 Agent 开始单聊，在输入框中使用 @ 符号可以直接召唤某个 Agent 进行对话。',
    position: 'bottom-left',
  },
  {
    title: '创建群聊',
    description: '创建群聊可以同时召唤多个 Agent 协作。全栈开发模式下 LLM + Code + Search 三 Agent 协同工作，效率翻倍。',
    position: 'left',
  },
  {
    title: '右侧工作面板',
    description: '右侧面板可以查看代码 Diff、网页预览和部署状态。使用 Ctrl+Shift+D 快速打开 Diff 面板，实时查看 Agent 生成的代码变更。',
    position: 'right',
    targetSelector: '.right-panel, .panel-trigger',
  },
]

const currentStepIndex = ref(0)

const currentStep = computed(() => steps[currentStepIndex.value])

const visible = computed(() => !settingsStore.onboardingCompleted)

const spotlightStyle = computed(() => {
  const step = currentStep.value
  if (step.position === 'center') {
    return { display: 'none' }
  }

  const el = step.targetSelector ? document.querySelector(step.targetSelector) : null
  if (el) {
    const rect = el.getBoundingClientRect()
    return {
      top: `${rect.top - 8}px`,
      left: `${rect.left - 8}px`,
      width: `${rect.width + 16}px`,
      height: `${rect.height + 16}px`,
    }
  }

  switch (step.position) {
    case 'left':
      return {
        top: '80px',
        left: '16px',
        width: '240px',
        height: '120px',
      }
    case 'right':
      return {
        top: '60px',
        right: '16px',
        left: 'auto',
        width: '420px',
        height: '200px',
      }
    case 'bottom-left':
      return {
        bottom: '80px',
        left: '280px',
        width: '500px',
        height: '80px',
      }
    default:
      return { display: 'none' }
  }
})

const bubbleStyle = computed(() => {
  const step = currentStep.value
  const base: Record<string, string> = {}

  switch (step.position) {
    case 'center':
      base.top = '50%'
      base.left = '50%'
      base.transform = 'translate(-50%, -50%)'
      break
    case 'left':
      base.top = '220px'
      base.left = '280px'
      break
    case 'right':
      base.top = '160px'
      base.right = '460px'
      break
    case 'bottom-left':
      base.bottom = '40px'
      base.left = '300px'
      break
    case 'bottom-right':
      base.bottom = '40px'
      base.right = '40px'
      break
  }

  return base
})

function next() {
  if (currentStepIndex.value < steps.length - 1) {
    currentStepIndex.value++
  }
}

function skip() {
  settingsStore.completeOnboarding()
}

function finish() {
  settingsStore.completeOnboarding()
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && visible.value) {
    skip()
  }
}

onMounted(() => document.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', handleKeydown))
</script>

<style scoped>
.onboarding-overlay {
  position: fixed;
  inset: 0;
  z-index: 10000;
  background: rgba(0, 0, 0, 0.55);
  transition: background 0.3s;
}

.onboarding-spotlight {
  position: fixed;
  z-index: 10001;
  border-radius: 12px;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.55);
  pointer-events: none;
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

.onboarding-bubble {
  position: fixed;
  z-index: 10002;
  width: 360px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.2), 0 0 0 1px rgba(0, 0, 0, 0.06);
  padding: 24px;
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

.onboarding-step-indicator {
  display: flex;
  gap: 6px;
  margin-bottom: 20px;
}

.step-dot {
  width: 24px;
  height: 4px;
  border-radius: 2px;
  background: #e4e7ed;
  transition: all 0.25s;
}

.step-dot.active {
  background: #409eff;
  width: 32px;
}

.step-dot.done {
  background: #a0cfff;
}

.onboarding-title {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 700;
  color: #303133;
  line-height: 1.4;
}

.onboarding-description {
  margin: 0;
  font-size: 14px;
  color: #606266;
  line-height: 1.7;
}

.onboarding-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid #f0f2f5;
}
</style>