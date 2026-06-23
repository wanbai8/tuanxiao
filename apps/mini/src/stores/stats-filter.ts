import { defineStore } from 'pinia'
import type { DatePreset } from '@/types/business'
import { getPresetRange } from '@/utils/date'

const defaultRange = getPresetRange('today')

export const useStatsFilterStore = defineStore('statsFilter', {
  state: () => ({
    chatIds: [] as string[],
    preset: 'today' as DatePreset,
    from: defaultRange.from,
    to: defaultRange.to,
    product: '' as string,
    statsStale: false,
  }),
  actions: {
    setChatIds(ids: string[]) {
      this.chatIds = ids
    },
    addChatId(id: string) {
      if (!this.chatIds.includes(id)) this.chatIds.push(id)
    },
    removeChatId(id: string) {
      this.chatIds = this.chatIds.filter((c) => c !== id)
    },
    setPreset(preset: DatePreset) {
      this.preset = preset
      if (preset !== 'custom') {
        const range = getPresetRange(preset === 'week' ? 'week' : preset)
        this.from = range.from
        this.to = range.to
      }
    },
    setRange(from: string, to: string) {
      this.preset = 'custom'
      this.from = from
      this.to = to
    },
    drillFromHome(chatId: string) {
      this.chatIds = [chatId]
      this.setPreset('today')
    },
    setProduct(product: string) {
      this.product = product
    },
    clearProduct() {
      this.product = ''
    },
    setStatsStale(stale: boolean) {
      this.statsStale = stale
    },
  },
})
