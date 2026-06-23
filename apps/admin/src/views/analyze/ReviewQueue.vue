<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { analyzeApi } from '@/api'
import type { ReviewQueueItem } from '@/types/settings'

const loading = ref(false)
const items = ref<ReviewQueueItem[]>([])

onMounted(async () => {
  loading.value = true
  try {
    items.value = (await analyzeApi.queue()).items
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <PageHeader title="解析复核" subtitle="低置信度消息人工确认" />
    <el-alert
      v-if="!items.length && !loading"
      type="success"
      show-icon
      :closable="false"
      title="复核队列为空"
      description="analyzer 运行后，需人工判定的消息会出现在此。"
      class="mb"
    />
    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="群名" prop="chat_name" width="160" />
      <el-table-column label="原文" prop="message_text" min-width="200" show-overflow-tooltip />
      <el-table-column label="机器解析" prop="parsed_summary" min-width="160" />
      <el-table-column label="置信度" prop="confidence" width="90" />
      <el-table-column label="时间" prop="created_at" width="170" />
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
