<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { usersApi } from '@/api'
import type { UserPublic } from '@/types/settings'

const loading = ref(false)
const users = ref<UserPublic[]>([])
const filterStatus = ref('')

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

const roleOptions = [
  { label: '团长', value: 'leader' },
  { label: '合伙人', value: 'partner' },
  { label: '超管', value: 'super_admin' },
]
</script>

<template>
  <div>
    <PageHeader title="全部用户" subtitle="查看与调整角色" />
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
    </el-table>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
</style>
