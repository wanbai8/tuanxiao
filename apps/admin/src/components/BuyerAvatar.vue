<script setup lang="ts">
import { computed } from 'vue'
import { resolveAvatarUrl } from '@/utils/avatar'

const props = withDefaults(
  defineProps<{
    path?: string | null
    nickname?: string
    size?: number
    showName?: boolean
  }>(),
  {
    path: '',
    nickname: '',
    size: 28,
    showName: true,
  },
)

const src = computed(() => resolveAvatarUrl(props.path))
const fallback = computed(() => (props.nickname || '?').slice(0, 1))
</script>

<template>
  <div class="buyer-avatar">
    <el-avatar :size="size" :src="src || undefined">{{ fallback }}</el-avatar>
    <span v-if="showName && nickname" class="buyer-name">{{ nickname }}</span>
  </div>
</template>

<style scoped>
.buyer-avatar {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.buyer-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
