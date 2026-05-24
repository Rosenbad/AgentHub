<template>
  <div class="negotiation-preview">
    <!-- 无协商状态 -->
    <div v-if="!live.negotiating && !live.result" class="preview-empty">
      <el-icon :size="48" color="#c0c4cc"><ChatDotRound /></el-icon>
      <p>在左侧发起协商后，此处将实时显示各 Agent 的输出内容</p>
    </div>

    <!-- 协商进行中 -->
    <template v-if="live.negotiating || live.progressEvents.length > 0">
      <div class="output-stream">
        <div class="stream-header">
          <el-icon v-if="live.negotiating" class="is-loading"><Loading /></el-icon>
          <el-icon v-else><CircleCheck /></el-icon>
          <span>{{ live.negotiating ? '协商进行中...' : '协商完成' }}</span>
          <span class="stream-step" v-if="live.currentStep">{{ live.currentStep }}</span>
        </div>

        <div class="stream-body" ref="streamBody">
          <!-- 阶段指示器 -->
          <div v-if="currentPhase" class="phase-indicator">
            <div class="phase-dot"></div>
            <span class="phase-label">{{ phaseLabel }}</span>
          </div>

          <!-- 各 Agent 实时输出卡片 -->
          <div
            v-for="agentType in agentList"
            :key="agentType"
            class="agent-output-card"
            :class="{
              'agent-done': isAgentDone(agentType),
              'agent-active': isAgentActive(agentType),
              'agent-thinking': isAgentThinking(agentType),
              'agent-error': isAgentError(agentType)
            }"
          >
            <div class="agent-card-header">
              <div class="agent-info">
                <span class="agent-name">{{ agentType }}</span>
                <el-icon v-if="isAgentThinking(agentType)" class="thinking-icon"><Loading /></el-icon>
                <el-icon v-else-if="isAgentActive(agentType)" class="is-loading"><Loading /></el-icon>
                <el-icon v-else-if="isAgentDone(agentType)" class="done-icon"><CircleCheck /></el-icon>
                <el-icon v-else-if="isAgentError(agentType)" class="error-icon"><CircleClose /></el-icon>
              </div>
              <span class="agent-status">
                {{ isAgentThinking(agentType) ? '思考中...' : isAgentActive(agentType) ? '生成中...' : isAgentDone(agentType) ? '完成' : isAgentError(agentType) ? '失败' : '等待中' }}
              </span>
            </div>
            <div class="agent-card-body" :ref="(el) => setAgentBodyRef(agentType, el)">
              <pre class="agent-content">{{ live.agentOutputs[agentType] || '等待输出...' }}<span v-if="isAgentActive(agentType)" class="typing-cursor">|</span></pre>
            </div>
          </div>

          <!-- 对话式辩论区域 -->
          <div v-if="debateMessages.length > 0" class="debate-section">
            <div class="debate-title">
              <el-icon><ChatDotRound /></el-icon>
              <span>Agent 对话辩论</span>
              <span class="debate-rounds" v-if="currentDebateRound">第 {{ currentDebateRound }} 轮</span>
            </div>
            <div class="debate-messages">
              <div
                v-for="(msg, idx) in debateMessages"
                :key="idx"
                class="debate-msg"
                :class="[`debate-${msg.agent_type}`, { 'debate-thinking': msg.isThinking }]"
              >
                <div class="debate-msg-header">
                  <div class="debate-msg-avatar">{{ msg.agent_type.charAt(0).toUpperCase() }}</div>
                  <span class="debate-agent">{{ msg.agent_type }}</span>
                  <span class="debate-round">第 {{ msg.round }} 轮</span>
                </div>
                <div class="debate-msg-body">
                  <div v-if="msg.isThinking" class="thinking-indicator">
                    <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                  </div>
                  <template v-else>{{ msg.content }}</template>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 最终结果 -->
      <div v-if="live.result" class="result-section">
        <div class="result-title">协商结果</div>

        <div class="agent-outputs">
          <div
            v-for="proposal in live.result.proposals"
            :key="proposal.id"
            class="output-card"
            :class="{ 'output-winner': live.result.winner?.id === proposal.id }"
          >
            <div class="output-header">
              <span class="output-agent">{{ proposal.agent_type }}</span>
              <span class="output-score" :class="scoreClass(proposal.score)">
                {{ proposal.score.toFixed(1) }}
              </span>
              <el-tag v-if="live.result.winner?.id === proposal.id" size="small" type="success" effect="dark">最优</el-tag>
            </div>
            <div class="output-content">{{ proposal.output }}</div>
          </div>
        </div>

        <div v-if="live.result.merged_output" class="merged-section">
          <div class="merged-title">融合方案</div>
          <div class="merged-content">{{ live.result.merged_output }}</div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { storeToRefs } from 'pinia'
