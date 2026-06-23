<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { usersApi } from '@/api'
import type { UserPublic } from '@/types/settings'

const tab = ref('pending')
const loading = ref(false)
const users = ref<UserPublic[]>([])

const statusMap: Record<string, string> = {
  pending: 'pending',
  active: 'active',
  rejected: 'rejected',
}

async function load() {
  loading.value = true
  try {
    const res = await usersApi.list(statusMap[tab.value])
    users.value = res.items
  } finally {
    loading.value = false
  }
}

onMounted(load)

const pendingCount = computed(() => (tab.value === 'pending' ? users.value.length : 0))

function maskPhone(phone: string) {
  if (phone.length < 7) return phone || '-'
  return phone.slice(0, 3) + '****' + phone.slice(-4)
}

async function approve(user: UserPublic) {
  await usersApi.update(user.id, { status: 'active' })
  ElMessage.success('已通过')
  load()
}

async function reject(user: UserPublic) {
  await ElMessageBox.confirm(`拒绝用户「${user.nickname || user.id}」？`, '确认')
  await usersApi.update(user.id, { status: 'rejected' })
  ElMessage.success('已拒绝')
  load()
}
</script>

<template>
  <div>
    <PageHeader title="用户审核" subtitle="团长 / 合伙人注册审核">
      <el-badge v-if="pendingCount" :value="pendingCount" type="danger" />
    </PageHeader>
    <el-tabs v-model="tab" @tab-change="() => load()">
      <el-tab-pane label="待审核" name="pending" />
      <el-tab-pane label="已通过" name="active" />
      <el-tab-pane label="已拒绝" name="rejected" />
    </el-tabs>
    <el-table v-loading="loading" :data="users" stripe>
      <el-table-column label="昵称" prop="nickname" min-width="120">
        <template #default="{ row }">{{ row.nickname || '未设置' }}</template>
      </el-table-column>
      <el-table-column label="手机号" min-width="120">
        <template #default="{ row }">{{ maskPhone(row.phone) }}</template>
      </el-table-column>
      <el-table-column label="角色" prop="role" width="100" />
      <el-table-column label="OpenID" min-width="160">
        <template #default="{ row }">{{ row.id.slice(0, 8) }}…</template>
      </el-table-column>
      <el-table-column v-if="tab === 'pending'" label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button type="primary" size="small" @click="approve(row)">通过</el-button>
          <el-button type="danger" size="small" plain @click="reject(row)">拒绝</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-empty v-if="!loading && !users.length" description="暂无用户" />
  </div>
</template>
