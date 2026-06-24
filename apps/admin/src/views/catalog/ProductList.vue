<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { catalogApi } from '@/api'
import type { CatalogProduct } from '@/types/settings'

const userId = ref('')
const loading = ref(false)
const items = ref<CatalogProduct[]>([])
const form = ref({
  canonical_name: '',
  spec: '',
  unit: '份',
  unit_price: 0,
})

async function load() {
  if (!userId.value.trim()) {
    ElMessage.warning('请填写团长 user_id')
    return
  }
  loading.value = true
  try {
    items.value = await catalogApi.list(userId.value.trim())
  } finally {
    loading.value = false
  }
}

async function create() {
  if (!userId.value.trim() || !form.value.canonical_name.trim()) return
  await catalogApi.create({
    user_id: userId.value.trim(),
    ...form.value,
  })
  ElMessage.success('已创建')
  form.value.canonical_name = ''
  await load()
}

async function remove(row: CatalogProduct) {
  await ElMessageBox.confirm(`删除「${row.canonical_name}」？`, '确认')
  await catalogApi.remove(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(() => {
  if (userId.value) load()
})
</script>

<template>
  <div>
    <PageHeader title="产品库" subtitle="团长标准 SKU 与群聊别名匹配" />
    <el-form inline class="mb">
      <el-form-item label="团长 user_id">
        <el-input v-model="userId" style="width: 280px" />
      </el-form-item>
      <el-button type="primary" @click="load">加载</el-button>
    </el-form>
    <el-card class="mb" shadow="never">
      <template #header>新增产品</template>
      <el-form inline>
        <el-form-item label="标准名">
          <el-input v-model="form.canonical_name" />
        </el-form-item>
        <el-form-item label="单位">
          <el-input v-model="form.unit" style="width: 80px" />
        </el-form-item>
        <el-form-item label="单价">
          <el-input-number v-model="form.unit_price" :min="0" :step="0.1" />
        </el-form-item>
        <el-button type="primary" @click="create">添加</el-button>
      </el-form>
    </el-card>
    <el-table v-loading="loading" :data="items" stripe>
      <el-table-column label="标准名" prop="canonical_name" />
      <el-table-column label="规格" prop="spec" width="100" />
      <el-table-column label="单位" prop="unit" width="80" />
      <el-table-column label="单价" prop="unit_price" width="90" />
      <el-table-column label="启用" width="80">
        <template #default="{ row }">{{ row.enabled ? '是' : '否' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button type="danger" link @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
</style>
