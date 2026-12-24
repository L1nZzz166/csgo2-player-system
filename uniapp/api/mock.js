const MATCHES = [
  { id: 'sample_0001', event_name: 'IEM Katowice 2025', region: 'EU', area: 'EU', team1_name: 'Natus Vincere', team2_name: 'FaZe Clan', team1_score: 13, team2_score: 7, winner: 'Natus Vincere', map_name: 'Mirage', best_of: 3, start_time: '2025-01-18 18:00:00', viewers: 186000, stars: 5, status: 'finished' },
  { id: 'sample_0002', event_name: 'ESL Pro League 2025', region: 'CIS', area: 'EU', team1_name: 'Team Spirit', team2_name: 'G2 Esports', team1_score: 13, team2_score: 11, winner: 'Team Spirit', map_name: 'Ancient', best_of: 3, start_time: '2025-02-15 19:00:00', viewers: 210000, stars: 5, status: 'finished' },
  { id: 'sample_0006', event_name: 'Shanghai Major 2025', region: 'CN', area: 'AS', team1_name: 'TYLOO', team2_name: 'Lynn Vision', team1_score: 13, team2_score: 8, winner: 'TYLOO', map_name: 'Mirage', best_of: 3, start_time: '2025-06-14 14:00:00', viewers: 154000, stars: 5, status: 'finished' },
  { id: 'sample_0004', event_name: 'IEM Dallas 2025', region: 'NA', area: 'AM', team1_name: 'Team Liquid', team2_name: 'Complexity', team1_score: 13, team2_score: 9, winner: 'Team Liquid', map_name: 'Dust2', best_of: 3, start_time: '2025-04-12 20:00:00', viewers: 98000, stars: 4, status: 'finished' },
  { id: 'sample_0005', event_name: 'PGL Wallachia 2025', region: 'SA', area: 'AM', team1_name: 'FURIA', team2_name: 'paiN Gaming', team1_score: 13, team2_score: 11, winner: 'FURIA', map_name: 'Anubis', best_of: 3, start_time: '2025-05-17 22:00:00', viewers: 76000, stars: 3, status: 'live' },
  { id: 'sample_0013', event_name: 'IEM Katowice 2026', region: 'EU', area: 'EU', team1_name: 'FaZe Clan', team2_name: 'MOUZ', team1_score: 13, team2_score: 10, winner: 'FaZe Clan', map_name: 'Nuke', best_of: 3, start_time: '2026-01-17 18:10:00', viewers: 198000, stars: 5, status: 'upcoming' },
]

const TEAMS = [
  { id: 't01', name: 'Natus Vincere', team_name: 'Natus Vincere', region: 'EU', area: 'EU', points: 186, world_rank: 1 },
  { id: 't04', name: 'Team Spirit', team_name: 'Team Spirit', region: 'CIS', area: 'EU', points: 174, world_rank: 4 },
  { id: 't07', name: 'Team Liquid', team_name: 'Team Liquid', region: 'NA', area: 'AM', points: 132, world_rank: 7 },
  { id: 't09', name: 'FURIA', team_name: 'FURIA', region: 'SA', area: 'AM', points: 121, world_rank: 9 },
  { id: 't11', name: 'TYLOO', team_name: 'TYLOO', region: 'CN', area: 'AS', points: 118, world_rank: 11 },
  { id: 't13', name: 'The MongolZ', team_name: 'The MongolZ', region: 'APAC', area: 'AS', points: 140, world_rank: 13 },
]

const PLAYERS = [
  { id: 'p011', nickname: 'ZywOo', team_name: 'Team Vitality', region: 'EU' },
  { id: 'p006', nickname: 'donk', team_name: 'Team Spirit', region: 'CIS' },
  { id: 'p021', nickname: 'm0NESY', team_name: 'G2 Esports', region: 'EU' },
]

function sameArea(region, filter) {
  if (!filter || filter === 'All') return true
  const area = { EU: 'EU', CIS: 'EU', NA: 'AM', SA: 'AM', AM: 'AM', CN: 'AS', APAC: 'AS', AS: 'AS' }[region] || region
  return area === filter || region === filter
}

function pageOf(list, query) {
  const page = Math.max(1, Number(query.page || 1))
  const size = Math.min(100, Math.max(1, Number(query.size || 20)))
  const start = (page - 1) * size
  return { list: list.slice(start, start + size), total: list.length, page, size }
}

function recommend(body) {
  const region = body.region || ''
  const favorite = String(body.favorite_team || body.keyword || '').toLowerCase()
  const items = TEAMS.map((team) => {
    let score = team.points
    let reason = `近窗胜场积分 ${team.points}`
    if (region && sameArea(team.region, region)) {
      score += 40
      reason += '，赛区与偏好一致'
    }
    if (favorite && team.name.toLowerCase().includes(favorite)) {
      score += 80
      reason += '，命中关注战队'
    }
    return { type: 'team', id: team.id, name: team.name, region: team.region, score, reason }
  })
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
  return {
    engine: 'local-rule',
    note: '这是离线规则示例。线上由服务端 POST /api/search/recommend/ 返回推荐：配置大模型时 engine=llm，未配置时 engine=rule。',
    items,
  }
}

