/** 数量 + 单位，如 8公斤、3斤 */
export function formatQuantity(quantity: number, unit = '份'): string {
  const u = unit?.trim() || '份'
  const q = Number.isFinite(quantity) ? quantity : 0
  return `${q}${u}`
}
