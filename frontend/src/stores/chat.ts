import { defineStore } from 'pinia'
import { ref, computed, shallowRef, triggerRef } from 'vue'
import type {
  ChatSession,
  ChatMessage,
  ChatMode,
  ChatSessionUpdate as UpdateChatSessionRequest,
  AgentType,
  PipelineState,
  SubTask,
  PipelineStage,
  PipelineMode,
  ExecutionMode,
} from '@/types'
import * as api from '@/api'
import { useSettingsStore } from './settings'
import { useWorkPanelStore } from './workPanel'
import {
  notifyAgentComplete,
  notifyAgentError,
  notifyNewMessage,
  requestNotificationPermission,
} from '@/utils/notifications'

export const useChatStore = defineStore('chat', () => {
  // ===== State =====
  const sessions = ref<ChatSession[]>([])
  const currentSession = ref<ChatSession | null>(null)
  // 使用 shallowRef 优化消息列表性能，避免深层响应式追踪
  const messages = shallowRef<ChatMessage[]>([])
  const agents = ref<AgentType>({})
  const loading = ref(false)
  const sending = ref(false)
  // streamingIds 用普通 Set + 手动 trigger 优化性能
  const streamingIds = ref<Set<string>>(new Set())
  // streamAbortController 不需要响应式，使用普通变量
  let streamAbortController: AbortController | null = null
  // 流式消息快速查找表: sender -> streaming message
  const streamingMessageMap = new Map<string, ChatMessage>()

  // ===== Pipeline State =====
  const currentPipeline = ref<PipelineState | null>(null)
  const pipelineLoading = ref(false)
  const pipelineError = ref<string | null>(null)
  const awaitingReview = ref<SubTask | null>(null)

  // ===== Getters =====
  const agentOptions = computed(() => {
    return Object.entries(agents.value).map(([type, desc]) => ({
      label: `${type} - ${desc}`,
      value: type,
    }))
  })

  const currentSessionAgents = computed(() => {
    return currentSession.value?.agents ?? []
  })

  const currentPipelineStage = computed((): PipelineStage | null => {
    return currentPipeline.value?.stage ?? null
  })

  const pipelineProgress = computed(() => {
    if (!currentPipeline.value) return 0
    const total = currentPipeline.value.subTasks.length
    if (total === 0) return 0
    const completed = currentPipeline.value.subTasks.filter(
      st => st.status === 'completed' || st.status === 'failed' || st.status === 'escalated'
    ).length
    return Math.round((completed / total) * 100)
  })

  const stageTasks = computed(() => {
    if (!currentPipeline.value || !currentPipelineStage.value) return []
    return currentPipeline.value.subTasks.filter(
      st => st.stage === currentPipelineStage.value
    )
  })

  function isStreaming(msgId: string): boolean {
    return streamingIds.value.has(msgId)
  }

  // ===== Pipeline Actions =====

  async function startPipelineExecution(
    sessionId: string,
    userRequest: string,
    options?: {
      mode?: PipelineMode | 'auto'
      qualityThreshold?: number
      maxRetries?: number
    }
  ): Promise<void> {
    sending.value = true
    pipelineLoading.value = true
    pipelineError.value = null

    const controller = new AbortController()
    streamAbortController = controller

    try {
      await api.startPipelineStream(sessionId, userRequest, {
        onPipelineStart(data) {
          currentPipeline.value = {
            id: data.id,
            sessionId: data.session_id,
            mode: data.mode as PipelineMode,
            stage: data.stages?.[0] as PipelineStage || 'analyze',
            subTasks: [],
            currentSubTaskId: null,
            totalScore: 0,
            status: 'running',
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
          }

          const systemMsg: ChatMessage = {
            id: `pipeline-start-${Date.now()}`,
            session_id: sessionId,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `🚀 启动自主流水线 | 模式: ${data.mode_name} | 阶段: ${data.stages?.[0] || 'analyze'}`,
            metadata: {
              type: 'pipeline_start',
              pipelineId: data.id,
              mode: data.mode,
              modeName: data.mode_name,
              stages: data.stages,
            },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, systemMsg]
          messages.value = newMessages
        },

        onStageStart(data) {
          if (currentPipeline.value) {
            currentPipeline.value.stage = data.stage as PipelineStage
          }
          const stageMsg: ChatMessage = {
            id: `stage-${data.stage}-${Date.now()}`,
            session_id: sessionId,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `📋 阶段: ${data.stage_label || data.stage}`,
            metadata: { type: 'stage_start', stage: data.stage },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, stageMsg]
          messages.value = newMessages
        },

        onSubtaskStart(data) {
          // 创建流式占位消息
          const streamId = `pipeline-stream-${data.subtask_id}`
          const placeholder: ChatMessage = {
            id: streamId,
            session_id: sessionId,
            seq: -1,
            role: 'agent',
            sender: data.agent,
            content: '',
            metadata: { type: 'pipeline_subtask', subtask_id: data.subtask_id },
            created_at: new Date().toISOString(),
          }
          streamingMessageMap.set(data.subtask_id, placeholder)
          const newMessages = [...messages.value, placeholder]
          messages.value = newMessages
          const newIds = new Set(streamingIds.value)
          newIds.add(streamId)
          streamingIds.value = newIds

          // 更新流水线子任务列表
          if (currentPipeline.value) {
            currentPipeline.value.currentSubTaskId = data.subtask_id
            // BUG FIX: 立即添加子任务条目到列表，让 PipelineProgress 实时显示
            const exists = currentPipeline.value.subTasks.find(st => st.id === data.subtask_id)
            if (!exists) {
              currentPipeline.value.subTasks.push({
                id: data.subtask_id,
                pipelineId: currentPipeline.value.id,
                stage: currentPipeline.value.stage,
                description: data.description || '',
                assignedAgents: [data.agent],
                status: 'running',
                score: null,
                retryCount: 0,
                artifacts: [],
                createdAt: new Date().toISOString(),
                startedAt: new Date().toISOString(),
                finishedAt: null,
              })
            }
          }
        },

        onSubtaskDelta(data) {
          const msg = streamingMessageMap.get(data.subtask_id)
          if (msg) {
            msg.content += data.delta
            triggerRef(messages)
          }
        },

        onSubtaskEnd(data) {
          const streamingMsg = streamingMessageMap.get(data.subtask_id)
          if (streamingMsg) {
            const idx = messages.value.findIndex(m => m.id === streamingMsg.id)
            if (idx >= 0) {
              const newIds = new Set(streamingIds.value)
              newIds.delete(streamingMsg.id)
              streamingIds.value = newIds

              // 更新为最终消息
              const finalMsg: ChatMessage = {
                ...streamingMsg,
                content: data.result_preview || streamingMsg.content,
                metadata: {
                  type: 'pipeline_subtask',
                  subtask_id: data.subtask_id,
                  status: data.status,
                  score: data.score,
                },
              }
              const newMessages = [...messages.value]
              newMessages[idx] = finalMsg
              messages.value = newMessages
            }
            streamingMessageMap.delete(data.subtask_id)
          }

          // 更新流水线子任务状态
          if (currentPipeline.value) {
            const existing = currentPipeline.value.subTasks.find(st => st.id === data.subtask_id)
            if (existing) {
              existing.status = data.status
              existing.score = data.score
              existing.finishedAt = new Date().toISOString()
            } else {
              currentPipeline.value.subTasks.push({
                id: data.subtask_id,
                pipelineId: currentPipeline.value.id,
                stage: currentPipeline.value.stage,
                description: '',
                assignedAgents: [data.agent],
                status: data.status,
                score: data.score,
                retryCount: 0,
                artifacts: [],
                createdAt: new Date().toISOString(),
                startedAt: null,
                finishedAt: new Date().toISOString(),
              })
            }
          }
        },

        onStageEnd(data) {
          const stageMsg: ChatMessage = {
            id: `stage-end-${data.stage}-${Date.now()}`,
            session_id: sessionId,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `✅ 阶段 ${data.stage} ${data.status === 'completed' ? '完成' : '跳过'}`,
            metadata: { type: 'stage_end', stage: data.stage, status: data.status },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, stageMsg]
          messages.value = newMessages
        },

        onPipelineComplete(data) {
          if (currentPipeline.value) {
            currentPipeline.value.status = 'completed'
            currentPipeline.value.totalScore = data.total_score
          }

          // 添加合成结果消息
          const synthesisMsg: ChatMessage = {
            id: `pipeline-synthesis-${Date.now()}`,
            session_id: sessionId,
            seq: -1,
            role: 'agent',
            sender: 'orchestrator',
            content: data.synthesis,
            metadata: {
              type: 'pipeline_synthesis',
              total_score: data.total_score,
              subtask_count: data.subtask_count,
            },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, synthesisMsg]
          messages.value = newMessages

          _updateLastMessage(data.synthesis)

          // Desktop notification
          try {
            const settings = useSettingsStore()
            if (settings.notifications.desktopEnabled) {
              notifyAgentComplete('orchestrator', data.synthesis)
            }
          } catch { /* settings not available */ }
        },

        onError(detail) {
          pipelineError.value = detail
          const errorMsg: ChatMessage = {
            id: `pipeline-error-${Date.now()}`,
            session_id: sessionId,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `⚠️ 流水线错误: ${detail}`,
            metadata: { error: true },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, errorMsg]
          messages.value = newMessages
        },

        onDone() {
          sending.value = false
          pipelineLoading.value = false
          streamAbortController = null
          streamingMessageMap.clear()
        },
      }, {
        mode: options?.mode as string,
        qualityThreshold: options?.qualityThreshold,
        maxRetries: options?.maxRetries,
      }, controller.signal)
    } catch (err: any) {
      if (err?.name === 'AbortError') {
        addSystemMessage('⏹ 流水线已中断')
      } else {
        pipelineError.value = err.message || '启动流水线失败'
      }
      sending.value = false
      pipelineLoading.value = false
      streamAbortController = null
      streamingMessageMap.clear()
    }
  }

  async function refreshPipelineStatus(pipelineId: string): Promise<void> {
    try {
      const response = await api.fetchPipeline(pipelineId)
      if (currentPipeline.value) {
        currentPipeline.value.stage = response.current_stage as PipelineStage
        // BUG FIX: 后端返回 snake_case 字段，需要映射为 camelCase
        currentPipeline.value.subTasks = (response.sub_tasks || []).map((st: any) => ({
          id: st.id,
          pipelineId: st.pipeline_id || st.pipelineId || pipelineId,
          stage: st.stage,
          description: st.description || '',
          assignedAgents: st.assigned_agents || st.assignedAgents || [],
          status: st.status,
          score: st.score,
          retryCount: st.retry_count ?? st.retryCount ?? 0,
          artifacts: st.artifacts || [],
          createdAt: st.created_at || st.createdAt || '',
          startedAt: st.started_at || st.startedAt || null,
          finishedAt: st.finished_at || st.finishedAt || null,
        }))
        currentPipeline.value.totalScore = response.total_score
        currentPipeline.value.status = response.status as PipelineState['status']
        currentPipeline.value.updatedAt = response.updated_at || new Date().toISOString()
      }
    } catch (err: any) {
      pipelineError.value = err.message || '获取流水线状态失败'
    }
  }

  async function abortCurrentPipeline(): Promise<boolean> {
    if (!currentPipeline.value) return false
    try {
      // 中止 SSE 流
      if (streamAbortController) {
        streamAbortController.abort()
        streamAbortController = null
      }
      await api.abortPipeline(currentPipeline.value.id)
      currentPipeline.value.status = 'failed'
      sending.value = false
      pipelineLoading.value = false
      streamingMessageMap.clear()
      addSystemMessage('⚠️ 流水线已中止')
      return true
    } catch (err: any) {
      pipelineError.value = err.message || '中止流水线失败'
      return false
    }
  }

  async function skipCurrentStage(): Promise<boolean> {
    if (!currentPipeline.value) return false
    try {
      const response = await api.skipPipelineStage(currentPipeline.value.id)
      currentPipeline.value.stage = (response.current_stage || currentPipeline.value.stage) as PipelineStage
      addSystemMessage(response.message)
      return true
    } catch (err: any) {
      pipelineError.value = err.message || '跳过阶段失败'
      return false
    }
  }

  async function submitHumanReview(
    subtaskId: string,
    approved: boolean,
    feedback?: string,
    modifiedContent?: string
  ): Promise<boolean> {
    if (!currentPipeline.value) return false
    try {
      const response = await api.humanReviewPipeline(
        currentPipeline.value.id,
        subtaskId,
        approved,
        feedback,
        modifiedContent
      )
      if (approved) {
        awaitingReview.value = null
        addSystemMessage('✅ 人工确认通过，继续执行流水线')
      } else {
        currentPipeline.value.status = 'failed'
        addSystemMessage(`❌ 人工拒绝: ${feedback || '无反馈'}`)
      }
      await refreshPipelineStatus(currentPipeline.value.id)
      return true
    } catch (err: any) {
      pipelineError.value = err.message || '提交人工确认失败'
      return false
    }
  }

  function addSystemMessage(content: string, metadata?: Record<string, any>): void {
    const msg: ChatMessage = {
      id: `system-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      session_id: currentSession.value?.id || '',
      seq: -1,
      role: 'system',
      sender: 'system',
      content,
      metadata: metadata || null,
      created_at: new Date().toISOString(),
    }
    messages.value.push(msg)
    triggerRef(messages)
  }

  function updatePipelineStage(stage: PipelineStage, previousStage?: PipelineStage): void {
    if (!currentPipeline.value) return
    const previous = previousStage || currentPipeline.value.stage
    const stageNames: Record<PipelineStage, string> = {
      analyze: '需求分析',
      plan: '任务规划',
      design: '架构设计',
      execute: '执行实现',
      test: '测试验证',
      review: '代码审查',
      deliver: '交付部署',
    }
    const transitionMsg = `🔄 阶段切换：${stageNames[previous] || previous} → ${stageNames[stage] || stage}`
    addSystemMessage(transitionMsg, { type: 'stage_transition', from: previous, to: stage })
    currentPipeline.value.stage = stage
  }

  function clearPipeline(): void {
    currentPipeline.value = null
    pipelineError.value = null
    awaitingReview.value = null
  }

  // ===== 原有 Actions =====

  /** 加载 Agent 列表 */
  async function loadAgents() {
    try {
      agents.value = await api.fetchAgents()
    } catch (err) {
      console.error('Failed to load agents:', err)
      agents.value = {}
    }
  }

  /** 加载会话列表 */
  async function loadSessions() {
    loading.value = true
    try {
      sessions.value = await api.fetchChatSessions()
    } finally {
      loading.value = false
    }
  }

  /** 选择/加载某个会话 */
  async function selectSession(sessionId: string) {
    loading.value = true
    try {
      currentSession.value = await api.fetchChatSession(sessionId)
      messages.value = await api.fetchChatMessages(sessionId)
    } finally {
      loading.value = false
    }
  }

  /** 创建新会话 */
  async function createSession(
    title: string,
    mode: ChatMode,
    agentTypes: string[],
    agentConfigs?: Record<string, any>[],
  ): Promise<ChatSession> {
    const session = await api.createChatSession({
      title,
      mode,
      agents: agentTypes,
      agent_configs: agentConfigs,
    })
    sessions.value.unshift(session)
    currentSession.value = session
    messages.value = []
    return session
  }

  /** 删除会话 */
  async function deleteSession(sessionId: string) {
    await api.deleteChatSession(sessionId)
    sessions.value = sessions.value.filter(s => s.id !== sessionId)
    if (currentSession.value?.id === sessionId) {
      currentSession.value = null
      messages.value = []
    }
  }

  /** 发送消息（非流式，备用） */
  async function sendMessage(content: string, agentType?: string): Promise<ChatMessage[]> {
    if (!currentSession.value) return []
    sending.value = true
    try {
      const newMessages = await api.sendChatMessage(currentSession.value.id, content, agentType)
      messages.value.push(...newMessages)
      const lastMsg = newMessages[newMessages.length - 1]
      if (lastMsg) {
        _updateLastMessage(lastMsg.content)
        // Deploy agent 完成时，将任务信息写入 workPanel store
        if (lastMsg.sender === 'deploy' && lastMsg.metadata?.access_url) {
          try {
            const wp = useWorkPanelStore()
            wp.addDeployTask({
              id: lastMsg.metadata.deploy_id || `deploy-${Date.now()}`,
              environment: 'local',
              status: 'success',
              logs: [`部署完成: ${lastMsg.metadata.deploy_dir || ''}`],
              accessUrl: lastMsg.metadata.access_url,
            })
          } catch { /* store not available */ }
        }
      }
      return newMessages
    } finally {
      sending.value = false
    }
  }

  /** 流式发送消息（SSE 逐 token 推送） */
  async function sendMessageStream(content: string, agentType?: string): Promise<void> {
    if (!currentSession.value) return
    sending.value = true

    // 创建 AbortController 以支持中断
    const controller = new AbortController()
    streamAbortController = controller

    try {
      await api.sendMessageStream(currentSession.value.id, content, {
        onUserMessage(msg) {
          const newMessages = [...messages.value, msg]
          messages.value = newMessages
        },

        onAgentStart(sender) {
          const streamId = `stream-${sender}-${Date.now()}`
          const placeholder: ChatMessage = {
            id: streamId,
            session_id: currentSession.value!.id,
            seq: -1,
            role: 'agent',
            sender,
            content: '',
            metadata: null,
            created_at: new Date().toISOString(),
          }
          // 添加到快速查找表
          streamingMessageMap.set(sender, placeholder)
          const newMessages = [...messages.value, placeholder]
          messages.value = newMessages
          const newIds = new Set(streamingIds.value)
          newIds.add(streamId)
          streamingIds.value = newIds
        },

        onAgentDelta(sender, delta) {
          // O(1) 查找：从快速查找表获取流式消息
          const msg = streamingMessageMap.get(sender)
          if (msg) {
            msg.content += delta
            // 使用 shallowRef，手动触发更新
            triggerRef(messages)
          }
        },

        onAgentEnd(finalMsg) {
          // 从快速查找表获取流式消息
          const streamingMsg = streamingMessageMap.get(finalMsg.sender)
          if (streamingMsg) {
            const idx = messages.value.findIndex(m => m.id === streamingMsg.id)
            if (idx >= 0) {
              const newIds = new Set(streamingIds.value)
              newIds.delete(streamingMsg.id)
              streamingIds.value = newIds
              const newMessages = [...messages.value]
              newMessages[idx] = finalMsg
              messages.value = newMessages
            }
            streamingMessageMap.delete(finalMsg.sender)
          } else {
            const newMessages = [...messages.value, finalMsg]
            messages.value = newMessages
          }
          _updateLastMessage(finalMsg.content)

          // Deploy agent 完成时，将任务信息写入 workPanel store
          if (finalMsg.sender === 'deploy' && finalMsg.metadata?.access_url) {
            try {
              const wp = useWorkPanelStore()
              wp.addDeployTask({
                id: finalMsg.metadata.deploy_id || `deploy-${Date.now()}`,
                environment: 'local',
                status: 'success',
                logs: [`部署完成: ${finalMsg.metadata.deploy_dir || ''}`],
                accessUrl: finalMsg.metadata.access_url,
              })
            } catch { /* store not available */ }
          }

          // Desktop notification on agent completion
          try {
            const settings = useSettingsStore()
            if (settings.notifications.desktopEnabled) {
              notifyAgentComplete(finalMsg.sender, finalMsg.content)
            }
          } catch { /* settings not available */ }
        },

        onSystemHint(hint) {
          const hintMsg: ChatMessage = {
            id: `hint-${Date.now()}`,
            session_id: currentSession.value!.id,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: hint,
            metadata: null,
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, hintMsg]
          messages.value = newMessages
        },

        onMemoryExtracted(data) {
          // 显示记忆提取通知
          const memoryMsg: ChatMessage = {
            id: `memory-${Date.now()}`,
            session_id: currentSession.value!.id,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `🧠 ${data.message}`,
            metadata: { memory_extracted: true, facts_count: data.facts_count, knowledge_count: data.knowledge_count },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, memoryMsg]
          messages.value = newMessages
        },

        onError(detail) {
          const errorMsg: ChatMessage = {
            id: `error-${Date.now()}`,
            session_id: currentSession.value!.id,
            seq: -1,
            role: 'system',
            sender: 'system',
            content: `⚠️ ${detail}`,
            metadata: { error: true },
            created_at: new Date().toISOString(),
          }
          const newMessages = [...messages.value, errorMsg]
          messages.value = newMessages
        },

        onDone() {
          sending.value = false
          streamAbortController = null
          streamingMessageMap.clear()
        },
      }, agentType, controller.signal)
    } catch (err: any) {
      if (err?.name === 'AbortError') {
        // 用户主动中断
        addSystemMessage('⏹ 已中断回复')
      }
      sending.value = false
      streamAbortController = null
      streamingMessageMap.clear()
    }
  }

  /** 中止当前流式回复 */
  function abortStreaming() {
    if (streamAbortController) {
      streamAbortController.abort()
      streamAbortController = null
      sending.value = false
      pipelineLoading.value = false
      streamingMessageMap.clear()
    }
  }

  /** 更新会话列表中的 last_message */
  function _updateLastMessage(content: string) {
    if (!currentSession.value) return
    const idx = sessions.value.findIndex(s => s.id === currentSession.value!.id)
    if (idx >= 0) {
      sessions.value[idx] = { ...sessions.value[idx], last_message: content.slice(0, 80) }
    }
  }

  /** 更新会话配置 */
  async function updateSession(
    sessionId: string,
    data: UpdateChatSessionRequest,
  ): Promise<ChatSession> {
    const updated = await api.updateChatSession(sessionId, data)
    // 更新 sessions 列表
    const idx = sessions.value.findIndex(s => s.id === sessionId)
    if (idx >= 0) {
      sessions.value[idx] = { ...sessions.value[idx], ...updated }
    }
    // 更新当前会话（如果是同一个）
    if (currentSession.value?.id === sessionId) {
      currentSession.value = { ...currentSession.value, ...updated }
    }
    return updated
  }

  /** 重置当前会话 */
  function clearCurrentSession() {
    currentSession.value = null
    messages.value = []
    streamingIds.value.clear()
  }

  return {
    // state
    sessions,
    currentSession,
    messages,
    agents,
    loading,
    sending,
    streamingIds,
    // pipeline state
    currentPipeline,
    pipelineLoading,
    pipelineError,
    awaitingReview,
    // getters
    agentOptions,
    currentSessionAgents,
    currentPipelineStage,
    pipelineProgress,
    stageTasks,
    // helpers
    isStreaming,
    // actions
    loadAgents,
    loadSessions,
    selectSession,
    createSession,
    deleteSession,
    sendMessage,
    sendMessageStream,
    abortStreaming,
    updateSession,
    clearCurrentSession,
    // pipeline actions
    startPipelineExecution,
    refreshPipelineStatus,
    abortCurrentPipeline,
    skipCurrentStage,
    submitHumanReview,
    addSystemMessage,
    updatePipelineStage,
    clearPipeline,
  }
})
