export const SORT_OPTIONS = [
  { value: 'default', label: '默认' },
  { value: 'price', label: '价格从低到高' },
  { value: 'damage', label: '伤害从高到低' },
  { value: 'rpm', label: '射速从高到低' },
  { value: 'usage', label: '使用率从高到低' },
]

export const SIDE_LABELS = { T: 'T 阵营', CT: 'CT 阵营', both: '双方通用' }

export function money(value) {
  return `$${Number(value || 0).toLocaleString('en-US')}`
}

// 皮肤参考估价（人民币，演示口径）
export function cny(value) {
  return `¥${Math.round(Number(value || 0)).toLocaleString('en-US')}`
}

export function pct(value) {
  const num = Number(value || 0)
  if (num < 0.1) return '<0.1%'
  return `${num.toFixed(1)}%`
}

export function trim(value) {
  return String(Number(value || 0).toFixed(2)).replace(/\.?0+$/, '')
}

export function tierClass(tier) {
  return `tier-${String(tier || 'c').toLowerCase()}`
}

export function floatText(skin) {
  const min = Number(skin?.min_float ?? 0)
  const max = Number(skin?.max_float ?? 1)
  return `${min.toFixed(2)} – ${max.toFixed(2)}`
}

export function withAlpha(hex, alpha) {
  const raw = String(hex || '').replace('#', '')
  if (raw.length !== 6) return `rgba(143, 155, 176, ${alpha})`
  const r = parseInt(raw.slice(0, 2), 16)
  const g = parseInt(raw.slice(2, 4), 16)
  const b = parseInt(raw.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
