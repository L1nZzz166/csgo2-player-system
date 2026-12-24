// 展示层通用工具：战队缩写头像、日期格式、本地收藏与浏览记录

const PALETTES = [
  ['#3d4d5c', '#1f2a35'], // 钢蓝
  ['#7a4a2a', '#3a2213'], // 烙铜
  ['#4f5c43', '#262f1f'], // 橄榄
  ['#8a3a2c', '#421c15'], // 砖红
  ['#54566b', '#292a3a'], // 石青
  ['#7d6130', '#3b2d16'], // 黄铜
  ['#39585a', '#1b2c2e'], // 墨绿
  ['#6d3f4a', '#341e24'], // 梅紫
]

function hashText(text) {
  let hash = 0
  for (const ch of String(text || '')) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0
  return hash
}

export function monogram(name, fallback = 'CS') {
  const text = String(name || '').replace(/[^a-zA-Z0-9\u4e00-\u9fa5]/g, '')
  if (!text) return fallback
  if (/^[\u4e00-\u9fa5]+$/.test(text)) return text.slice(0, 2)
  return text.slice(0, 3).toUpperCase()
}

export function teamColors(name) {
  const [from, to] = PALETTES[hashText(name) % PALETTES.length]
  return { background: `linear-gradient(135deg, ${from}, ${to})` }
}

export function teamShort(team) {
  if (!team) return ''
  if (typeof team === 'string') return team
  return team.short_name || team.name || team.team_name || ''
}

export function pad2(value) {
  return String(value).padStart(2, '0')
}

export function parseDate(value) {
  if (!value) return null
  const date = new Date(String(value).replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDate(value) {
  const date = parseDate(value)
  if (!date) return String(value || '').slice(0, 10)
  return `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
}

export function formatMonthDay(value) {
  const date = parseDate(value)
  if (!date) return ''
  return `${date.getMonth() + 1}月${date.getDate()}日`
}

export function formatDateTime(value) {
  const date = parseDate(value)
  if (!date) return String(value || '').slice(0, 16)
  return `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`
}

export function formatTime(value) {
  const date = parseDate(value)
  if (!date) return ''
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())}`
}

export function formatDateRange(start, end) {
  const s = parseDate(start)
  const e = parseDate(end)
  if (!s || !e) return [start, end].filter(Boolean).join(' - ')
  return `${pad2(s.getMonth() + 1)}.${pad2(s.getDate())} - ${pad2(e.getMonth() + 1)}.${pad2(e.getDate())}`
}

export function weekdayLabel(value) {
  const date = parseDate(value)
  if (!date) return ''
  return ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][date.getDay()]
}

export function relativeTime(value) {
  const date = parseDate(value)
  if (!date) return ''
  const diff = Date.now() - date.getTime()
  const future = diff < 0
  const abs = Math.abs(diff)
  const minute = 60 * 1000
  const hour = 60 * minute
  const day = 24 * hour
  if (abs < minute) return future ? '即将' : '刚刚'
  if (abs < hour) return `${Math.floor(abs / minute)} 分钟${future ? '后' : '前'}`
  if (abs < day) return `${Math.floor(abs / hour)} 小时${future ? '后' : '前'}`
  if (abs < 30 * day) return `${Math.floor(abs / day)} 天${future ? '后' : '前'}`
  return formatDate(value)
}

export function formatMoney(value) {
  const num = Number(value || 0)
  if (!num) return '—'
  if (num >= 1000000) return `$${(num / 1000000).toFixed(num % 1000000 === 0 ? 0 : 1)}M`
  if (num >= 1000) return `$${(num / 1000).toFixed(0)}K`
  return `$${num.toLocaleString()}`
}

export function formatCompact(value) {
  const num = Number(value || 0)
  if (num >= 10000) return `${(num / 10000).toFixed(1)}w`
  if (num >= 1000) return `${(num / 1000).toFixed(1)}k`
  return String(num ?? 0)
}

export function readJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return fallback
    return JSON.parse(raw)
  } catch {
    return fallback
  }
}

export function writeJson(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* 忽略隐私模式写入失败 */
  }
}

// 关注战队（兼容旧版单个 favorite_focus 字段）
export function getFavoriteTeams() {
  const list = readJson('csgo_favorites', [])
  if (Array.isArray(list) && list.length) return list
  const legacy = localStorage.getItem('csgo_favorite_focus')
  if (legacy) return [{ id: legacy, name: legacy, short_name: legacy }]
  return []
}

export function setFavoriteTeams(list) {
  writeJson('csgo_favorites', list || [])
}

export function isFavoriteTeam(id) {
  return getFavoriteTeams().some((item) => String(item.id) === String(id))
}

export function toggleFavoriteTeam(team) {
  const list = getFavoriteTeams()
  const index = list.findIndex((item) => String(item.id) === String(team.id))
  if (index >= 0) list.splice(index, 1)
  else list.push({ id: team.id, name: team.name || team.team_name, short_name: team.short_name || team.name })
  setFavoriteTeams(list)
  return index < 0
}

export function getNickname() {
  return localStorage.getItem('csgo_nickname') || 'CS 观赛玩家'
}

export function setNickname(name) {
  const value = String(name || '').trim() || 'CS 观赛玩家'
  localStorage.setItem('csgo_nickname', value)
  return value
}

// 浏览记录：{ type: 'match'|'team'|'player'|'map', id, title, subtitle, path }
export function addHistory(item) {
  const list = readJson('csgo_history', [])
  const next = [{ ...item, ts: Date.now() }, ...list.filter((row) => !(row.type === item.type && String(row.id) === String(item.id)))]
  writeJson('csgo_history', next.slice(0, 30))
}

export function getHistory() {
  return readJson('csgo_history', [])
}

export function clearHistory() {
  localStorage.removeItem('csgo_history')
}
