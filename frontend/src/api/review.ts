import http from './index'

export interface ReviewIssue {
  id: string
  severity: number
  severity_label: string
  severity_color: string
  category: string
  title: string
  description: string
  file_path: string
  line_start: number
  line_end: number
  code_snippet: string
  suggestion: string
  auto_fixable: boolean
  rule_id: string
  cwe_id: string
  owasp_category: string
}

export interface ReviewResult {
  scores: Record<string, number>
  results: Array<{
    reviewer_name: string
    issues: ReviewIssue[]
    stats: Record<string, number>
  }>
  summary: string
}

export interface ReviewAnalyzeRequest {
  code: string
  language: string
  modes?: string[]
  file_path?: string
  session_id?: string
}

export interface ReviewAnalyzeResponse {
  review_id: string
  result: ReviewResult
  scores: Record<string, number>
  summary: string
  execution_time_ms: number
}

export interface ReviewHistoryItem {
  id: string
  session_id: string | null
  file_path: string
  language: string
  scores: Record<string, number>
  modes: string[]
  status: string
  execution_time_ms: number
  created_at: string
  issue_count: number
}

export interface FixResult {
  success: boolean
  original_code: string
  fixed_code: string
  fixed_count: number
  failed_count: number
  model_used: string
}

export const reviewApi = {
  async analyze(params: ReviewAnalyzeRequest): Promise<ReviewAnalyzeResponse> {
    const res = await http.post<ReviewAnalyzeResponse>('/review/analyze', params)
    return res.data
  },

  async autoFix(params: {
    review_id: string
    issue_ids: string[]
    code: string
  }): Promise<FixResult> {
    const res = await http.post<FixResult>('/review/auto-fix', null, {
      params: {
        review_id: params.review_id,
        issue_ids: JSON.stringify(params.issue_ids),
      },
      data: { code: params.code },
    } as any)
    return res.data
  },

  async getHistory(sessionId: string = '', limit: number = 20): Promise<ReviewHistoryItem[]> {
    const res = await http.get<ReviewHistoryItem[]>('/review/history/' + sessionId, {
      params: { limit },
    })
    return res.data
  },

  async getDetail(reviewId: string): Promise<any> {
    const res = await http.get('/review/' + reviewId)
    return res.data
  },

  async deleteReview(reviewId: string): Promise<void> {
    await http.delete('/review/' + reviewId)
  },

  async quickCheck(code: string, language: string = 'python', filePath?: string): Promise<{
    success: boolean
    result?: ReviewResult
    scores?: Record<string, number>
    summary?: string
    error?: string
  }> {
    const res = await http.post('/review/quick-check', null, {
      params: { code, language, file_path: filePath },
    })
    return res.data
  },

  async getStats(sessionId?: string): Promise<{
    total_reviews: number
    total_issues: number
    avg_issues_per_review: number
    category_stats: Record<string, number>
    severity_stats: Record<string, number>
  }> {
    const res = await http.get('/review/stats/overview', {
      params: { session_id: sessionId },
    })
    return res.data
  },
}
