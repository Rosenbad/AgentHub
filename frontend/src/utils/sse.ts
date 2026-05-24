export function parseSSEChunk(
  chunk: Uint8Array,
  decoder: TextDecoder,
  buffer: string,
): { events: Array<{ event: string; data: string }>; buffer: string } {
  const text = buffer + decoder.decode(chunk, { stream: true })
  const parts = text.split('\n\n')
  const remaining = parts.pop() || ''

  const events: Array<{ event: string; data: string }> = []

  for (const part of parts) {
    let event = ''
    const dataLines: string[] = []
    for (const line of part.split('\n')) {
      if (line.startsWith('event: ')) {
        event = line.slice(7)
      } else if (line.startsWith('data: ')) {
        dataLines.push(line.slice(6))
      } else if (line.startsWith('data:') && line.length > 5) {
        // 处理不带空格的 data: 格式
        dataLines.push(line.slice(5))
      }
    }
    // 按照 SSE 规范，多行 data 用换行符合并
    const data = dataLines.join('\n')
    if (!event || !data) continue
    events.push({ event, data })
  }

  return { events, buffer: remaining }
}

/**
 * 带重连的 SSE fetch 封装
 * 在网络错误时自动重试，使用指数退避
 */
export async function fetchSSEWithRetry(
  url: string,
  init: RequestInit,
  onStream: (reader: ReadableStreamDefaultReader<Uint8Array>, decoder: TextDecoder) => Promise<void>,
  options: { maxRetries?: number; baseDelay?: number } = {},
): Promise<void> {
  const { maxRetries = 3, baseDelay = 1000 } = options
  let lastError: Error | null = null

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      const resp = await fetch(url, init)
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`)
      }
      const reader = resp.body?.getReader()
      if (!reader) throw new Error('No response body')
      const decoder = new TextDecoder()
      await onStream(reader, decoder)
      return // 成功，退出
    } catch (e: any) {
      lastError = e
      // AbortError 不重试
      if (e.name === 'AbortError') throw e
      // 最后一次尝试失败，抛出错误
      if (attempt >= maxRetries) break
      // 指数退避
      const delay = baseDelay * Math.pow(2, attempt)
      await new Promise(resolve => setTimeout(resolve, delay))
    }
  }

  throw lastError || new Error('SSE connection failed after retries')
}
