<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import BuyerAvatar from '@/components/BuyerAvatar.vue'
import { analyzeApi, catalogApi } from '@/api'
import type { CatalogProduct, ReviewQueueItem } from '@/types/settings'

type TabKey = 'all' | 'llm' | 'unknown'

const loading = ref(false)
const activeTab = ref<TabKey>('all')
const items = ref<ReviewQueueItem[]>([])
const catalogByUser = ref<Record<string, CatalogProduct[]>>({})
const selectedCatalog = ref<Record<string, string>>({})

async function load() {
  loading.value = true
  try {
    items.value = (await analyzeApi.queue(activeTab.value)).items
    for (const row of items.value) {
      const pick = row.catalog_id || row.suggested_catalog_id
      if (pick) {
        selectedCatalog.value[row.order_line_id] = pick
      }
      if (row.owner_user_id) {
        await ensureCatalog(row.owner_user_id)
      }
    }
  } finally {
    loading.value = false
  }
}

async function ensureCatalog(userId: string) {
  if (catalogByUser.value[userId]) return
  catalogByUser.value[userId] = await catalogApi.list(userId)
}

function catalogOptions(row: ReviewQueueItem): CatalogProduct[] {
  if (!row.owner_user_id) return []
  return catalogByUser.value[row.owner_user_id] || []
}

onMounted(load)
watch(activeTab, load)

const rerunning = ref<string | null>(null)
const approving = ref<string | null>(null)

async function approve(row: ReviewQueueItem) {
  const catalogId =
    selectedCatalog.value[row.order_line_id] || row.suggested_catalog_id || row.catalog_id || undefined
  approving.value = row.order_line_id
  try {
    await analyzeApi.approve({
      order_line_id: row.order_line_id,
      corrected_product: row.product_name,
      corrected_quantity: row.quantity,
      corrected_unit: row.unit,
      catalog_id: catalogId,
      alias: row.product_name,
    })
    ElMessage.success(catalogId ? '已通过并记住别名' : '已通过（未匹配到 SKU）')
    await load()
  } catch (e) {
    ElMessage.error(e instanceof Error ? e.message : '通过失败')
  } finally {
    approving.value = null
  }
}

function isAutoMatched(row: ReviewQueueItem): boolean {
  const pick = selectedCatalog.value[row.order_line_id]
  return row.auto_matched && !!pick && pick === row.suggested_catalog_id
}

async function reject(row: ReviewQueueItem) {
  try {
    await ElMessageBox.confirm('确认驳回该解析结果？', '驳回')
    await analyzeApi.reject({ order_line_id: row.order_line_id })
    ElMessage.success('已驳回')
    await load()
  } catch (e) {
    if (e === 'cancel' || (e as { message?: string })?.message === 'cancel') return
    ElMessage.error(e instanceof Error ? e.message : '驳回失败')
  }
}

async function requeueLlm(row: ReviewQueueItem) {
  await ElMessageBox.confirm(
    '将删除该消息下全部待复核行，并强制用 LLM 重新解析原文。同一条消息的多行会一并替换。是否继续？',
    '重跑 LLM',
    { type: 'warning' },
  )
  rerunning.value = row.order_line_id
  try {
    const res = await analyzeApi.requeueLlm({ order_line_id: row.order_line_id })
    ElMessage.success(`重跑完成：${res.order_lines} 条待复核（${res.status}）`)
    await load()
  } finally {
    rerunning.value = null
  }
}
</script>

<template>
  <div>
    <PageHeader title="解析复核" subtitle="LLM / 未知产品待人工确认" />
    <el-tabs v-model="activeTab" class="mb">
      <el-tab-pane label="全部待复核" name="all" />
      <el-tab-pane label="模型解析" name="llm" />
      <el-tab-pane label="未知产品" name="unknown" />
    </el-tabs>
    <el-alert
      v-if="!items.length && !loading"
      type="success"
      show-icon
      :closable="false"
      title="复核队列为空"
      class="mb"
    />
    <el-table
      v-loading="loading"
      :data="items"
      stripe
      :default-sort="{ prop: 'created_at', order: 'descending' }"
    >
      <el-table-column label="群名" prop="chat_name" width="140" />
      <el-table-column label="团员" min-width="140">
        <template #default="{ row }">
          <BuyerAvatar
            :path="row.buyer_avatar_url"
            :nickname="row.buyer_nickname"
          />
        </template>
      </el-table-column>
      <el-table-column label="来源" prop="parse_source" width="70" />
      <el-table-column label="原文" prop="message_text" min-width="160" show-overflow-tooltip />
      <el-table-column label="机器解析" min-width="140">
        <template #default="{ row }">
          <el-input v-model="row.product_name" size="small" class="mb-xs" />
          <el-input-number v-model="row.quantity" size="small" :min="0.01" :step="0.5" :precision="2" />
          <el-input v-model="row.unit" size="small" class="mt-xs" style="width: 72px" />
        </template>
      </el-table-column>
      <el-table-column label="绑定产品" min-width="200">
        <template #default="{ row }">
          <div v-if="row.owner_user_id" class="catalog-cell">
            <el-select
              v-model="selectedCatalog[row.order_line_id]"
              placeholder="选择 SKU"
              filterable
              clearable
              size="small"
              style="width: 100%"
              @focus="ensureCatalog(row.owner_user_id)"
            >
              <el-option
                v-for="p in catalogOptions(row)"
                :key="p.id"
                :label="`${p.canonical_name}${p.spec ? ` (${p.spec})` : ''}`"
                :value="p.id"
              />
            </el-select>
            <el-tag v-if="isAutoMatched(row)" size="small" type="success" class="auto-tag">自动匹配</el-tag>
          </div>
          <span v-else class="muted">无订阅团长</span>
        </template>
      </el-table-column>
      <el-table-column label="可信度" width="100" prop="confidence" sortable>
        <template #default="{ row }">
          <el-tag
            size="small"
            :type="row.confidence >= 0.85 ? 'success' : row.confidence >= 0.55 ? 'warning' : 'danger'"
          >
            {{ Math.round(row.confidence * 100) }}%
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="备注" prop="match_note" width="110" show-overflow-tooltip />
      <el-table-column label="时间" prop="created_at" width="170" sortable />
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button
            type="primary"
            link
            :loading="approving === row.order_line_id"
            @click="approve(row)"
          >通过</el-button>
          <el-button
            type="warning"
            link
            :loading="rerunning === row.order_line_id"
            @click="requeueLlm(row)"
          >
            重跑LLM
          </el-button>
          <el-button type="danger" link @click="reject(row)">驳回</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}
.mb-xs {
  margin-bottom: 4px;
}
.mt-xs {
  margin-top: 4px;
}
.muted {
  color: var(--tx-muted);
  font-size: 12px;
}
.catalog-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.auto-tag {
  align-self: flex-start;
}
</style>
