import { api } from './http'
import type { SettingGroupValues, SettingsSchemaResponse } from '@/types/settings'

export const settingsApi = {
  schema: () => api<SettingsSchemaResponse>('/api/v1/admin/settings/schema'),
  list: () => api<{ groups: SettingGroupValues[] }>('/api/v1/admin/settings'),
  getGroup: (group: string) => api<SettingGroupValues>(`/api/v1/admin/settings/${group}`),
  updateGroup: (group: string, values: Record<string, string | null>) =>
    api<SettingGroupValues>(`/api/v1/admin/settings/${group}`, {
      method: 'PUT',
      body: JSON.stringify({ values }),
    }),
}

export type { SettingGroupValues, SettingsSchemaResponse }
