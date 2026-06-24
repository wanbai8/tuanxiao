<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { systemApi } from '@/api'

interface Probe {
  name: string
  status: 'ok' | 'fail' | 'unknown'
  detail: string
}

const probes = ref<Probe[]>([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    const res = await systemApi.status()
    probes.value = res.items.map((p) => ({
      name: p.name,
      status: (p.status === 'ok' || p.status === 'fail' ? p.status : 'unknown') as Probe['status'],
      detail: p.detail,
    }))
  } finally {
    loading.value = false
  }
})

function tagType(s: Probe['status']) {
  return s === 'ok' ? 'success' : s === 'fail' ? 'danger' : 'info'
}
</script>

<template>
  <div>
    <PageHeader title="服务状态" subtitle="各组件连通性探测（服务端探测）" />
    <el-table v-loading="loading" :data="probes" stripe>
      <el-table-column label="组件" prop="name" width="140" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="tagType(row.status)">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="详情" prop="detail" min-width="280" show-overflow-tooltip />
    </el-table>
  </div>
</template>
