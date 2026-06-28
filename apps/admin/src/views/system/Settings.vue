<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { settingsApi } from '@/api/settings'
import { api } from '@/api/http'
import type { SettingGroupSchema, SettingGroupValues } from '@/types/settings'

const activeTab = ref('')
const schema = ref<SettingGroupSchema[]>([])
const values = ref<Record<string, SettingGroupValues>>({})
const forms = ref<Record<string, Record<string, string>>>({})
const loading = ref(false)
const saving = ref(false)
const kitSyncing = ref(false)
const kitStatus = ref<{
  enabled: boolean
  source: string
  base_url: string
  subscription_id: string
  callback_url: string
  health: { ok?: boolean }
} | null>(null)

const showWechatKitTools = computed(() => activeTab.value === 'wechat_kit')

async function loadKitStatus() {
  try {
    kitStatus.value = await api<typeof kitStatus.value>('/api/v1/admin/wechat-kit/status')
  } catch {
    kitStatus.value = null
  }
}

async function syncWechatKit() {
  kitSyncing.value = true
  try {
    const res = await api<{ ok: boolean; subscription_id?: string; message: string }>(
      '/api/v1/admin/wechat-kit/sync',
      { method: 'POST' },
    )
    ElMessage.success(res.message || '已同步')
    await loadGroup('wechat_kit')
    await loadKitStatus()
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : '同步失败'
    ElMessage.error(msg)
  } finally {
    kitSyncing.value = false
  }
}

async function loadGroup(group: string) {
  const data = await settingsApi.getGroup(group)
  values.value[group] = data
  const f: Record<string, string> = {}
  for (const item of data.items) {
    f[item.key] = item.is_secret ? '' : item.display_value
  }
  forms.value[group] = f
}

onMounted(async () => {
  loading.value = true
  try {
    const res = await settingsApi.schema()
    schema.value = res.groups
    if (res.groups.length) {
      activeTab.value = res.groups[0].group
      await Promise.all(res.groups.map((g) => loadGroup(g.group)))
      await loadKitStatus()
    }
  } finally {
    loading.value = false
  }
})

async function save(group: string) {
  saving.value = true
  try {
    const payload: Record<string, string | null> = {}
    for (const [k, v] of Object.entries(forms.value[group] || {})) {
      payload[k] = v === '' ? null : v
    }
    await settingsApi.updateGroup(group, payload)
    ElMessage.success('已保存')
    await loadGroup(group)
    if (group === 'wechat_kit' || group === 'app') {
      await loadKitStatus()
    }
  } finally {
    saving.value = false
  }
}

function fieldComponent(fieldType: string) {
  if (fieldType === 'textarea') return 'textarea'
  if (fieldType === 'boolean') return 'switch'
  return 'input'
}
</script>

<template>
  <div v-loading="loading">
    <PageHeader title="系统配置" subtitle="微信、支付、WechatKit、应用、大模型" />
    <el-tabs v-model="activeTab">
      <el-tab-pane v-for="g in schema" :key="g.group" :label="g.label" :name="g.group">
        <p class="desc">{{ g.description }}</p>
        <el-alert
          v-if="g.group === 'wechat_kit' && kitStatus"
          class="kit-alert"
          :type="kitStatus.enabled && kitStatus.health?.ok ? 'success' : 'info'"
          :closable="false"
          show-icon
        >
          <template #title>
            {{
              kitStatus.enabled
                ? kitStatus.health?.ok
                  ? 'WechatKit 已连通'
                  : 'WechatKit 未连通'
                : '未启用远程桥'
            }}
          </template>
          <div v-if="kitStatus.enabled" class="kit-meta">
            <div v-if="kitStatus.callback_url">回调：{{ kitStatus.callback_url }}</div>
            <div v-if="kitStatus.subscription_id">订阅 ID：{{ kitStatus.subscription_id }}</div>
          </div>
        </el-alert>
        <el-form label-width="140px" style="max-width: 640px" v-if="forms[g.group]">
          <el-form-item v-for="f in g.fields" :key="f.key" :label="f.label">
            <template v-if="fieldComponent(f.field_type) === 'switch'">
              <el-switch
                v-model="forms[g.group][f.key]"
                active-value="true"
                inactive-value="false"
              />
            </template>
            <template v-else-if="fieldComponent(f.field_type) === 'textarea'">
              <el-input
                v-model="forms[g.group][f.key]"
                type="textarea"
                :rows="6"
                :placeholder="f.is_secret ? '留空则不修改' : f.description"
              />
            </template>
            <template v-else>
              <el-input
                v-model="forms[g.group][f.key]"
                :placeholder="
                  f.is_secret
                    ? values[g.group]?.items.find((i) => i.key === f.key)?.display_value || '留空则不修改'
                    : f.description
                "
              />
            </template>
            <div v-if="f.description" class="field-hint">{{ f.description }}</div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="saving" @click="save(g.group)">保存</el-button>
            <el-button
              v-if="g.group === 'wechat_kit'"
              :loading="kitSyncing"
              @click="syncWechatKit"
            >
              同步 Webhook 订阅
            </el-button>
          </el-form-item>
        </el-form>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.desc {
  color: var(--tx-muted);
  font-size: 13px;
  margin: 0 0 16px;
}
.field-hint {
  font-size: 12px;
  color: var(--tx-muted);
  margin-top: 4px;
  line-height: 1.4;
}
.kit-alert {
  margin-bottom: 16px;
  max-width: 640px;
}
.kit-meta {
  font-size: 12px;
  line-height: 1.6;
  word-break: break-all;
}
</style>
