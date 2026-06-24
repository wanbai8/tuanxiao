<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, View, Hide } from '@element-plus/icons-vue'
import LoginCharacters from '@/components/login/LoginCharacters.vue'
import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const form = ref({ username: '', password: '' })
const loading = ref(false)
const showPassword = ref(false)
const usernameFocused = ref(false)
const passwordFocused = ref(false)
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  if (!form.value.username.trim() || !form.value.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.login(form.value.username.trim(), form.value.password)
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
    <div class="bg-orbs" aria-hidden="true">
      <span class="orb orb-a" />
      <span class="orb orb-b" />
      <span class="orb orb-c" />
    </div>

    <div class="login-shell">
      <aside class="login-visual">
        <LoginCharacters
          :is-typing="usernameFocused"
          :password-focused="passwordFocused"
          :show-password="showPassword"
          :password-length="form.password.length"
        />
        <div class="visual-copy">
          <p class="eyebrow">TUANXIAO ADMIN</p>
          <h2>团效助手</h2>
          <p class="tagline">接龙统计，一目了然</p>
        </div>
      </aside>

      <main class="login-main">
        <section class="login-card">
          <header class="card-head">
            <h1>欢迎回来</h1>
            <p>登录管理后台，继续你的接龙统计工作</p>
          </header>

          <form class="login-form" @submit.prevent="submit">
            <label class="field">
              <span>用户名</span>
              <el-input
                v-model="form.username"
                size="large"
                autocomplete="username"
                placeholder="请输入用户名"
                :prefix-icon="User"
                @focus="usernameFocused = true"
                @blur="usernameFocused = false"
              />
            </label>

            <label class="field">
              <span>密码</span>
              <el-input
                v-model="form.password"
                size="large"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="请输入密码"
                :prefix-icon="Lock"
                @focus="passwordFocused = true"
                @blur="passwordFocused = false"
              >
                <template #suffix>
                  <button
                    type="button"
                    class="eye-btn"
                    tabindex="-1"
                    :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                    @click="showPassword = !showPassword"
                  >
                    <el-icon><component :is="showPassword ? Hide : View" /></el-icon>
                  </button>
                </template>
              </el-input>
            </label>

            <button type="submit" class="submit-btn" :disabled="loading">
              <span v-if="loading" class="spinner" />
              <span>{{ loading ? '登录中…' : '登 录' }}</span>
            </button>
          </form>
        </section>
      </main>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(ellipse 80% 60% at 20% 10%, rgba(232, 212, 184, 0.55), transparent 60%),
    radial-gradient(ellipse 70% 50% at 90% 80%, rgba(197, 142, 75, 0.18), transparent 55%),
    var(--tx-bg);
}

.bg-orbs {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(48px);
  opacity: 0.55;
  animation: float 14s ease-in-out infinite;
}

.orb-a {
  width: 280px;
  height: 280px;
  left: -60px;
  top: 12%;
  background: #e8d4b8;
}

.orb-b {
  width: 220px;
  height: 220px;
  right: 8%;
  top: 18%;
  background: #c58e4b;
  animation-delay: -4s;
}

.orb-c {
  width: 180px;
  height: 180px;
  left: 42%;
  bottom: 8%;
  background: #f0e6d8;
  animation-delay: -8s;
}

@keyframes float {
  0%,
  100% {
    transform: translate(0, 0) scale(1);
  }
  50% {
    transform: translate(12px, -18px) scale(1.06);
  }
}

.login-shell {
  position: relative;
  z-index: 1;
  width: min(960px, 100%);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 32px;
  align-items: center;
  animation: rise 0.7s cubic-bezier(0.22, 1, 0.36, 1) both;
}

@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(24px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.login-visual {
  padding: 12px 8px;
}

.visual-copy {
  margin-top: 8px;
  text-align: center;
}

.eyebrow {
  margin: 0 0 6px;
  font-size: 11px;
  letter-spacing: 0.22em;
  color: var(--tx-gold);
  font-weight: 600;
}

.visual-copy h2 {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  color: var(--tx-text);
}

.tagline {
  margin: 8px 0 0;
  color: var(--tx-muted);
  font-size: 14px;
}

.login-main {
  display: flex;
  justify-content: center;
}

.login-card {
  width: min(400px, 100%);
  padding: 36px 32px 32px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.65);
  box-shadow:
    0 24px 60px rgba(42, 37, 32, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(16px);
}

.card-head h1 {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
}

.card-head p {
  margin: 8px 0 0;
  color: var(--tx-muted);
  font-size: 14px;
  line-height: 1.5;
}

.login-form {
  margin-top: 28px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field > span {
  font-size: 13px;
  font-weight: 600;
  color: #444;
}

.eye-btn {
  border: none;
  background: transparent;
  padding: 0;
  display: grid;
  place-items: center;
  color: var(--tx-muted);
  cursor: pointer;
}

.eye-btn:hover {
  color: var(--tx-gold);
}

.submit-btn {
  margin-top: 4px;
  height: 46px;
  border: none;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: #fff;
  cursor: pointer;
  background: linear-gradient(135deg, #d4a05e 0%, var(--tx-gold) 45%, #a87338 100%);
  box-shadow: 0 10px 24px rgba(197, 142, 75, 0.35);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    opacity 0.2s ease;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.submit-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 14px 28px rgba(197, 142, 75, 0.42);
}

.submit-btn:active:not(:disabled) {
  transform: translateY(0);
}

.submit-btn:disabled {
  opacity: 0.75;
  cursor: wait;
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.35);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 860px) {
  .login-shell {
    grid-template-columns: 1fr;
    max-width: 420px;
  }

  .login-visual {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .login-shell,
  .orb,
  .spinner {
    animation: none;
  }
}
</style>
