import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/chat',
    },
    {
      path: '/chat',
      name: 'Chat',
      component: () => import('@/views/ChatView.vue'),
      meta: { title: '聊天' },
    },
    {
      path: '/agents',
      name: 'Agents',
      component: () => import('@/views/AgentsView.vue'),
      meta: { title: 'Agent 管理' },
    },
    {
      path: '/workflows',
      name: 'WorkflowList',
      component: () => import('@/views/WorkflowList.vue'),
      meta: { title: '工作流列表' },
    },
    {
      path: '/workflows/new',
      name: 'WorkflowNew',
      component: () => import('@/views/WorkflowEditor.vue'),
      meta: { title: '新建工作流' },
    },
    {
      path: '/workflows/:id/edit',
      name: 'WorkflowEdit',
      component: () => import('@/views/WorkflowEditor.vue'),
      meta: { title: '编辑工作流' },
    },
    {
      path: '/workflows/:id/runs',
      name: 'WorkflowRuns',
      component: () => import('@/views/WorkflowRuns.vue'),
      meta: { title: '执行记录' },
    },
    {
      path: '/runs/:runId',
      name: 'RunDetail',
      component: () => import('@/views/RunDetail.vue'),
      meta: { title: '执行详情' },
    },
    {
      path: '/deploy',
      name: 'Workbench',
      component: () => import('@/views/DeployWorkbench.vue'),
      meta: { title: '工作台' },
    },
    {
      path: '/settings',
      name: 'Settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: { title: '设置' },
    },
    {
      path: '/memory',
      name: 'Memory',
      component: () => import('@/views/MemoryView.vue'),
      meta: { title: '记忆管理' },
    },
    {
      path: '/shared/chat/:token',
      name: 'SharedChat',
      component: () => import('@/views/SharedChatView.vue'),
      meta: { title: '分享的对话', public: true },
    },
  ],
})

// 路由守卫：检查 API Key 认证状态
router.beforeEach((to, _from, next) => {
  // 设置页面标题
  if (to.meta.title) {
    document.title = `${to.meta.title} - AgentHub`
  }

  // 公开路由直接放行
  if (to.meta.public) {
    return next()
  }

  // 检查是否已配置 API Key
  const storedKey = localStorage.getItem('agentHub_api_key')
  const authConfigured = localStorage.getItem('agentHub_auth_configured')

  // 如果后端要求认证但本地没有 key，跳转到设置页（首次使用引导）
  if (authConfigured === 'true' && !storedKey && to.name !== 'Settings') {
    return next({ name: 'Settings' })
  }

  next()
})

export default router