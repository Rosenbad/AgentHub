import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useChatStore } from '@/stores/chat'
import type { ChatSession, ChatMessage } from '@/types'

// Mock the API module
vi.mock('@/api', () => ({
  fetchChatSessions: vi.fn().mockResolvedValue([
    { id: 's1', title: 'Session 1', mode: 'single', agents: ['llm'], created_at: '2024-01-01T00:00:00Z', updated_at: '2024-01-01T00:00:00Z', last_message: '' },
    { id: 's2', title: 'Session 2', mode: 'group', agents: ['llm', 'code'], created_at: '2024-01-02T00:00:00Z', updated_at: '2024-01-02T00:00:00Z', last_message: '' },
  ]),
  fetchChatSession: vi.fn().mockResolvedValue({
    id: 's1', title: 'Session 1', mode: 'single', agents: ['llm'], created_at: '2024-01-01T00:00:00Z', updated_at: '2024-01-01T00:00:00Z', last_message: '',
  }),
  fetchChatMessages: vi.fn().mockResolvedValue([
    { id: 'm1', session_id: 's1', seq: 1, role: 'user', sender: 'user', content: 'Hello', metadata: null, created_at: '2024-01-01T00:00:00Z' },
    { id: 'm2', session_id: 's1', seq: 2, role: 'agent', sender: 'llm', content: 'Hi there', metadata: null, created_at: '2024-01-01T00:00:01Z' },
  ]),
  createChatSession: vi.fn().mockImplementation((data: any) => Promise.resolve({
    id: `new-${Date.now()}`,
    title: data.title,
    mode: data.mode,
    agents: data.agents,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    last_message: '',
  })),
  deleteChatSession: vi.fn().mockResolvedValue(undefined),
  sendChatMessage: vi.fn().mockResolvedValue([
    { id: 'm3', session_id: 's1', seq: 3, role: 'agent', sender: 'llm', content: 'Response', metadata: null, created_at: new Date().toISOString() },
  ]),
  sendMessageStream: vi.fn().mockResolvedValue(undefined),
  startPipeline: vi.fn().mockResolvedValue({
    id: 'p1',
    session_id: 's1',
    mode: 'standard',
    mode_name: '标准模式',
    current_stage: 'analyze',
    status: 'running',
    created_at: new Date().toISOString(),
  }),
  fetchPipelineDetail: vi.fn().mockResolvedValue({
    id: 'p1',
    session_id: 's1',
    mode: 'standard',
    current_stage: 'plan',
    status: 'running',
    sub_tasks: [],
    current_sub_task_id: null,
    total_score: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  }),
  humanReviewPipeline: vi.fn().mockResolvedValue({ success: true }),
  abortPipeline: vi.fn().mockResolvedValue({ success: true }),
  skipPipelineStage: vi.fn().mockResolvedValue({ success: true }),
  fetchAgents: vi.fn().mockResolvedValue({ llm: 'LLM Agent', code: 'Code Agent' }),
}))

