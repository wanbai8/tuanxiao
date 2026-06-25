/** 群聊展示名：优先用户维护的简称，与后端 chat_display_name 一致 */

export function fallbackShortName(fullName: string, maxLen = 8): string {
  const plain = (fullName || '')
    .replace(
      /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE00}-\u{FEFF}\u{1F000}-\u{1F02F}\u{200D}\u{20E3}]/gu,
      '',
    )
    .replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '')
  const base = plain || (fullName || '').trim()
  if (base.length > maxLen) return `${base.slice(0, maxLen)}…`
  return base || '群聊'
}

export function chatDisplayName(item: {
  name: string
  short_name?: string
  display_name?: string
}): string {
  const fromApi = (item.display_name || '').trim()
  if (fromApi) return fromApi
  const short = (item.short_name || '').trim()
  if (short) return short
  return fallbackShortName(item.name)
}

export function compareChatDisplayName(
  a: { name: string; short_name?: string; display_name?: string },
  b: { name: string; short_name?: string; display_name?: string },
): number {
  return chatDisplayName(a).localeCompare(chatDisplayName(b), 'zh-CN')
}

export function sortSubscriptionsForFilter<
  T extends { name: string; short_name?: string; display_name?: string },
>(items: T[]): T[] {
  return [...items].sort(compareChatDisplayName)
}