import { useWorkPanelStore } from '@/stores/workPanel'
import { ChatDotRound, Loading, CircleCheck, CircleClose } from '@element-plus/icons-vue'

const panel = useWorkPanelStore()
const { negotiationLive: live } = storeToRefs(panel)
const streamBody = ref<HTMLElement | null>(null)
const agentBodyRefs = ref<Record<string, HTMLElement | null>>({})

function setAgentBodyRef(agentType: string, el: any) {
  agentBodyRefs.value[agentType] = el as HTMLElement | null
}

// 从事件流中获取 Agent 列表
const agentList = computed(() => {
  const agents: string[] = []
  for (const event of live.value.progressEvents) {
    if (event.data?.agent_type && !agents.includes(event.data.agent_type)) {
      agents.push(event.data.agent_type)
    }
  }
  return agents
})

// 当前阶段
const currentPhase = computed(() => {
  const events = live.value.progressEvents
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i]
    if (e.event === 'phase') return e.data?.phase
    if (e.event === 'start') return 'collecting'
  }
  return null
})

// 阶段标签
const phaseLabel = computed(() => {
  const labels: Record<string, string> = {
    collecting: '收集方案中...',
    scoring: '评分中...',
    merging: '融合方案中...',
    debate: '辩论中...',
    final_scoring: '最终评分中...',
    conflict_check: '检测冲突中...',
    chain: '链式处理中...',
  }
  return labels[currentPhase.value || ''] || '处理中...'
})

// 当前辩论轮次
const currentDebateRound = computed(() => {
  const events = live.value.progressEvents
  for (let i = events.length - 1; i >= 0; i--) {
    if (events[i].event === 'debate_round') return events[i].data?.round
  }
  return null
})

// 对话式辩论消息
const debateMessages = computed(() => {
  const msgs: Array<{ agent_type: string; round: number; content: string; isThinking?: boolean }> = []
  for (const event of live.value.progressEvents) {
    if (event.event === 'debate_agent' && event.data?.agent_type) {
      // 思考中状态
      msgs.push({
        agent_type: event.data.agent_type,
        round: event.data.round || 0,
        content: '',
        isThinking: true,
      })
    }
    if (event.event === 'debate_response' && event.data?.content) {
      // 替换对应的思考中状态
      const thinkingIdx = msgs.findIndex(
        m => m.isThinking && m.agent_type === event.data.agent_type && m.round === event.data.round
      )
      if (thinkingIdx >= 0) {
        msgs[thinkingIdx] = {
          agent_type: event.data.agent_type || 'unknown',
          round: event.data.round || 0,
          content: event.data.content,
          isThinking: false,
        }
      } else {
        msgs.push({
          agent_type: event.data.agent_type || 'unknown',
          round: event.data.round || 0,
          content: event.data.content,
          isThinking: false,
        })
      }
    }
  }
  return msgs
})

// 判断 Agent 状态
function isAgentActive(agentType: string): boolean {
  const events = live.value.progressEvents
  let active = false
  for (const e of events) {
    if (e.event === 'agent_start' && e.data?.agent_type === agentType) active = true
    if ((e.event === 'agent_done' || e.event === 'agent_error') && e.data?.agent_type === agentType) active = false
  }
  return active
}

