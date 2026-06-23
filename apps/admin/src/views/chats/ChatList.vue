<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { chatsApi } from '@/api'
import type { ChatAdminItem } from '@/types/settings'

const loading = ref(false)
const items = ref<ChatAdminItem[]>([])

onMounted(async () => {
  loading.value = true
  try {
    items.value = (await chatsApi.list()).items
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <PageHeader title="群列表" subtitle="全站已注册群（collector 接入后展示）" />
    <el-alert
      v-if="!items.length && !loading"
      type="info"
      show-icon
      :closable="false"
      title="暂无群数据"
      description="启动 collector 并订阅群后，此处将展示群名、消息数与订阅人数。"
      class="mb"
    />
    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="群名" prop="name" min-width="200" />
      <el-table-column label="订阅人数" prop="subscriber_count" width="100" />
      <el-table-column label="消息数" prop="message_count" width="100" />
      <el-table-column label="最近活跃" prop="last_active_at" min-width="160" />
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