describe('Chat Store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('initial state', () => {
    it('should have empty sessions and messages', () => {
      const store = useChatStore()
      expect(store.sessions).toEqual([])
      expect(store.messages).toEqual([])
      expect(store.currentSession).toBeNull()
      expect(store.loading).toBe(false)
      expect(store.sending).toBe(false)
    })

    it('should have null pipeline state', () => {
      const store = useChatStore()
      expect(store.currentPipeline).toBeNull()
      expect(store.pipelineLoading).toBe(false)
      expect(store.pipelineError).toBeNull()
    })
  })

  describe('loadSessions', () => {
    it('should load sessions from API', async () => {
      const store = useChatStore()
      await store.loadSessions()
      expect(store.sessions.length).toBe(2)
      expect(store.sessions[0].id).toBe('s1')
      expect(store.loading).toBe(false)
    })

    it('should set loading state during fetch', async () => {
      const store = useChatStore()
      const promise = store.loadSessions()
      expect(store.loading).toBe(true)
      await promise
      expect(store.loading).toBe(false)
    })
  })

  describe('selectSession', () => {
    it('should load session and messages', async () => {
      const store = useChatStore()
      await store.selectSession('s1')
      expect(store.currentSession).not.toBeNull()
      expect(store.currentSession!.id).toBe('s1')
      expect(store.messages.length).toBe(2)
    })
  })

  describe('createSession', () => {
    it('should create a new session and set it as current', async () => {
      const store = useChatStore()
      const session = await store.createSession('Test Session', 'single', ['llm'])
      expect(session.title).toBe('Test Session')
      expect(store.currentSession).not.toBeNull()
      expect(store.messages).toEqual([])
    })

    it('should add new session to sessions list', async () => {
      const store = useChatStore()
      await store.loadSessions()
      const prevCount = store.sessions.length
      await store.createSession('New', 'single', ['llm'])
      expect(store.sessions.length).toBe(prevCount + 1)
    })
  })

  describe('deleteSession', () => {
    it('should remove session from list', async () => {
      const store = useChatStore()
      await store.loadSessions()
      const beforeDelete = store.sessions.length
      await store.deleteSession('s1')
      expect(store.sessions.length).toBe(beforeDelete - 1)
      expect(store.sessions.find(s => s.id === 's1')).toBeUndefined()
    })

    it('should clear current session if deleted', async () => {
      const store = useChatStore()
      await store.loadSessions()
      await store.selectSession('s1')
      expect(store.currentSession).not.toBeNull()
      await store.deleteSession('s1')
      expect(store.currentSession).toBeNull()
      expect(store.messages).toEqual([])
    })

    it('should not clear current session if different session deleted', async () => {
      const store = useChatStore()
      await store.loadSessions()
      await store.selectSession('s1')
      await store.deleteSession('s2')
      expect(store.currentSession).not.toBeNull()
      expect(store.currentSession!.id).toBe('s1')
    })
  })

  describe('clearCurrentSession', () => {
    it('should reset session state', async () => {
      const store = useChatStore()
      await store.selectSession('s1')
      expect(store.currentSession).not.toBeNull()
      store.clearCurrentSession()
      expect(store.currentSession).toBeNull()
      expect(store.messages).toEqual([])
    })
  })

  describe('pipelineProgress', () => {
    it('should return 0 when no pipeline', () => {
      const store = useChatStore()
      expect(store.pipelineProgress).toBe(0)
    })

    it('should calculate progress based on completed subtasks', async () => {
      const store = useChatStore()
      await store.startPipelineExecution('s1', 'test request')
      // Manually set subtasks for testing
      store.currentPipeline = {
        id: 'p1',
        sessionId: 's1',
        mode: 'standard',
        stage: 'execute',
        subTasks: [
          { id: 't1', name: 'Task 1', agentType: 'llm', stage: 'execute', status: 'completed', result: null, score: 0, createdAt: '', updatedAt: '' },
          { id: 't2', name: 'Task 2', agentType: 'code', stage: 'execute', status: 'running', result: null, score: 0, createdAt: '', updatedAt: '' },
          { id: 't3', name: 'Task 3', agentType: 'llm', stage: 'execute', status: 'pending', result: null, score: 0, createdAt: '', updatedAt: '' },
        ],
        currentSubTaskId: 't2',
        totalScore: 0,
        status: 'running',
        createdAt: '',
        updatedAt: '',
      }
      // 1 completed out of 3 = 33%
      expect(store.pipelineProgress).toBe(33)
    })

    it('should return 100 when all tasks completed', () => {
      const store = useChatStore()
      store.currentPipeline = {
        id: 'p1',
        sessionId: 's1',
        mode: 'standard',
        stage: 'deliver',
        subTasks: [
          { id: 't1', name: 'Task 1', agentType: 'llm', stage: 'deliver', status: 'completed', result: null, score: 0, createdAt: '', updatedAt: '' },
          { id: 't2', name: 'Task 2', agentType: 'code', stage: 'deliver', status: 'completed', result: null, score: 0, createdAt: '', updatedAt: '' },
        ],
        currentSubTaskId: null,
        totalScore: 0,
        status: 'running',
        createdAt: '',
        updatedAt: '',
      }
      expect(store.pipelineProgress).toBe(100)
    })
  })

  describe('isStreaming', () => {
    it('should check if message is streaming', () => {
      const store = useChatStore()
      store.streamingIds = new Set(['stream-1', 'stream-2'])
      expect(store.isStreaming('stream-1')).toBe(true)
      expect(store.isStreaming('stream-3')).toBe(false)
    })
  })

  describe('abortStreaming', () => {
    it('should abort streaming when controller exists', () => {
      const store = useChatStore()
      const mockAbort = vi.fn()
      store.streamAbortController = { abort: mockAbort } as any
      store.sending = true
      store.abortStreaming()
      expect(mockAbort).toHaveBeenCalled()
      expect(store.streamAbortController).toBeNull()
      expect(store.sending).toBe(false)
    })

    it('should do nothing when no controller', () => {
      const store = useChatStore()
      store.streamAbortController = null
      store.abortStreaming() // should not throw
    })
  })

  describe('agentOptions', () => {
    it('should format agents as options', async () => {
      const store = useChatStore()
      await store.loadAgents()
      expect(store.agentOptions.length).toBeGreaterThan(0)
      expect(store.agentOptions[0]).toHaveProperty('label')
      expect(store.agentOptions[0]).toHaveProperty('value')
    })
  })
})
