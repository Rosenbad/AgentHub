export interface AgentCategory {
  key: string
  label: string
  icon: string
  color: string
  agentTypes: string[]
  matchTags: string[]
}

export const AGENT_CATEGORIES: AgentCategory[] = [
  {
    key: 'core',
    label: '核心引擎',
    icon: 'Cpu',
    color: '#409eff',
    agentTypes: ['llm', 'orchestrator'],
    matchTags: [],
  },
  {
    key: 'code',
    label: '代码与部署',
    icon: 'Monitor',
    color: '#e6a23c',
    agentTypes: ['code', 'deploy', 'preview'],
    matchTags: ['开发', 'debug', 'automation', 'browser', 'workflow', 'security'],
  },
  {
    key: 'search',
    label: '搜索与研究',
    icon: 'Search',
    color: '#f56c6c',
    agentTypes: ['search', 'research'],
    matchTags: ['新闻', 'news', '阅读', 'academic', '学术', '资讯'],
  },
  {
    key: 'content',
    label: '内容创作',
    icon: 'EditPen',
    color: '#e91e63',
    agentTypes: ['contentwriter', 'translator', 'summarizer'],
    matchTags: ['写作', '自媒体', '内容', 'AI检测', '润色', 'AI'],
  },
  {
    key: 'self-media',
    label: '自媒体运营',
    icon: 'VideoCamera',
    color: '#ff6b6b',
    agentTypes: [],
    matchTags: ['xiaohongshu', 'douyin', 'wechat', '小红书', '抖音', '微信', '运营'],
  },
  {
    key: 'dev-tools',
    label: '开发辅助',
    icon: 'SetUp',
    color: '#9c27b0',
    agentTypes: [],
    matchTags: ['pua', '团队', '协作', 'agent', 'memory', '进化', '记忆'],
  },
  {
    key: 'office',
    label: '办公效率',
    icon: 'Calendar',
    color: '#00bcd4',
    agentTypes: [],
    matchTags: ['feishu', 'ppt', '文档', '办公', '效率', 'calendar', '日历'],
  },
  {
    key: 'finance',
    label: '金融',
    icon: 'TrendCharts',
    color: '#f56c6c',
    agentTypes: [],
    matchTags: ['stock', '股票', '金融', '投资', 'A-share'],
  },
  {
    key: 'data',
    label: '数据分析',
    icon: 'DataLine',
    color: '#3498db',
    agentTypes: ['dataanalysis'],
    matchTags: ['数据分析', 'data', 'analysis'],
  },
  {
    key: 'tools',
    label: '工具',
    icon: 'Printer',
    color: '#b37feb',
    agentTypes: ['print', 'save'],
    matchTags: [],
  },
  {
    key: 'design',
    label: '图像设计',
    icon: 'Picture',
    color: '#e91e63',
    agentTypes: [],
    matchTags: ['infographic', '信息图', '设计', '可视化', '封面', '图片'],
  },
  {
    key: 'lifestyle',
    label: '生活方式',
    icon: 'Coffee',
    color: '#795548',
    agentTypes: [],
    matchTags: ['bazi', '八字', '命理', 'fortune'],
  },
]

/** Agent 类型 → 图标名称映射 */
export const AGENT_ICON_MAP: Record<string, string> = {
  llm: 'ChatDotRound',
  orchestrator: 'Connection',
  code: 'Monitor',
  deploy: 'Upload',
  preview: 'View',
  search: 'Search',
  research: 'DataAnalysis',
  contentwriter: 'EditPen',
  translator: 'Promotion',
  summarizer: 'Document',
  dataanalysis: 'DataLine',
  print: 'Printer',
  save: 'FolderOpened',
  claude_code: 'Monitor',
  codex: 'Key',
  custom: 'Setting',
}

/** 外部 Agent 适配器类型颜色 */
export const ADAPTER_COLORS: Record<string, string> = {
  claude_code: '#6366f1',
  codex: '#10b981',
  custom: '#8b5cf6',
}
