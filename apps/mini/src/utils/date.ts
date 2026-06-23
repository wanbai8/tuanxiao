export function pad2(n: number) {
  return n < 10 ? `0${n}` : `${n}`
}

export function formatDate(d: Date) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
}

export function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

export function formatShortDate(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const now = new Date()
  const isToday =
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  if (isToday) return `今天 ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  const isYesterday =
    d.getFullYear() === yesterday.getFullYear() &&
    d.getMonth() === yesterday.getMonth() &&
    d.getDate() === yesterday.getDate()
  if (isYesterday) return '昨天'
  return `${pad2(d.getMonth() + 1)}月${pad2(d.getDate())}日`
}

export function getGreeting() {
  const h = new Date().getHours()
  if (h < 6) return '夜深了'
  if (h < 12) return '早上好'
  if (h < 14) return '中午好'
  if (h < 18) return '下午好'
  return '晚上好'
}

export function getWeekdayLabel(d = new Date()) {
  const labels = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  return labels[d.getDay()]
}

export function getDateHeader(d = new Date()) {
  return `${d.getMonth() + 1}月${d.getDate()}日 ${getWeekdayLabel(d)}`
}

export function getPresetRange(preset: 'today' | 'yesterday' | 'week') {
  const now = new Date()
  const start = new Date(now)
  const end = new Date(now)
  if (preset === 'yesterday') {
    start.setDate(now.getDate() - 1)
    end.setDate(now.getDate() - 1)
  } else if (preset === 'week') {
    start.setDate(now.getDate() - 6)
  }
  return { from: formatDate(start), to: formatDate(end) }
}
