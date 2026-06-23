<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { settingsApi } from '@/api/settings'

interface Probe {
  name: string
  status: 'ok' | 'fail' | 'unknown'
  detail: string
}

const probes = ref<Probe[]>([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  const list: Probe[] = []

  try {
    const h = await fetch('/health')
    const j = await h.json()
    list.push({
      name: 'API',
      status: j.service === 'tuanxiao-api' ? 'ok' : 'fail',
      detail: JSON.stringify(j),
    })
  } catch (e) {
    list.push({ name: 'API', status: 'fail', detail: String(e) })
  }

  try {
    await settingsApi.schema()
    list.push({ name: '管理端鉴权', status: 'ok', detail: 'X-Admin-Token 有效' })
  } catch {
    list.push({ name: '管理端鉴权', status: 'fail', detail: '令牌无效或未登录' })
  }

  try {
    const groups = await settingsApi.list()
    const ollama = groups.groups.find((g) => g.group === 'ollama')
    const base = ollama?.items.find((i) => i.key === 'base_url')?.display_value || ''
    if (base) {
      const r = await fetch(`${base.replace(/\/$/, '')}/api/tags`, { mode: 'cors' }).catch(() => null)
      list.push({
        name: 'Ollama',
        status: r?.ok ? 'ok' : 'unknown',
        detail: base + (r?.ok ? ' 可达' : ' 未检测（可能跨域或离线）'),
      })
    } else {
      list.push({ name: 'Ollama', status: 'unknown', detail: '未配置地址' })
    }
  } catch {
    list.push({ name: 'Ollama', status: 'unknown', detail: '跳过' })
  }

  const app = (await settingsApi.list()).groups.find((g) => g.group === 'app')
  const tunnel = app?.items.find((i) => i.key === 'tunnel_public_url')?.display_value
  if (tunnel) {
    try {
      const r = await fetch(`${tunnel.replace(/\/$/, '')}/health`)
      list.push({ name: '公网隧道', status: r.ok ? 'ok' : 'fail', detail: tunnel })
    } catch {
      list.push({ name: '公网隧道', status: 'fail', detail: tunnel })
    }
  } else {
    list.push({ name: '公网隧道', status: 'unknown', detail: '未配置 tunnel_public_url' })
  }

  list.push({ name: 'Collector', status: 'unknown', detail: '待 collector 进程接入' })
  list.push({ name: 'Redis', status: 'unknown', detail: '待健康探针接入' })

  probes.value = list
  loading.value = false
})

function tagType(s: Probe['status']) {
  return s === 'ok' ? 'success' : s === 'fail' ? 'danger' : 'info'
}
</script>

<template>
  <div>
    <PageHeader title="服务状态" subtitle="各组件连通性探测" />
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
