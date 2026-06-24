<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import BuyerAvatar from '@/components/BuyerAvatar.vue'
import { chatsApi, statsApi } from '@/api'
import type { AdminOrderLine, ChatAdminItem } from '@/types/settings'

const loading = ref(false)
const items = ref<AdminOrderLine[]>([])
const chats = ref<ChatAdminItem[]>([])
const chatId = ref('')
const product = ref('')
const dateFrom = ref(todayIso())
const dateTo = ref(todayIso())

const chatOptions = computed(() => chats.value)

function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

async function loadChats() {
  chats.value = (await chatsApi.list()).items
}

async function load() {
  loading.value = true
  try {
    const res = await statsApi.orders({
      from: dateFrom.value,
      to: dateTo.value,
      chat_id: chatId.value || undefined,
      product: product.value.trim() || undefined,
    })
    items.value = res.items
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadChats()
  await load()
})
</script>

<template>
  <div>
    <PageHeader title="订单明细" subtitle="全站接龙明细（只读）" />
    <el-form inline class="filter mb">
      <el-form-item label="开始">
        <el-date-picker v-model="dateFrom" type="date" value-format="YYYY-MM-DD" />
      </el-form-item>
      <el-form-item label="结束">
        <el-date-picker v-model="dateTo" type="date" value-format="YYYY-MM-DD" />
      </el-form-item>
      <el-form-item label="群聊">
        <el-select v-model="chatId" clearable filterable placeholder="全部" style="width: 220px">
          <el-option v-for="c in chatOptions" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="商品">
        <el-input v-model="product" clearable placeholder="模糊匹配" style="width: 160px" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="loading" @click="load">查询</el-button>
      </el-form-item>
    </el-form>

    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="团员" min-width="150">
        <template #default="{ row }">
          <BuyerAvatar
            :path="row.buyer_avatar_url"
            :nickname="row.buyer_nickname"
          />
        </template>
      </el-table-column>
      <el-table-column label="群名" prop="chat_name" min-width="140" show-overflow-tooltip />
      <el-table-column label="商品" prop="product_name" min-width="120" show-overflow-tooltip />
      <el-table-column label="数量" width="100">
        <template #default="{ row }">{{ row.quantity }}{{ row.unit }}</template>
      </el-table-column>
      <el-table-column label="可信度" width="90">
        <template #default="{ row }">
          {{ Math.round((row.confidence_score ?? 0) * 100) }}%
        </template>
      </el-table-column>
      <el-table-column label="时间" prop="message_at" width="170" />
      <el-table-column label="原文" prop="raw_text" min-width="180" show-overflow-tooltip />
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
