<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  DataAnalysis,
  User,
  ChatDotRound,
  DocumentChecked,
  Promotion,
  Setting,
  Monitor,
  SwitchButton,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const active = computed(() => route.path)

const menus = [
  { path: '/dashboard', title: '工作台', icon: DataAnalysis },
  { path: '/users/pending', title: '用户审核', icon: User },
  { path: '/users', title: '全部用户', icon: User },
  { path: '/chats', title: '群列表', icon: ChatDotRound },
  { path: '/chats/subscriptions', title: '订阅总览', icon: ChatDotRound },
  { path: '/analyze/review', title: '解析复核', icon: DocumentChecked },
  { path: '/analyze/replay', title: '重跑解析', icon: DocumentChecked },
  { path: '/broadcasts', title: '群发审计', icon: Promotion },
  { path: '/system/settings', title: '系统配置', icon: Setting },
  { path: '/system/status', title: '服务状态', icon: Monitor },
]

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <el-container class="layout">
    <el-aside width="220px" class="aside">
      <div class="brand">团效助手</div>
      <el-menu :default-active="active" router class="menu">
        <el-menu-item v-for="m in menus" :key="m.path" :index="m.path">
          <el-icon><component :is="m.icon" /></el-icon>
          <span>{{ m.title }}</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span class="title">{{ (route.meta.title as string) || '管理端' }}</span>
        <el-button text :icon="SwitchButton" @click="logout">退出</el-button>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.layout {
  min-height: 100vh;
}
.aside {
  background: var(--tx-sidebar);
  color: #fff;
}
.brand {
  padding: 20px 16px;
  font-size: 18px;
  font-weight: 600;
  color: var(--tx-gold-light);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.menu {
  border-right: none;
  background: transparent;
}
.menu :deep(.el-menu-item) {
  color: rgba(255, 255, 255, 0.75);
}
.menu :deep(.el-menu-item.is-active) {
  color: #fff;
  background: rgba(197, 142, 75, 0.25);
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--tx-card);
  border-bottom: 1px solid #e8e4dc;
}
.title {
  font-size: 16px;
  font-weight: 600;
}
.main {
  padding: 20px;
}
</style>
