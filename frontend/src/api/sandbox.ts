/**
 * 沙箱 API 客户端
 */
import type {
  AnalyzeResponse,
  PreviewCardResponse,
  ExecutionResponse,
  SandboxStatusResponse,
} from '@/types/sandbox'

const API_BASE = '/api/sandbox'

/**
 * 分析代码中的操作
 */
export async function analyzeOperations(
  code: string,
  language: string = 'python',
  agentType?: string
): Promise<AnalyzeResponse> {
  const response = await fetch(`${API_BASE}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, language, agent_type: agentType }),
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || '分析失败')
  }

  return response.json()
}

/**
 * 生成预览卡片
 */
export async function generatePreviewCard(
  operations: any[],
  analysisResult?: any
): Promise<PreviewCardResponse> {
  const response = await fetch(`${API_BASE}/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ operations, analysis_result: analysisResult }),
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || '生成预览失败')
  }

  return response.json()
}

/**
 * 执行代码（需确认）
 */
export async function executeCode(
  code: string,
  language: string = 'python',
  agentType: string = 'code',
  confirmedOperations: string[] = [],
  options?: {
    autoApproveSafe?: boolean
    workingDir?: string
    stdin?: string
  }
): Promise<ExecutionResponse> {
  const response = await fetch(`${API_BASE}/execute`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      code,
      language,
      agent_type: agentType,
      confirmed_operations: confirmedOperations,
      auto_approve_safe: options?.autoApproveSafe ?? true,
      working_dir: options?.workingDir,
      stdin: options?.stdin ?? '',
    }),
  })

  const data = await response.json()

  if (!response.ok) {
    const error = data.detail || {}
    if (typeof error === 'object' && error.message) {
      throw new Error(error.message)
    }
    throw new Error(error || '执行失败')
  }

  return data
}

/**
 * 获取沙箱状态
 */
export async function getSandboxStatus(): Promise<SandboxStatusResponse> {
  try {
    const response = await fetch(`${API_BASE}/status`)

    if (!response.ok) {
      return {
        docker_available: false,
        docker_error: `HTTP ${response.status}`,
        agent_permissions: {},
      } as SandboxStatusResponse
    }

    return response.json()
  } catch {
    return {
      docker_available: false,
      docker_error: '无法连接沙箱服务',
      agent_permissions: {},
    } as SandboxStatusResponse
  }
}

/**
 * 更新沙箱配置
 */
export async function updateSandboxConfig(config: {
  agent_type: string
  permission_level?: number
  docker_image?: string
  memory_limit?: string
  timeout_seconds?: number
  allowed_commands?: string[]
}): Promise<any> {
  const response = await fetch(`${API_BASE}/config`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || '更新配置失败')
  }

  return response.json()
}

/**
 * 重置 Agent 配置
 */
export async function resetAgentConfig(agentType: string): Promise<any> {
  const response = await fetch(`${API_BASE}/config/reset/${agentType}`, {
    method: 'POST',
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || '重置配置失败')
  }

  return response.json()
}

/**
 * 获取可用 Docker 镜像
 */
export async function getAvailableImages(): Promise<any> {
  try {
    const response = await fetch(`${API_BASE}/images`)

    if (!response.ok) {
      return { images: [] }
    }

    return response.json()
  } catch {
    return { images: [] }
  }
}

/**
 * 流式执行代码（SSE）
 */
export async function executeCodeStream(
  code: string,
  language: string = 'python',
  agentType: string = 'code',
  callbacks: {
    onAnalysis?: (data: any) => void
    onExecutionStart?: (data: any) => void
    onOutput?: (line: string) => void
    onStderr?: (line: string) => void
    onExit?: (data: any) => void
    onError?: (msg: string) => void
    onDone?: (data: any) => void
  },
  options?: {
    autoApproveSafe?: boolean
    workingDir?: string
    stdin?: string
    abortSignal?: AbortSignal
  },
): Promise<void> {
  const resp = await fetch(`${API_BASE}/execute/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      code,
      language,
      agent_type: agentType,
      auto_approve_safe: options?.autoApproveSafe ?? true,
      working_dir: options?.workingDir,
      stdin: options?.stdin ?? '',
    }),
    signal: options?.abortSignal,
  })

  if (!resp.ok) {
    const errText = await resp.text()
    callbacks.onError?.(errText || `HTTP ${resp.status}`)
    return
  }

  const reader = resp.body?.getReader()
  if (!reader) {
    callbacks.onError?.('No response body')
    return
  }

  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    let currentEvent = ''
    for (const line of lines) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7).trim()
      } else if (line.startsWith('data: ')) {
        const raw = line.slice(6)
        try {
          const parsed = JSON.parse(raw)
          switch (currentEvent) {
            case 'analysis':
              callbacks.onAnalysis?.(parsed)
              break
            case 'execution_start':
              callbacks.onExecutionStart?.(parsed)
              break
            case 'output':
              callbacks.onOutput?.(typeof parsed === 'string' ? parsed : parsed.data || raw)
              break
            case 'stderr':
              callbacks.onStderr?.(typeof parsed === 'string' ? parsed : parsed.data || raw)
              break
            case 'error':
              callbacks.onError?.(typeof parsed === 'string' ? parsed : String(parsed))
              break
            case 'exit':
            case 'execution_end':
              callbacks.onExit?.(parsed)
              break
            case 'done':
              callbacks.onDone?.(parsed)
              break
          }
        } catch {
          // 非 JSON data，直接作为输出
          if (currentEvent === 'output') {
            callbacks.onOutput?.(raw)
          }
        }
      }
    }
  }
}