function isAgentThinking(agentType: string): boolean {
  const events = live.value.progressEvents
  // 检查是否有 debate_agent 事件但没有对应的 debate_response
  for (let i = events.length - 1; i >= 0; i--) {
    const e = events[i]
    if (e.event === 'debate_agent' && e.data?.agent_type === agentType) {
      // 检查后面是否有 debate_response
      for (let j = i + 1; j < events.length; j++) {
        if (events[j].event === 'debate_response' && events[j].data?.agent_type === agentType) {
          return false
        }
      }
      return true
    }
  }
  return false
}

function isAgentDone(agentType: string): boolean {
  return live.value.progressEvents.some(
    e => e.event === 'agent_done' && e.data?.agent_type === agentType
  )
}

function isAgentError(agentType: string): boolean {
  return live.value.progressEvents.some(
    e => e.event === 'agent_error' && e.data?.agent_type === agentType
  )
}

function scoreClass(score: number): string {
  if (score >= 8) return 'score-high'
  if (score >= 6) return 'score-medium'
  return 'score-low'
}

// 监听 store 中 agentOutputs 的变化，自动滚动
watch(() => live.value.agentOutputs, () => {
  nextTick(() => {
    for (const agentType of agentList.value) {
      const body = agentBodyRefs.value[agentType]
      if (body) {
        body.scrollTop = body.scrollHeight
      }
    }
  })
}, { deep: true })

// 监听事件列表变化，滚动主容器
watch(() => live.value.progressEvents.length, () => {
  nextTick(() => {
    if (streamBody.value) {
      streamBody.value.scrollTop = streamBody.value.scrollHeight
    }
  })
})
</script>

<style scoped>
.negotiation-preview {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.preview-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: #c0c4cc;
}

.preview-empty p {
  margin: 0;
  font-size: 13px;
  max-width: 240px;
  text-align: center;
  line-height: 1.5;
}

