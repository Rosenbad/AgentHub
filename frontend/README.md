# AgentHub 前端

这是 [AgentHub](file:///c:/Users/32407/Desktop/AgentHub/README.md) AI Agent 工作流引擎的前端项目。

## 📋 技术栈

- Vue 3.5.34
- TypeScript 6.0.2
- Vite 8.0.12
- Pinia 3.0.4 (状态管理)
- Element Plus 2.14.0 (UI 组件库)
- Vue Flow 1.48.2 (DAG 可视化)
- Vue Router 4.6.4 (路由)
- Axios 1.16.0 (HTTP 客户端)

## 🚀 快速开始

### 安装依赖

```bash
npm install
```

### 开发模式

```bash
npm run dev
```

前端将在 http://127.0.0.1:5173 启动

**注意**: 确保后端已在 http://127.0.0.1:8088 运行。

### 构建生产版本

```bash
npm run build
```

### 预览构建结果

```bash
npm run preview
```

### 运行测试

```bash
# 单次运行
npm run test

# 监听模式
npm run test:watch
```

## 📁 项目结构

```
frontend/
├── src/
│   ├── main.ts                  # 应用入口
│   ├── App.vue                  # 根组件
│   ├── style.css                # 全局样式
│   ├── router/index.ts          # 路由配置
│   ├── types/index.ts           # TypeScript 类型定义
│   ├── types/sandbox.ts         # 沙箱相关类型
│   ├── api/index.ts             # Axios 封装和 API 调用
│   ├── api/review.ts            # 代码审查 API
│   ├── api/sandbox.ts           # 沙箱 API
│   ├── stores/                  # Pinia 状态管理
│   │   ├── chat.ts
│   │   ├── settings.ts
│   │   ├── workPanel.ts
│   │   ├── workflow.ts
│   │   └── workflowEditor.ts
│   ├── constants/               # 共享常量
│   │   ├── agentColors.ts       # Agent 颜色映射
│   │   ├── slashCommands.ts     # 斜杠命令
│   │   └── workflowNodes.ts     # 工作流节点定义
│   ├── utils/                   # 工具函数
│   │   └── sse.ts               # SSE 解析工具
│   ├── views/                   # 页面视图
│   │   ├── ChatView.vue         # 聊天页面
│   │   ├── AgentsView.vue       # Agent 管理页面
│   │   ├── WorkflowList.vue     # 工作流列表页面
│   │   ├── WorkflowEditor.vue   # 工作流编辑页面
│   │   ├── WorkflowRuns.vue     # 执行历史页面
│   │   ├── RunDetail.vue        # 执行详情页面
│   │   └── SettingsView.vue     # 设置页面
│   ├── components/              # 通用组件
│   │   ├── workflow/            # 工作流专用组件
│   │   │   ├── NodeContextMenu.vue
│   │   │   ├── NodeLibrary.vue
│   │   │   ├── PropertyPanel.vue
│   │   │   ├── RunHistoryPanel.vue
│   │   │   ├── TemplateMarket.vue
│   │   │   ├── WorkflowToolbar.vue
│   │   │   └── nodes/           # 自定义节点组件
│   │   │       ├── AgentNode.vue
│   │   │       ├── TriggerNode.vue
│   │   │       ├── LogicNode.vue
│   │   │       ├── ToolNode.vue
│   │   │       └── EndNode.vue
│   │   ├── AgentDashboard.vue
│   │   ├── AgentMentionPanel.vue
│   │   ├── AuditPanel.vue
│   │   ├── CodeDiffView.vue
│   │   ├── CommandPalette.vue
│   │   ├── DagEditor.vue
│   │   ├── DeployPanel.vue
│   │   ├── DiffPanel.vue
│   │   ├── HumanReviewDialog.vue
│   │   ├── InjectionLogCard.vue
│   │   ├── KnowledgeBasePanel.vue
│   │   ├── KnowledgeItemCard.vue
│   │   ├── MarketplacePanel.vue
│   │   ├── MemoryPanel.vue
│   │   ├── MessageBubble.vue
│   │   ├── MonacoEditor.vue
│   │   ├── Onboarding.vue
│   │   ├── PipelineProgress.vue
│   │   ├── PreviewPanel.vue
│   │   ├── ProjectInfoCard.vue
│   │   ├── ReviewPanel.vue
│   │   ├── RightPanel.vue
│   │   ├── SandboxPreview.vue
│   │   ├── SearchResultCard.vue
│   │   ├── SessionSidebar.vue
│   │   ├── SlashCommandMenu.vue
│   │   ├── WebPreview.vue
│   │   └── WorkflowLogs.vue
│   └── vite-env.d.ts
├── public/                      # 静态资源
├── index.html                   # HTML 模板
├── package.json                 # 依赖配置
├── tsconfig.json                # TypeScript 配置
├── tsconfig.node.json
└── vite.config.ts               # Vite 配置
```

## 🔧 配置说明

### Vite 代理

Vite 已配置自动代理 `/api` 请求到后端：

```typescript
// vite.config.ts
proxy: {
  '/api': {
    target: 'http://127.0.0.1:8088',
    changeOrigin: true
  }
}
```

### 环境变量

可在项目根目录创建 `.env` 文件：

```env
VITE_API_BASE_URL=/api
VITE_APP_TITLE=AgentHub
```

## 📊 页面路由

| 路由 | 页面 | 功能 |
|------|------|------|
| `/` | 重定向至 `/chat` | - |
| `/chat` | ChatView | 多 Agent 聊天 |
| `/agents` | AgentsView | Agent 管理 |
| `/workflows` | WorkflowList | 工作流列表 |
| `/workflows/new` | WorkflowEditor | 新建工作流 |
| `/workflows/:id/edit` | WorkflowEditor | 编辑工作流 |
| `/workflows/:id/runs` | WorkflowRuns | 执行历史 |
| `/runs/:runId` | RunDetail | 执行详情 |
| `/settings` | SettingsView | 设置页面 |

## 🎯 核心功能模块

### 1. 工作流编辑器 (WorkflowEditor.vue)

- Vue Flow 可视化 DAG 编辑
- 拖拽节点连线
- 节点右键菜单
- 节点属性配置
- 快捷键面板
- 自动布局
- 撤销/重做
- 模板市场集成

### 2. 聊天界面 (ChatView.vue)

- 单 Agent / 多 Agent 聊天模式
- @ 提及 Agent
- 斜杠命令 (Slash Commands)
- 消息搜索
- 会话配置
- 流水线状态显示
- 超时检测

### 3. Agent 管理 (AgentsView.vue)

- Agent 列表
- Agent 配置
- 模板导入/导出
- Agent 市场浏览

### 4. 设置页面 (SettingsView.vue)

- LLM 配置
- Agent 权限
- 知识库管理
- 项目扫描
- 系统设置

## 🔗 相关文档

- [项目主 README](file:///c:/Users/32407/Desktop/AgentHub/README.md)
- [项目总结](file:///c:/Users/32407/Desktop/AgentHub/PROJECT_SUMMARY.md)
- [TypeScript 类型定义](file:///c:/Users/32407/Desktop/AgentHub/frontend/src/types/index.ts)
- [API 封装](file:///c:/Users/32407/Desktop/AgentHub/frontend/src/api/index.ts)
- [工作流节点定义](file:///c:/Users/32407/Desktop/AgentHub/frontend/src/constants/workflowNodes.ts)

---

**最后更新**: 2026-05-16
