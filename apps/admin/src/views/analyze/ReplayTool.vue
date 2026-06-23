<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import { analyzeApi } from '@/api'

const form = ref({
  chat_names: '',
  date_from: '',
  date_to: '',
})
const loading = ref(false)

async function submit() {
  const names = form.value.chat_names
    .split(/[,，\n]/)
    .map((s) => s.trim())
    .filter(Boolean)
  if (!names.length || !form.value.date_from || !form.value.date_to) {
    ElMessage.warning('请填写群名与时间范围')
    return
  }
  loading.value = true
  try {
    const res = await analyzeApi.replay({
      chat_names: names,
      date_from: form.value.date_from,
      date_to: form.value.date_to,
    })
    ElMessage.success(res.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <PageHeader title="重跑解析" subtitle="指定群与时间范围重新解析" />
    <el-card shadow="never" style="max-width: 560px">
      <el-form label-width="100px" @submit.prevent="submit">
        <el-form-item label="群名">
          <el-input
            v-model="form.chat_names"
            type="textarea"
            :rows="3"
            placeholder="多个群用逗号或换行分隔"
          />
        </el-form-item>
        <el-form-item label="开始日期">
          <el-date-picker v-model="form.date_from" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="结束日期">
          <el-date-picker v-model="form.date_to" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="submit">提交重跑</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>
