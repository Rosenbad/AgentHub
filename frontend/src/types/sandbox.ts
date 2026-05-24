/**
 * 沙箱相关类型定义
 */

/** 风险级别 */
export enum RiskLevel {
  LOW = 1,
  MEDIUM = 2,
  HIGH = 3,
  CRITICAL = 4,
}

/** 操作预览项 */
export interface OperationPreview {
  id: string
  operation_type: string
  code_snippet: string
  line_number: number
  risk_level: string
  risk_label: string
  description: string
  safe_alternative?: string
  requires_confirmation: boolean
}

/** 分析响应 */
export interface AnalyzeResponse {
  total_operations: number
  critical_count: number
  high_count: number
  medium_count: number
  low_count: number
  overall_risk_level: string
  overall_risk_label: string
  can_auto_execute: boolean
  operations: OperationPreview[]
  warnings: string[]
}

/** 风险级别映射 */
export const RISK_LABELS: Record<string, { label: string; color: string; bgColor: string }> = {
  CRITICAL: { label: '🔴 致命', color: '#DC2626', bgColor: '#FEE2E2' },
  HIGH: { label: '🟠 高危', color: '#EA580C', bgColor: '#FFEDD5' },
  MEDIUM: { label: '🟡 中等', color: '#CA8A04', bgColor: '#FEF9C3' },
  LOW: { label: '🟢 低风险', color: '#16A34A', bgColor: '#DCFCE7' },
}

/** 预览卡片响应 */
export interface PreviewCardResponse {
  title: string
  subtitle: string
  summary: {
    total_operations: number
    risk_breakdown: {
      critical: number
      high: number
      medium: number
      low: number
    }
    overall_risk_level: string
    can_auto_execute: boolean
  }
  execution_summary: string
  operations: {
    critical: any[]
    high: any[]
    medium: any[]
    low: any[]
  }
  warnings: string[]
  ui: {
    confirm_button_text: string
    cancel_button_text: string
    requires_review: boolean
  }
}

/** 执行响应 */
export interface ExecutionResponse {
  status: 'pending' | 'running' | 'completed' | 'failed' | 'timeout' | 'cancelled'
  stdout: string
  stderr: string
  exit_code: number
  execution_time: number
  error_message?: string
  container_id?: string
  docker_available: boolean
  metadata: any
}

/** 沙箱状态响应 */
export interface SandboxStatusResponse {
  docker_available: boolean
  docker_error?: string
  agent_permissions: Record<string, {
    type: string
    permission_level: string
    permission_value: number
    docker_image: string
    timeout_seconds: number
    customized: boolean
  }>
}

/** 权限级别 */
export enum PermissionLevel {
  READ_ONLY = 1,
  PROJECT_WRITE = 2,
  FULL_FS = 3,
}

/** 权限级别映射 */
export const PERMISSION_LABELS: Record<number, { label: string; description: string }> = {
  1: { label: '只读', description: '仅能读取指定文件' },
  2: { label: '项目可写', description: '可修改当前项目文件' },
  3: { label: '完整访问', description: '全文件系统访问（高风险）' },
}

/** 沙箱配置 */
export interface SandboxSettings {
  enabled: boolean
  permissionLevel: PermissionLevel
  dockerImage: string
  memoryLimit: string
  cpuLimit: number
  timeoutSeconds: number
  allowedCommands: string[]
  allowedPaths: string[]
  networkEnabled: boolean
}
