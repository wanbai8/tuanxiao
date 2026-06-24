<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { usersApi } from '@/api'
import type { UserPublic } from '@/types/settings'

const loading = ref(false)
const users = ref<UserPublic[]>([])
const filterStatus = ref('')

const rechargeVisible = ref(false)
const rechargeUser = ref<UserPublic | null>(null)
const rechargeDays = ref(30)
const rechargeLoading = ref(false)

const rechargePresets = [7, 30, 90, 180, 365]

async function load() {
  loading.value = true
  try {
    const res = await usersApi.list(filterStatus.value || undefined)
    users.value = res.items
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function changeRole(user: UserPublic, role: string) {
  await usersApi.update(user.id, { role })
  ElMessage.success('角色已更新')
  load()
}

function fmtExpiry(user: UserPublic): string {
  if (!user.trial_ends_at) return '永久'
  return new Date(user.trial_ends_at).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function trialTag(user: UserPublic): { type: 'success' | 'warning' | 'info' | 'danger'; text: string } {
  if (!user.trial_ends_at) return { type: 'info', text: '不限期' }
  if (user.trial_active === false) return { type: 'danger', text: '已过期' }
  const days = user.trial_days_remaining ?? 0
  if (days === 0) return { type: 'warning', text: '今日到期' }
  return { type: 'success', text: `剩余 ${days} 天` }
}

function openRecharge(user: UserPublic) {
  rechargeUser.value = user
  rechargeDays.value = 30
  rechargeVisible.value = true
}

async function confirmRecharge() {
  if (!rechargeUser.value || rechargeDays.value < 1) return
  rechargeLoading.value = true
  try {
    await usersApi.update(rechargeUser.value.id, { extend_trial_days: rechargeDays.value })
    ElMessage.success(`已为 ${rechargeUser.value.nickname || '用户'} 充值 ${rechargeDays.value} 天`)
    rechargeVisible.value = false
    load()
  } finally {
    rechargeLoading.value = false
  }
}

const roleOptions = [
  { label: '团长', value: 'leader' },
  { label: '合伙人', value: 'partner' },
  { label: '超管', value: 'super_admin' },
]
</script>

<template>
  <div>
    <PageHeader title="全部用户" subtitle="查看角色、到期时间与线下充值" />
    <div class="toolbar">
      <el-select v-model="filterStatus" placeholder="状态筛选" clearable style="width: 160px" @change="load">
        <el-option label="待审核" value="pending" />
        <el-option label="已激活" value="active" />
        <el-option label="已拒绝" value="rejected" />
      </el-select>
      <el-button @click="load">刷新</el-button>
    </div>
    <el-table v-loading="loading" :data="users" stripe>
      <el-table-column label="昵称" prop="nickname" />
      <el-table-column label="手机" prop="phone" />
      <el-table-column label="状态" prop="status" width="100" />
      <el-table-column label="到期时间" min-width="180">
        <template #default="{ row }">
          <div>{{ fmtExpiry(row) }}</div>
          <el-tag size="small" :type="trialTag(row).type" style="margin-top: 4px">
            {{ trialTag(row).text }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="角色" width="160">
        <template #default="{ row }">
          <el-select
            :model-value="row.role"
            size="small"
            @change="(v: string) => changeRole(row, v)"
          >
            <el-option v-for="o in roleOptions" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.role !== 'super_admin'"
            type="primary"
            link
            @click="openRecharge(row)"
          >
            充值
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="rechargeVisible" title="线下充值" width="400px" destroy-on-close>
      <p v-if="rechargeUser" class="recharge-hint">
        为 <strong>{{ rechargeUser.nickname || rechargeUser.phone || '用户' }}</strong> 延长使用时长
      </p>
      <p v-if="rechargeUser?.trial_ends_at" class="recharge-current">
        当前到期：{{ fmtExpiry(rechargeUser) }}
      </p>
      <div class="preset-row">
        <el-button
          v-for="d in rechargePresets"
          :key="d"
          :type="rechargeDays === d ? 'primary' : 'default'"
          size="small"
          @click="rechargeDays = d"
        >
          {{ d }} 天
        </el-button>
      </div>
      <el-form-item label="自定义天数" style="margin-top: 16px">
        <el-input-number v-model="rechargeDays" :min="1" :max="365" :step="1" />
      </el-form-item>
      <template #footer>
        <el-button @click="rechargeVisible = false">取消</el-button>
        <el-button type="primary" :loading="rechargeLoading" @click="confirmRecharge">
          确认充值 {{ rechargeDays }} 天
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
.recharge-hint {
  margin: 0 0 8px;
}
.recharge-current {
  margin: 0 0 12px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.preset-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
