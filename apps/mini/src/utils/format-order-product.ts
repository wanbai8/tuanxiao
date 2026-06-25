/** 订单行展示：SPU + 口味规格 */
export function formatOrderProductName(name: string, spec?: string): string {
  const n = (name || '').trim()
  const s = (spec || '').trim()
  if (!s || s === n) return n
  return `${n}（${s}）`
}
