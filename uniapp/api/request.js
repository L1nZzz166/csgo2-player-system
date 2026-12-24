import { mockRequest } from './mock'

export function getBaseURL() {
  const stored = localStorage.getItem('csgo_api_base')
  if (stored != null) return stored.replace(/\/$/, '')
  return String(import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
}

export function setBaseURL(value) {
  localStorage.setItem('csgo_api_base', String(value || '').trim())
}

export function useMock() {
  return import.meta.env.VITE_USE_MOCK === 'true' || localStorage.getItem('csgo_use_mock') === '1'
}

export function setUseMock(on) {
  localStorage.setItem('csgo_use_mock', on ? '1' : '0')
}

function unwrap(body) {
  if (body && typeof body === 'object' && !Array.isArray(body) && 'code' in body && 'data' in body) {
    const code = Number(body.code)
    if (code === 0 || code === 200) return body.data
    const error = new Error(body.message || '请求失败')
    error.code = body.code
    throw error
  }
  return body
}

export function request({ url, method = 'GET', data = {} }) {
  if (useMock()) {
    return new Promise((resolve, reject) => {
      setTimeout(() => {
        try {
          resolve(mockRequest({ url, method, data }))
        } catch (error) {
          reject(error)
        }
      }, 280)
    })
  }
  const client = globalThis.uni
  if (!client?.request) return Promise.reject(new Error('请求组件未就绪'))
  return new Promise((resolve, reject) => {
    client.request({
      url,
      method,
      data,
      success(res) {
        if (res.statusCode >= 400 && !(res.data && 'code' in res.data)) {
          reject(new Error(res.data?.message || '网络异常'))
          return
        }
        try {
          resolve(unwrap(res.data))
        } catch (error) {
          reject(error)
        }
      },
      fail() {
        reject(new Error('网络异常'))
      },
    })
  })
}

export const getOverview = () => request({ url: '/api/stats/overview/' })
export const getMatches = (params) => request({ url: '/api/matches/', data: params })
export const getMatch = (id) => request({ url: String(id).startsWith('rs-') ? `/api/schedule/${encodeURIComponent(id)}/` : `/api/matches/${id}/` })
export const getSchedule = () => request({ url: '/api/schedule/' })
export const getTeams = (params) => request({ url: '/api/teams/', data: params })
export const getTeam = (id) => request({ url: `/api/teams/${id}/` })
export const getPlayers = (params) => request({ url: '/api/players/', data: params })
export const getPlayer = (id) => request({ url: `/api/players/${id}/` })
export const getEvents = (params) => request({ url: '/api/events/', data: params })
export const getMaps = () => request({ url: '/api/maps/' })
export const getMapUtilities = () => request({ url: '/api/maps/utilities/' })
export const getPredict = (team1, team2) => request({ url: '/api/predict/', data: { team1, team2 } })
export const getBpSimulation = (team1, team2, fmt = 'bo3') => request({ url: '/api/bp/', data: { team1, team2, fmt } })
export const getLiveCenter = () => request({ url: '/api/live/' })
export const getCommunityPosts = (params) => request({ url: '/api/community/posts/', data: params })
export const createCommunityPost = (data) => request({ url: '/api/community/posts/', method: 'POST', data })
export const createCommunityComment = (postId, data) => request({ url: `/api/community/posts/${postId}/comments/`, method: 'POST', data })
export const toggleCommunityLike = (postId, data) => request({ url: `/api/community/posts/${postId}/like/`, method: 'POST', data })
export const getWeapons = (params) => request({ url: '/api/weapons/', data: params })
export const getWeapon = (slug) => request({ url: `/api/weapons/${encodeURIComponent(slug)}/` })
export const getWeaponOptions = () => request({ url: '/api/weapons/options/' })
export const getAgents = (params) => request({ url: '/api/agents/', data: params })
export const getAgent = (slug) => request({ url: `/api/agents/${encodeURIComponent(slug)}/` })
export const getRankings = (params) => request({ url: '/api/stats/team-ranking/', data: params })
export const getMvpRanking = (params) => request({ url: '/api/stats/mvp-ranking/', data: params })
export const getTrends = () => request({ url: '/api/stats/trends/' })
export const getRegionDist = () => request({ url: '/api/stats/region-dist/' })
export const getMapDist = () => request({ url: '/api/stats/map-dist/' })
export const getRealtime = () => request({ url: '/api/stats/realtime/' })
export const getTransfers = (params) => request({ url: '/api/transfers/', data: params })
export const getRadar = (id) => request({ url: `/api/stats/radar/${id}/` })
export const getPlayerTrend = (id) => request({ url: `/api/stats/player-trend/${id}/` })
export const searchAll = (q) => request({ url: '/api/search/', data: { q } })

// 我的战绩：官匹数据（SteamID64 / 好友代码 / 资料链接 → 后端解析）与头像代理
export const getOfficialStats = (steamid) => request({ url: '/api/mystats/official/', data: { steamid } })
export function statsAvatarUrl(url) {
  const value = String(url || '')
  if (!value) return ''
  // cdn.wmpvp.com 有 Referer 校验，浏览器直连 403，走后端代理
  return `${getBaseURL()}/api/mystats/avatar/?url=${encodeURIComponent(value)}`
}

// 同源媒体资源（/media/...）在部署到 /h5/ 子路径时仍可正常访问；配置了异源 API 时自动补全域名
export function assetUrl(path) {
  const value = String(path || '')
  if (!value) return ''
  if (/^(https?:|data:|blob:)/i.test(value)) return value
  const base = getBaseURL()
  if (/^https?:/i.test(base)) return `${base.replace(/\/$/, '')}${value.startsWith('/') ? '' : '/'}${value}`
  return value
}

export function teamLabel(team) {
  if (!team) return ''
  if (typeof team === 'string') return team
  return team.name || team.team_name || team.short_name || ''
}

export function asMatch(row) {
  if (!row) return null
  const best = row.best_of || String(row.format_label || row.format || '').replace(/[^0-9]/g, '')
  return {
    ...row,
    team1_name: row.team1_name || teamLabel(row.team1),
    team2_name: row.team2_name || teamLabel(row.team2),
    team1_score: row.team1_score ?? row.score1 ?? 0,
    team2_score: row.team2_score ?? row.score2 ?? 0,
    best_of: best || row.format_label || '',
    start_time: String(row.start_time || '').replace('T', ' ').slice(0, 16),
  }
}

export function asOverview(data) {
  return {
    match_cnt: data?.match_count ?? data?.match_cnt ?? 0,
    team_cnt: data?.team_count ?? data?.team_cnt ?? 0,
    live_cnt: data?.live_match_count ?? data?.live_cnt ?? 0,
  }
}

export async function recommend(body) {
  try {
    const data = await request({ url: '/api/search/recommend/', method: 'POST', data: body })
    if (data?.items) return data
  } catch (error) {
    if (useMock()) throw error
  }
  const region = body.region || ''
  const favorite = String(body.favorite_team || body.keyword || '').trim()
  const ranking = await getRankings({ region, page: 1, size: 20 })
  let teams = ranking.list || ranking.results || []
  if (favorite) {
    const found = await searchAll(favorite)
    const extra = found.teams || []
    const seen = new Set(extra.map((item) => item.id))
    teams = extra.concat(teams.filter((item) => !seen.has(item.id)))
  }
  const needle = favorite.toLowerCase()
  const items = teams
    .map((team) => {
      const points = Number(team.ranking_points ?? team.points ?? 0)
      let score = points
      const reasons = [`积分 ${points}`]
      const label = `${team.name || ''} ${team.short_name || ''}`.toLowerCase()
      if (needle && label.includes(needle)) {
        score += 1000
        reasons.push('命中关注战队')
      }
      if (region && team.region === region) reasons.push('赛区匹配')
      return { type: 'team', id: team.id, name: team.name, score, reason: reasons.join('，') }
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
  return {
    engine: 'rule+api',
    note: '后端推荐接口不可用时，前端用 /api/stats/team-ranking/ 与 /api/search/ 做规则兜底；后端 POST /api/search/recommend/ 已支持大模型与规则两种引擎。',
    items,
  }
}
