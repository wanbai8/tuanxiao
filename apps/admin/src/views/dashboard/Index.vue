<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/PageHeader.vue'
import { dashboardApi } from '@/api'
import type { DashboardOverview } from '@/types/settings'

const router = useRouter()
const data = ref<DashboardOverview | null>(null)
const health = ref('')

onMounted(async () => {
  data.value = await dashboardApi.overview()
  try {
    const h = await fetch('/health')
    health.value = h.ok ? '正常' : '异常'
  } catch {
    health.value = '不可达'
  }
})

const cards = [
  { key: 'pending_users', label: '待审核用户', path: '/users/pending', color: '#d81e1e' },
  { key: 'active_users', label: '已激活用户', path: '/users', color: '#c58e4b' },
  { key: 'pending_reviews', label: '待复核消息', path: '/analyze/review', color: '#e6a23c' },
  { key: 'subscribed_chats', label: '已订阅群', path: '/chats', color: '#409eff' },
] as const

const parseMetrics = computed(() => {
  if (!data.value) return null
  return [
    { label: '订单行总数', value: data.value.order_lines_total },
    { label: '规则自动通过', value: `${data.value.rule_auto_ok}（${data.value.rule_auto_ok_pct}%）` },
    { label: 'LLM 待复核', value: `${data.value.llm_pending}（${data.value.llm_pending_pct}%）` },
    { label: '未知产品待复核', value: data.value.unknown_product_pending },
    { label: '产品库 SKU 数', value: data.value.catalog_products },
  ]
})
</script>

<template>
  <div>
    <PageHeader title="工作台" subtitle="运维总览与快捷入口" />
    <el-row :gutter="16" v-if="data">
      <el-col v-for="c in cards" :key="c.key" :span="6">
        <el-card shadow="hover" class="stat-card" @click="router.push(c.path)">
          <div class="stat-value" :style="{ color: c.color }">{{ data[c.key] }}</div>
          <div class="stat-label">{{ c.label }}</div>
        </el-card>
      </el-col>
    </el-row>
    <el-card v-if="parseMetrics" class="mt" shadow="never">
      <template #header>解析可信指标</template>
      <el-descriptions :column="3" border>
        <el-descriptions-item v-for="m in parseMetrics" :key="m.label" :label="m.label">
          {{ m.value }}
        </el-descriptions-item>
      </el-descriptions>
    </el-card>
    <el-card class="mt" shadow="never">
      <template #header>系统状态</template>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="API">{{ data?.api_status || '-' }}</el-descriptions-item>
        <el-descriptions-item label="健康检查">{{ health }}</el-descriptions-item>
        <el-descriptions-item label="今日群发">{{ data?.broadcasts_today ?? 0 }}</el-descriptions-item>
        <el-descriptions-item label="已拒绝用户">{{ data?.rejected_users ?? 0 }}</el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<style scoped>
.stat-card {
  cursor: pointer;
  margin-bottom: 16px;
}
.stat-value {
  font-size: 32px;
  font-weight: 700;
}
.stat-label {
  color: var(--tx-muted);
  margin-top: 4px;
}
.mt {
  margin-top: 8px;
}
</style>
