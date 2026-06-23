<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { broadcastsApi } from '@/api'
import type { BroadcastAuditItem } from '@/types/settings'

const loading = ref(false)
const items = ref<BroadcastAuditItem[]>([])

onMounted(async () => {
  loading.value = true
  try {
    items.value = (await broadcastsApi.list()).items
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <PageHeader title="群发审计" subtitle="查看群发任务记录（只读）" />
    <el-alert
      v-if="!items.length && !loading"
      type="info"
      show-icon
      :closable="false"
      title="暂无群发记录"
      class="mb"
    />
    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="发起人" prop="operator_name" width="120" />
      <el-table-column label="群数" prop="chat_count" width="80" />
      <el-table-column label="内容摘要" prop="content_preview" min-width="200" show-overflow-tooltip />
      <el-table-column label="状态" prop="status" width="100" />
      <el-table-column label="时间" prop="created_at" width="170" />
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
