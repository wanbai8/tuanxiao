<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { chatsApi } from '@/api'
import type { SubscriptionRow } from '@/types/settings'

const loading = ref(false)
const items = ref<SubscriptionRow[]>([])

onMounted(async () => {
  loading.value = true
  try {
    items.value = (await chatsApi.subscriptions()).items
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <PageHeader title="订阅总览" subtitle="用户 × 群订阅关系" />
    <el-alert
      v-if="!items.length && !loading"
      type="info"
      show-icon
      :closable="false"
      title="暂无订阅"
      class="mb"
    />
    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="用户" prop="nickname" />
      <el-table-column label="群名" prop="chat_name" min-width="200" />
      <el-table-column label="订阅时间" prop="subscribed_at" width="180" />
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
