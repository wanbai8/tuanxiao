<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const token = ref('')
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  if (!token.value.trim()) {
    ElMessage.warning('请输入管理员令牌')
    return
  }
  loading.value = true
  try {
    const res = await fetch('/api/v1/admin/settings/schema', {
      headers: { 'X-Admin-Token': token.value.trim() },
    })
    if (!res.ok) throw new ApiError('令牌无效', res.status)
    auth.login(token.value.trim())
    ElMessage.success('登录成功')
    const redirect = (route.query.redirect as string) || '/dashboard'
    router.replace(redirect)
  } catch (e) {
    ElMessage.error(e instanceof ApiError ? e.message : '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <el-card class="card" shadow="hover">
      <h1>团效助手 · 管理端</h1>
      <p class="hint">输入 <code>config/.env</code> 中的 <code>ADMIN_TOKEN</code></p>
      <el-form @submit.prevent="submit">
        <el-form-item label="管理员令牌">
          <el-input v-model="token" type="password" show-password placeholder="ADMIN_TOKEN" />
        </el-form-item>
        <el-button type="primary" native-type="submit" :loading="loading" style="width: 100%">
          登录
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
}
.card {
  width: min(400px, 100%);
}
h1 {
  margin: 0 0 8px;
  font-size: 22px;
}
.hint {
  color: var(--tx-muted);
  font-size: 13px;
  margin-bottom: 20px;
}
code {
  background: #f0ebe3;
  padding: 2px 6px;
  border-radius: 4px;
}
</style>
