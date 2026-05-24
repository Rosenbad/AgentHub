/**
 * 桌面通知工具：封装浏览器 Notification API
 *
 * 功能：
 * - 请求通知权限
 * - 显示桌面通知
 * - 通知点击时聚焦窗口
 * - 支持音效播放
 */

let permissionGranted = false

/**
 * 请求桌面通知权限
 */
export async function requestNotificationPermission(): Promise<boolean> {
  if (!('Notification' in window)) {
    console.warn('浏览器不支持桌面通知')
    return false
  }

  if (Notification.permission === 'granted') {
    permissionGranted = true
    return true
  }

  if (Notification.permission === 'denied') {
    console.warn('桌面通知权限已被拒绝')
    return false
  }

  const permission = await Notification.requestPermission()
  permissionGranted = permission === 'granted'
  return permissionGranted
}

/**
 * 检查通知权限是否已授予
 */
export function hasNotificationPermission(): boolean {
  if (!('Notification' in window)) return false
  return Notification.permission === 'granted'
}

/**
 * 显示桌面通知
 */
export function showDesktopNotification(
  title: string,
  options?: {
    body?: string
    icon?: string
    tag?: string
    onClick?: () => void
  },
): Notification | null {
  if (!hasNotificationPermission()) return null

  try {
    const notification = new Notification(title, {
      body: options?.body,
      icon: options?.icon || '/favicon.ico',
      tag: options?.tag || 'agenthub',
      silent: false,
    })

    notification.onclick = () => {
      window.focus()
      options?.onClick?.()
      notification.close()
    }

    // Auto close after 8 seconds
    setTimeout(() => notification.close(), 8000)

    return notification
  } catch (e) {
    console.error('显示通知失败:', e)
    return null
  }
}

/**
 * Agent 完成通知
 */
export function notifyAgentComplete(agentType: string, summary?: string) {
  return showDesktopNotification(`Agent "${agentType}" 完成`, {
    body: summary?.slice(0, 100) || '任务执行完成',
    tag: `agent-complete-${agentType}`,
  })
}

/**
 * Agent 错误通知
 */
export function notifyAgentError(agentType: string, error?: string) {
  return showDesktopNotification(`Agent "${agentType}" 出错`, {
    body: error?.slice(0, 100) || '执行过程中发生错误',
    tag: `agent-error-${agentType}`,
  })
}

/**
 * 人工审查请求通知
 */
export function notifyHumanReview(taskDescription?: string) {
  return showDesktopNotification('需要人工审查', {
    body: taskDescription?.slice(0, 100) || '有任务等待人工确认',
    tag: 'human-review',
  })
}

/**
 * 新消息通知
 */
export function notifyNewMessage(sender: string, content?: string) {
  return showDesktopNotification(`来自 ${sender} 的消息`, {
    body: content?.slice(0, 100),
    tag: `new-message-${sender}`,
  })
}

/**
 * 播放提示音
 */
export function playNotificationSound(type: 'complete' | 'error' | 'message' = 'message') {
  try {
    const audio = new Audio(`/sounds/${type}.mp3`)
    audio.volume = 0.3
    audio.play().catch(() => {
      // Silently fail if audio can't play
    })
  } catch {
    // Silently fail
  }
}