/* 输出流 */
.output-stream {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.stream-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.stream-header .is-loading {
  color: #409eff;
  animation: rotating 2s linear infinite;
}

@keyframes rotating {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.stream-step {
  margin-left: auto;
  font-size: 11px;
  color: #909399;
  font-weight: 400;
}

.stream-body {
  flex: 1;
  overflow-y: auto;
  padding: 12px 14px;
}

/* Agent 输出卡片 */
.agent-output-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  margin-bottom: 12px;
  overflow: hidden;
  transition: all 0.3s;
}

.agent-output-card.agent-active {
  border-color: #409eff;
  box-shadow: 0 0 0 1px rgba(64, 158, 255, 0.2);
}

.agent-output-card.agent-done {
  border-color: #67c23a;
}

.agent-output-card.agent-error {
  border-color: #f56c6c;
}

.agent-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.agent-output-card.agent-active .agent-card-header {
  background: #ecf5ff;
  border-bottom-color: #d9ecff;
}

.agent-output-card.agent-done .agent-card-header {
  background: #f0f9eb;
  border-bottom-color: #c2e7b0;
}

.agent-output-card.agent-error .agent-card-header {
  background: #fef0f0;
  border-bottom-color: #fbc4c4;
}

.agent-info {
  display: flex;
  align-items: center;
  gap: 6px;
}

.agent-info .agent-name {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.agent-info .is-loading {
  color: #409eff;
  animation: rotating 2s linear infinite;
}

.agent-info .done-icon {
  color: #67c23a;
}

.agent-info .error-icon {
  color: #f56c6c;
}

.agent-status {
  font-size: 11px;
  color: #909399;
}

.agent-card-body {
  padding: 12px;
  max-height: 400px;
  overflow-y: auto;
}

.agent-content {
  margin: 0;
  font-family: 'Cascadia Code', 'Fira Code', monospace;
  font-size: 12px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-all;
}

/* 对话式辩论区域 */
.debate-section {
  margin-top: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.debate-title {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 12px;
  background: #fdf6ec;
  border-bottom: 1px solid #e4e7ed;
  font-size: 13px;
  font-weight: 600;
  color: #e6a23c;
}

.debate-messages {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.debate-msg {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.debate-msg.debate-code { border-left: 3px solid #409eff; }
.debate-msg.debate-llm { border-left: 3px solid #67c23a; }
.debate-msg.debate-research { border-left: 3px solid #e6a23c; }

.debate-msg-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
  font-size: 11px;
}

.debate-agent {
  font-weight: 600;
  color: #303133;
  text-transform: uppercase;
}

.debate-round {
  margin-left: auto;
  color: #909399;
  font-size: 10px;
}

.debate-msg-body {
  padding: 10px;
  font-size: 12px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 300px;
  overflow-y: auto;
}

/* 结果区 */
.result-section {
  flex-shrink: 0;
  max-height: 50%;
  overflow-y: auto;
  padding: 12px 14px;
  border-top: 1px solid #e4e7ed;
}

.result-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #e4e7ed;
}

.agent-outputs {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.output-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.output-card.output-winner {
  border-color: #67c23a;
  box-shadow: 0 2px 8px rgba(103, 194, 58, 0.15);
}

.output-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
}

.output-card.output-winner .output-header {
  background: #f0f9eb;
  border-bottom-color: #c2e7b0;
}

.output-agent {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.output-score {
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 8px;
  margin-left: auto;
}

.score-high { background: #dcfce7; color: #16a34a; }
.score-medium { background: #fef9c3; color: #ca8a04; }
.score-low { background: #fee2e2; color: #dc2626; }

.output-content {
  padding: 12px;
  font-size: 12px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 300px;
  overflow-y: auto;
}

.merged-section {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #e4e7ed;
}

.merged-title {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.merged-content {
  padding: 12px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}

/* 阶段指示器 */
.phase-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 12px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 6px;
  color: white;
}

.phase-dot {
  width: 8px;
  height: 8px;
  background: white;
  border-radius: 50%;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.8); }
}

.phase-label {
  font-size: 12px;
  font-weight: 500;
}

/* 思考状态 */
.agent-output-card.agent-thinking {
  border-color: #e6a23c;
  box-shadow: 0 0 0 1px rgba(230, 162, 60, 0.2);
}

.agent-output-card.agent-thinking .agent-card-header {
  background: #fdf6ec;
  border-bottom-color: #f5dab1;
}

.thinking-icon {
  color: #e6a23c;
  animation: thinking 1.5s ease-in-out infinite;
}

@keyframes thinking {
  0%, 100% { transform: rotate(0deg); opacity: 1; }
  50% { transform: rotate(180deg); opacity: 0.6; }
}

/* 打字机光标 */
.typing-cursor {
  display: inline-block;
  color: #409eff;
  font-weight: bold;
  animation: blink 0.8s infinite;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

/* 辩论轮次显示 */
.debate-rounds {
  margin-left: auto;
  font-size: 11px;
  color: #909399;
  font-weight: 400;
}

/* 辩论消息头像 */
.debate-msg-avatar {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
}

.debate-msg.debate-code .debate-msg-avatar {
  background: linear-gradient(135deg, #409eff 0%, #337ecc 100%);
}

.debate-msg.debate-llm .debate-msg-avatar {
  background: linear-gradient(135deg, #67c23a 0%, #529b2e 100%);
}

.debate-msg.debate-research .debate-msg-avatar {
  background: linear-gradient(135deg, #e6a23c 0%, #cf9236 100%);
}

/* 思考中状态 */
.debate-msg.debate-thinking {
  border-color: #e6a23c;
  border-style: dashed;
}

.debate-msg.debate-thinking .debate-msg-header {
  background: #fdf6ec;
}

.thinking-indicator {
  display: flex;
  gap: 4px;
  padding: 4px 0;
}

.thinking-indicator .dot {
  width: 6px;
  height: 6px;
  background: #e6a23c;
  border-radius: 50%;
  animation: thinking-dot 1.4s infinite ease-in-out both;
}

.thinking-indicator .dot:nth-child(1) { animation-delay: -0.32s; }
.thinking-indicator .dot:nth-child(2) { animation-delay: -0.16s; }
.thinking-indicator .dot:nth-child(3) { animation-delay: 0s; }

@keyframes thinking-dot {
  0%, 80%, 100% { transform: scale(0); opacity: 0.5; }
  40% { transform: scale(1); opacity: 1; }
}
</style>