export function mockRequest({ url, method = 'GET', data = {} }) {
  const path = String(url || '').split('?')[0]
  if (path === '/api/stats/overview/' || path === '/api/stats/overview') {
    return {
      match_cnt: 36,
      team_cnt: 36,
      live_cnt: MATCHES.filter((item) => item.status === 'live').length,
      total_viewers: MATCHES.reduce((sum, item) => sum + item.viewers, 0),
    }
  }
  if (path === '/api/matches/' || path === '/api/matches') {
    const keyword = String(data.keyword || data.q || '').trim().toLowerCase()
    const list = MATCHES.filter((item) => sameArea(item.region, data.region) && (!keyword || `${item.event_name} ${item.team1_name} ${item.team2_name} ${item.map_name}`.toLowerCase().includes(keyword)))
    return pageOf(list, data)
  }
  const matchHit = path.match(/^\/api\/matches\/([^/]+)\/?$/)
  if (matchHit) {
    const row = MATCHES.find((item) => item.id === decodeURIComponent(matchHit[1]))
    if (!row) {
      const error = new Error('资源不存在')
      error.code = 404
      throw error
    }
    return {
      ...row,
      viewer_trend: [
        { label: '0-5', viewers: Math.round(row.viewers * 0.45) },
        { label: '5-15', viewers: Math.round(row.viewers * 0.72) },
        { label: '15-30', viewers: row.viewers },
        { label: '30+', viewers: Math.round(row.viewers * 0.8) },
      ],
    }
  }
  if (path === '/api/teams/' || path === '/api/teams') {
    const keyword = String(data.keyword || '').trim().toLowerCase()
    const list = TEAMS.filter((item) => sameArea(item.region, data.region) && (!keyword || item.name.toLowerCase().includes(keyword)))
    return pageOf(list, data)
  }
  if (path === '/api/rankings/' || path === '/api/rankings') {
    return { list: TEAMS.slice().sort((a, b) => b.points - a.points) }
  }
  if (path === '/api/search/' || path === '/api/search') {
    const keyword = String(data.q || data.keyword || '').trim().toLowerCase()
    return {
      teams: TEAMS.filter((item) => !keyword || item.name.toLowerCase().includes(keyword)),
      players: PLAYERS.filter((item) => !keyword || item.nickname.toLowerCase().includes(keyword)),
      events: MATCHES.filter((item) => !keyword || item.event_name.toLowerCase().includes(keyword)).map((item) => ({ id: item.id, name: item.event_name })),
    }
  }
  if (path === '/api/search/recommend/' || path === '/api/search/recommend') {
    return recommend(data)
  }
  if (path === '/api/schedule/' || path === '/api/schedule') {
    const statusLabel = { live: '进行中', finished: '已结束', upcoming: '未开始' }
    const list = MATCHES.map((m) => ({
      ...m,
      id: `rs-mock-${m.id}`,
      event_tier: 'A',
      event_name: m.event_name,
      start_time: String(m.start_time || '').replace(' ', 'T'),
      team1: { name: m.team1_name },
      team2: { name: m.team2_name },
      score1: m.team1_score || 0,
      score2: m.team2_score || 0,
      format: m.best_of === 1 ? 'bo1' : m.best_of === 5 ? 'bo5' : 'bo3',
      format_label: `BO${m.best_of || 3}`,
      status_label: statusLabel[m.status] || '未开始',
      region_label: '亚洲',
      region: 'AS',
      event_location: '线上',
    }))
    return { total: list.length, list, events: [] }
  }
  if (path.startsWith('/api/schedule/')) {
    const id = decodeURIComponent(path.split('/').filter(Boolean).pop() || '')
    const base = id.replace(/^rs-mock-/, '')
    const found = MATCHES.find((m) => m.id === base)
    if (!found) {
      const error = new Error('比赛不存在')
      error.code = 404
      throw error
    }
    const statusLabel = { live: '进行中', finished: '已结束', upcoming: '未开始' }
    return {
      ...found,
      id,
      event_tier: 'A',
      start_time: String(found.start_time || '').replace(' ', 'T'),
      team1: { name: found.team1_name },
      team2: { name: found.team2_name },
      score1: found.team1_score || 0,
      score2: found.team2_score || 0,
      format: found.best_of === 1 ? 'bo1' : found.best_of === 5 ? 'bo5' : 'bo3',
      format_label: `BO${found.best_of || 3}`,
      status_label: statusLabel[found.status] || '未开始',
      region: 'AS',
      region_label: '亚洲',
      event_location: '线上',
      stats: [],
      reviews: [],
    }
  }
  if (path.startsWith('/api/weapons') || path.startsWith('/api/agents')) {
    const error = new Error('离线示例不含武器库与探员，请关闭离线示例查看')
    error.code = 404
    throw error
  }
  const error = new Error('资源不存在')
  error.code = 404
  throw error
}
