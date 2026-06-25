import { createRouter, createWebHistory } from 'vue-router'
import { getAccessToken } from '@/constants/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      component: () => import('@/layouts/BlankLayout.vue'),
      children: [{ path: '', name: 'login', component: () => import('@/views/login/Index.vue') }],
    },
    {
      path: '/',
      component: () => import('@/layouts/DefaultLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', redirect: '/dashboard' },
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/dashboard/Index.vue'), meta: { title: '工作台' } },
        { path: 'users/pending', name: 'users-pending', component: () => import('@/views/users/PendingList.vue'), meta: { title: '用户审核' } },
        { path: 'users', name: 'users', component: () => import('@/views/users/UserList.vue'), meta: { title: '全部用户' } },
        { path: 'chats', name: 'chats', component: () => import('@/views/chats/ChatList.vue'), meta: { title: '群列表' } },
        { path: 'chats/subscriptions', name: 'subscriptions', component: () => import('@/views/chats/SubscriptionOverview.vue'), meta: { title: '订阅总览' } },
        { path: 'analyze/review', name: 'analyze-review', component: () => import('@/views/analyze/ReviewQueue.vue'), meta: { title: '解析复核' } },
        { path: 'stats/orders', name: 'stats-orders', component: () => import('@/views/stats/OrderLines.vue'), meta: { title: '订单明细' } },
        { path: 'catalog/products', name: 'catalog-products', component: () => import('@/views/catalog/ProductList.vue'), meta: { title: '产品库' } },
        { path: 'analyze/replay', name: 'analyze-replay', component: () => import('@/views/analyze/ReplayTool.vue'), meta: { title: '重跑解析' } },
        { path: 'broadcasts', name: 'broadcasts', component: () => import('@/views/broadcasts/AuditLog.vue'), meta: { title: '群发审计' } },
        { path: 'agent/chat', name: 'agent-chat', component: () => import('@/views/agent/Chat.vue'), meta: { title: 'Agent 助手' } },
        { path: 'system/settings', name: 'system-settings', component: () => import('@/views/system/Settings.vue'), meta: { title: '系统配置' } },
        { path: 'system/status', name: 'system-status', component: () => import('@/views/system/Status.vue'), meta: { title: '服务状态' } },
      ],
    },
  ],
})

router.beforeEach((to) => {
  if (to.meta.requiresAuth && !getAccessToken()) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && getAccessToken()) {
    return { path: '/dashboard' }
  }
})

export default router
