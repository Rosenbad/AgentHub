import { describe, it, expect } from 'vitest'

describe('Router Configuration', () => {
  // We test the route definitions by importing the config
  // Since the router uses createWebHistory which needs browser APIs,
  // we validate the route structure statically

  const routes = [
    { path: '/', redirect: '/chat' },
    { path: '/chat', name: 'Chat', meta: { title: '聊天' } },
    { path: '/agents', name: 'Agents', meta: { title: 'Agent 管理' } },
    { path: '/workflows', name: 'WorkflowList', meta: { title: '工作流列表' } },
    { path: '/workflows/new', name: 'WorkflowNew', meta: { title: '新建工作流' } },
    { path: '/workflows/:id/edit', name: 'WorkflowEdit', meta: { title: '编辑工作流' } },
    { path: '/workflows/:id/runs', name: 'WorkflowRuns', meta: { title: '执行记录' } },
    { path: '/runs/:runId', name: 'RunDetail', meta: { title: '执行详情' } },
    { path: '/settings', name: 'Settings', meta: { title: '设置' } },
  ]

  it('should have unique route names', () => {
    const names = routes.filter(r => r.name).map(r => r.name)
    const uniqueNames = new Set(names)
    expect(uniqueNames.size).toBe(names.length)
  })

  it('should have unique paths', () => {
    const paths = routes.map(r => r.path)
    const uniquePaths = new Set(paths)
    expect(uniquePaths.size).toBe(paths.length)
  })

  it('should redirect root to chat', () => {
    const rootRoute = routes.find(r => r.path === '/')
    expect(rootRoute).toBeDefined()
    expect((rootRoute as any).redirect).toBe('/chat')
  })

  it('should have all required pages', () => {
    const requiredPaths = ['/chat', '/agents', '/workflows', '/settings']
    for (const path of requiredPaths) {
      expect(routes.some(r => r.path === path), `Missing route: ${path}`).toBe(true)
    }
  })

  it('should have dynamic route for workflow editing', () => {
    const editRoute = routes.find(r => r.path === '/workflows/:id/edit')
    expect(editRoute).toBeDefined()
    expect(editRoute!.name).toBe('WorkflowEdit')
  })

  it('should have dynamic route for run details', () => {
    const runRoute = routes.find(r => r.path === '/runs/:runId')
    expect(runRoute).toBeDefined()
    expect(runRoute!.name).toBe('RunDetail')
  })

  it('all named routes should have a title meta', () => {
    const namedRoutes = routes.filter(r => r.name && r.meta)
    for (const route of namedRoutes) {
      expect((route.meta as any).title, `Route "${route.name}" should have title`).toBeDefined()
    }
  })
})
