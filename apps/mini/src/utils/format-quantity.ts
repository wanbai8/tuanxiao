/** 数量 + 单位，如 8公斤、0.5公斤 */
export function formatQuantity(quantity: number, unit = '份'): string {
  const u = unit?.trim() || '份'
  const q = Number.isFinite(quantity) ? quantity : 0
  const s = Number.isInteger(q) ? String(q) : String(parseFloat(q.toFixed(3)))
  return `${s}${u}`
}
