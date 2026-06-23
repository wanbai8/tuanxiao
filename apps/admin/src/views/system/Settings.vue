<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { settingsApi } from '@/api/settings'
import type { SettingGroupSchema, SettingGroupValues } from '@/types/settings'

const activeTab = ref('')
const schema = ref<SettingGroupSchema[]>([])
const values = ref<Record<string, SettingGroupValues>>({})
const forms = ref<Record<string, Record<string, string>>>({})
const loading = ref(false)
const saving = ref(false)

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
    <PageHeader title="系统配置" subtitle="微信、支付、应用、大模型" />
    <el-tabs v-model="activeTab">
      <el-tab-pane v-for="g in schema" :key="g.group" :label="g.label" :name="g.group">
        <p class="desc">{{ g.description }}</p>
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
</style>
