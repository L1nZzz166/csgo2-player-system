export const REGIONS = [
  { value: 'All', label: '全部' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
]

export function pad(n) {
  return String(n).padStart(2, '0')
}

export function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function parseDay(value) {
  if (!value) return null
  const matched = String(value).trim().match(/(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
  if (!matched) return null
  return { y: Number(matched[1]), m: Number(matched[2]), d: Number(matched[3]) }
}

export function daysInMonth(year, month) {
  return new Date(year, month, 0).getDate()
}

export function formatDayLabel(value) {
  const part = parseDay(value)
  if (!part) return value ? String(value) : '—'
  const date = new Date(part.y, part.m - 1, part.d)
  const week = '日一二三四五六'[date.getDay()]
  return `${part.m}月${part.d}日 周${week}`
}

export function formatRange(start, end) {
  const a = parseDay(start)
  const b = parseDay(end)
  if (!a && !b) return '—'
  if (a && b) return `${a.y}.${pad(a.m)}.${pad(a.d)} - ${b.y}.${pad(b.m)}.${pad(b.d)}`
  const one = a || b
  return `${one.y}.${pad(one.m)}.${pad(one.d)}`
}

export function formatClock(value) {
  if (value == null || value === '') return '--:--'
  const matched = String(value).trim().replace('T', ' ').match(/(\d{1,2}):(\d{2})/)
  if (!matched) return '--:--'
  return `${pad(matched[1])}:${matched[2]}`
}

export function mediaUrl(url) {
  if (!url) return ''
  const text = String(url)
  if (/^https?:\/\//i.test(text) || text.startsWith('data:')) return text
  // 头部静态资源（/media/...）与页面同源：开发环境由 Vite public 提供，部署时由 Nginx 提供
  if (text.startsWith('/')) return text
  return text
}

export function num(value) {
  if (value == null || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

export function displayNum(value, digits = 0) {
  const n = num(value)
  if (n == null) return '—'
  if (digits > 0) return n.toFixed(digits)
  return Number.isInteger(n) ? String(n) : String(Math.round(n * 100) / 100)
}

export function asPercent(value) {
  if (value == null || value === '') return null
  if (typeof value === 'string' && value.trim().endsWith('%')) {
    const n = Number(value.replace('%', '').trim())
    return Number.isFinite(n) ? n : null
  }
  const n = Number(value)
  if (!Number.isFinite(n)) return null
  if (n >= 0 && n <= 1) return n * 100
  return n
}

export function formatPercent(value) {
  const n = asPercent(value)
  if (n == null) return '—'
  return `${Math.round(n)}%`
}

export function formatPrize(value) {
  if (value == null || value === '') return '—'
  if (typeof value === 'number') return `$${value.toLocaleString('en-US')}`
  return String(value)
}

export function regionLabel(value) {
  const text = String(value ?? '').trim()
  const upper = text.toUpperCase()
  const map = {
    EU: '欧洲',
    AM: '美洲',
    AS: '亚洲',
    NA: '北美',
    SA: '南美',
    CN: '中国',
    OC: '大洋洲',
    EUROPE: '欧洲',
    ASIA: '亚洲',
    AMERICAS: '美洲',
    欧洲: '欧洲',
    美洲: '美洲',
    亚洲: '亚洲',
  }
  return map[upper] || map[text] || text || '未知'
}

export function regionCode(value) {
  const text = String(value ?? '').trim()
  const upper = text.toUpperCase()
  const groups = [
    ['EU', ['EU', 'EUROPE', '欧洲', '歐洲']],
    ['AM', ['AM', 'AMERICAS', 'AMERICA', '美洲']],
    ['AS', ['AS', 'ASIA', '亚洲', '亞洲']],
    ['NA', ['NA', '北美']],
    ['SA', ['SA', '南美']],
  ]
  for (const [code, aliases] of groups) {
    if (aliases.some((alias) => alias === text || alias.toUpperCase() === upper)) return code
  }
  return upper
}

export function sameRegion(value, filter) {
  if (!filter || filter === 'All') return true
  const left = regionCode(value)
  const right = regionCode(filter)
  if (!left) return false
  if (left === right) return true
  const americas = new Set(['AM', 'NA', 'SA'])
  return americas.has(right) && americas.has(left)
}

export function normStatus(value) {
  const text = String(value ?? '').trim().toLowerCase()
  if (!text) return ''
  if (['live', 'ongoing', 'running', 'playing', '进行中', '进行', '1'].includes(text)) return 'live'
  if (['finished', 'finish', 'done', 'completed', 'ended', '已结束', '完场', '结束', '2'].includes(text)) return 'finished'
  if (['upcoming', 'pending', 'not_started', 'scheduled', '未开始', '即将开始', '未开赛', '0'].includes(text)) return 'upcoming'
  return ''
}

export function statusText(status, kind = 'match') {
  if (status === 'live') return '进行中'
  if (status === 'finished') return '已结束'
  if (status === 'upcoming') return kind === 'event' ? '即将开始' : '未开始'
  return '未知'
}

export function statusClass(status) {
  if (status === 'live') return 'tag-live'
  if (status === 'upcoming') return 'tag-upcoming'
  return 'tag-finished'
}

export function formatBo(value) {
  if (value == null || value === '') return ''
  const text = String(value).trim().toUpperCase()
  if (text.startsWith('BO')) return text
  if (/^\d+$/.test(text)) return `BO${text}`
  return text
}

export function cleanParams(params) {
  const out = {}
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value != null && value !== '' && value !== false) out[key] = value
  })
  return out
}

export function delayStyle(index) {
  return { animationDelay: `${Math.min(index, 12) * 0.04}s` }
}

export function hueOf(name) {
  let hash = 0
  const text = String(name || '')
  for (let i = 0; i < text.length; i += 1) hash = (hash * 31 + text.charCodeAt(i)) >>> 0
  return hash % 360
}

export function pick(obj, keys, fallback = '') {
  if (!obj) return fallback
  for (const key of keys) {
    const value = obj[key]
    if (value != null && value !== '') return value
  }
  return fallback
}
