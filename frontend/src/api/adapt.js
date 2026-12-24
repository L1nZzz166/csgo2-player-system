import {
  asPercent,
  formatBo,
  normStatus,
  num,
  pad,
  parseDay,
  pick,
  regionCode,
  regionLabel,
} from '@/utils/format'

// 把後端多種字段名收成前端固定結構，不產生假數據

export function asList(payload) {
  if (payload == null) return []
  if (Array.isArray(payload)) return payload
  const keys = ['results', 'list', 'items', 'records', 'rows', 'matches', 'teams', 'players', 'events', 'transfers', 'ranking', 'data']
  for (const key of keys) {
    if (Array.isArray(payload[key])) return payload[key]
  }
  return []
}

export function asObject(payload) {
  if (payload && typeof payload === 'object' && !Array.isArray(payload)) return payload
  return {}
}

function toScore(value) {
  if (value == null || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

function teamText(value) {
  if (value == null || value === '') return ''
  if (typeof value === 'string') return value
  return pick(value, ['name', 'team_name', 'short_name', 'teamName'], '')
}

function mapTeamSide(raw) {
  if (!raw || typeof raw !== 'object') {
    return { id: '', name: typeof raw === 'string' ? raw : 'TBD', logo: '', score: null }
  }
  return {
    id: pick(raw, ['id', 'team_id', 'teamId'], ''),
    name: pick(raw, ['name', 'team_name', 'teamName', 'short_name'], 'TBD'),
    logo: pick(raw, ['logo', 'logo_url', 'image', 'icon'], ''),
    score: toScore(pick(raw, ['score', 'maps_won', 'map_score', 'maps'], null)),
  }
}

function sideFrom(raw, index) {
  if (Array.isArray(raw.teams) && raw.teams[index]) return mapTeamSide(raw.teams[index])
  const keys = index === 0
    ? ['team_a', 'team1', 'team_1', 'home', 'left', 'a']
    : ['team_b', 'team2', 'team_2', 'away', 'right', 'b']
  for (const key of keys) {
    if (raw[key] && typeof raw[key] === 'object') return mapTeamSide(raw[key])
    if (typeof raw[key] === 'string') {
      return {
        id: raw[`${key}_id`] ?? '',
        name: raw[`${key}_name`] || raw[key],
        logo: raw[`${key}_logo`] || '',
        score: toScore(raw[`${key}_score`]),
      }
    }
    if (raw[`${key}_name`] || raw[`${key}_score`] != null) {
      return {
        id: raw[`${key}_id`] ?? '',
        name: raw[`${key}_name`] || 'TBD',
        logo: raw[`${key}_logo`] || '',
        score: toScore(raw[`${key}_score`]),
      }
    }
  }
  return { id: '', name: 'TBD', logo: '', score: null }
}

function pairScores(raw) {
  if (raw.score && typeof raw.score === 'object' && !Array.isArray(raw.score)) {
    return [
      toScore(raw.score.team_a ?? raw.score.a ?? raw.score.home ?? raw.score.left),
      toScore(raw.score.team_b ?? raw.score.b ?? raw.score.away ?? raw.score.right),
    ]
  }
  if (Array.isArray(raw.score)) return [toScore(raw.score[0]), toScore(raw.score[1])]
  if (typeof raw.score === 'string' && raw.score.includes('-')) {
    const [left, right] = raw.score.split('-')
    return [toScore(left), toScore(right)]
  }
  const flat1 = toScore(raw.score1 ?? raw.score_1)
  const flat2 = toScore(raw.score2 ?? raw.score_2)
  if (flat1 != null || flat2 != null) return [flat1, flat2]
  return [null, null]
}

export function mapMatch(raw) {
  const source = raw || {}
  const teamA = sideFrom(source, 0)
  const teamB = sideFrom(source, 1)
  const [scoreA, scoreB] = pairScores(source)
  if (teamA.score == null) teamA.score = scoreA
  if (teamB.score == null) teamB.score = scoreB
  const eventObj = source.event && typeof source.event === 'object' ? source.event : null
  const timeRaw = pick(source, ['match_time', 'start_time', 'begin_time', 'time', 'datetime', 'date'], '')
  const text = String(timeRaw).replace('T', ' ')
  const day = parseDay(text)
  const date = day ? `${day.y}-${pad(day.m)}-${pad(day.d)}` : ''
  const clockMatch = text.match(/(\d{1,2}):(\d{2})/)
  const clock = clockMatch ? `${pad(clockMatch[1])}:${clockMatch[2]}` : ''
  const mapName = Array.isArray(source.maps) ? (source.maps[0]?.name || source.maps[0] || '') : pick(source, ['map', 'map_name', 'mapName'], '')
  const id = pick(source, ['id', 'match_id', 'matchId'], '')
  return {
    id: id || `${date}-${clock}-${teamA.name}-${teamB.name}`,
    date,
    time: clock,
    status: normStatus(pick(source, ['status', 'match_status', 'state', 'match_state'], '')),
    bo: formatBo(pick(source, ['bo', 'bo_type', 'best_of', 'format'], '')),
    map: typeof mapName === 'string' ? mapName : pick(mapName, ['name', 'map_name'], ''),
    eventId: eventObj?.id ?? pick(source, ['event_id', 'tournament_id', 'eventId'], ''),
    eventName: eventObj?.name || pick(source, ['event_name', 'tournament', 'tournament_name'], '') || (typeof source.event === 'string' ? source.event : '') || '其他赛事',
    teamA,
    teamB,
    oddsA: asPercent(pick(source, ['odds_a', 'prob_a', 'win_a', 'team_a_rate', 'win_rate1', 'winRate1'], null)),
    oddsB: asPercent(pick(source, ['odds_b', 'prob_b', 'win_b', 'team_b_rate', 'win_rate2', 'winRate2'], null)),
  }
}

export function mapMatchList(payload) {
  return asList(payload).map(mapMatch)
}

export function mapTeam(raw) {
  const source = raw?.team && typeof raw.team === 'object' ? { ...raw.team, ...raw } : (raw || {})
  const wins = num(pick(source, ['wins', 'win', 'win_count'], null))
  const losses = num(pick(source, ['losses', 'loss', 'lose', 'lose_count'], null))
  let winRate = asPercent(pick(source, ['win_rate', 'winRate', 'winrate', 'win_ratio'], null))
  if (winRate == null && wins != null && losses != null && wins + losses > 0) {
    winRate = (wins / (wins + losses)) * 100
  }
  return {
    id: pick(source, ['id', 'team_id', 'teamId'], ''),
    name: pick(source, ['name', 'team_name', 'teamName', 'short_name'], '未知战队'),
    logo: pick(source, ['logo', 'logo_url', 'image', 'icon'], ''),
    region: String(pick(source, ['region', 'area', 'zone'], '')),
    country: pick(source, ['country', 'country_name'], ''),
    rank: num(pick(source, ['rank', 'ranking', 'position'], null)),
    points: num(pick(source, ['ranking_points', 'points', 'point', 'integral', 'rank_score'], null)),
    rating: num(pick(source, ['rating'], null)),
    wins,
    losses,
    winRate,
  }
}

export function mapTeamList(payload) {
  return asList(payload).map(mapTeam)
}

export function sortTeams(list) {
  return [...list].sort((a, b) => {
    if (a.rank != null && b.rank != null && a.rank !== b.rank) return a.rank - b.rank
    if (a.rank != null && b.rank == null) return -1
    if (a.rank == null && b.rank != null) return 1
    return (b.points || 0) - (a.points || 0)
  })
}

export function mapPlayer(raw) {
  const source = raw?.player && typeof raw.player === 'object' ? { ...raw.player, ...raw } : (raw || {})
  const teamObj = source.team && typeof source.team === 'object' ? source.team : null
  return {
    id: pick(source, ['id', 'player_id', 'playerId'], ''),
    name: pick(source, ['name', 'player_name', 'player_nickname', 'nickname', 'nick', 'real_name'], '未知选手'),
    avatar: pick(source, ['avatar', 'avatar_url', 'photo', 'image', 'logo', 'head'], ''),
    teamId: teamObj?.id ?? pick(source, ['team_id', 'teamId'], ''),
    teamName: teamObj?.name || teamText(source.team) || pick(source, ['team_name', 'teamName', 'team_short_name'], ''),
    teamLogo: teamObj?.logo || pick(source, ['team_logo'], ''),
    country: pick(source, ['country', 'nationality', 'country_code'], ''),
    region: String(pick(source, ['region', 'area'], '')),
    rank: num(pick(source, ['rank', 'ranking'], null)),
    rating: num(pick(source, ['rating', 'rating_2', 'hltv_rating'], null)),
    adr: num(pick(source, ['adr'], null)),
    kast: asPercent(pick(source, ['kast', 'kast_percent'], null)),
    impact: num(pick(source, ['impact'], null)),
    kpr: num(pick(source, ['kpr'], null)),
    dpr: num(pick(source, ['dpr'], null)),
    hs: asPercent(pick(source, ['hs_percent', 'hs', 'headshot_rate', 'headshot'], null)),
    maps: num(pick(source, ['maps', 'map_count', 'rounds'], null)),
    mvpCount: num(pick(source, ['mvp_count', 'mvp', 'mvpCount'], null)),
  }
}

export function mapPlayerList(payload) {
  return asList(payload).map(mapPlayer)
}

function inferEventStatus(status, startDate, endDate) {
  if (status) return status
  const start = dateMs(startDate)
  const end = dateMs(endDate)
  const now = Date.now()
  if (Number.isFinite(start) && now < start) return 'upcoming'
  if (Number.isFinite(end) && now >= end + 86400000) return 'finished'
  if (Number.isFinite(start) || Number.isFinite(end)) return 'live'
  return ''
}

function dateMs(value) {
  const part = parseDay(value)
  if (!part) return NaN
  return new Date(part.y, part.m - 1, part.d).getTime()
}

export function mapEvent(raw) {
  const source = raw?.event && typeof raw.event === 'object' ? { ...raw.event, ...raw } : (raw || {})
  const startDate = pick(source, ['start_date', 'start_time', 'begin_date', 'start', 'begin_time'], '')
  const endDate = pick(source, ['end_date', 'end_time', 'end', 'finish_time'], '')
  const status = inferEventStatus(normStatus(pick(source, ['status', 'state'], '')), startDate, endDate)
  return {
    id: pick(source, ['id', 'event_id', 'eventId'], ''),
    name: pick(source, ['name', 'event_name', 'title', 'tournament'], '未命名赛事'),
    logo: pick(source, ['logo', 'logo_url', 'image', 'icon'], ''),
    status,
    startDate,
    endDate,
    prize: pick(source, ['prize', 'prize_pool', 'bonus'], ''),
    location: pick(source, ['location', 'city', 'place', 'country'], ''),
    tier: pick(source, ['tier', 'level', 'type'], ''),
    teamCount: num(pick(source, ['team_count', 'teams'], null)),
  }
}

export function mapEventList(payload) {
  return asList(payload).map(mapEvent)
}

export function mapTransfer(raw) {
  const source = raw || {}
  const playerObj = source.player && typeof source.player === 'object' ? source.player : null
  const fromName =
    teamText(source.from_team || source.from || source.old_team) ||
    pick(source, ['from_team_name', 'fromTeamName', 'from_name'], '')
  const toName =
    teamText(source.to_team || source.to || source.new_team) ||
    pick(source, ['to_team_name', 'toTeamName', 'to_name'], '')
  return {
    id: pick(source, ['id', 'transfer_id'], '') || `${pick(source, ['date', 'transfer_date'], '')}-${playerObj?.name || source.player_name || source.player || ''}`,
    playerId: playerObj?.id ?? pick(source, ['player_id', 'playerId'], ''),
    playerName:
      playerObj?.name ||
      (typeof source.player === 'string' ? source.player : '') ||
      pick(source, ['player_name', 'player_nickname', 'nickname'], '未知选手'),
    avatar: playerObj?.avatar || pick(source, ['avatar', 'avatar_url', 'photo'], ''),
    fromTeam: fromName || '自由人',
    toTeam: toName || '自由人',
    fromId: (source.from_team && source.from_team.id) || source.from_team_id || '',
    toId: (source.to_team && source.to_team.id) || source.to_team_id || '',
    date: pick(source, ['date', 'transfer_date', 'created_at', 'time'], ''),
    fee: pick(source, ['fee', 'price', 'amount'], ''),
    note: pick(source, ['note', 'transfer_type_label', 'transfer_type'], ''),
  }
}

export function mapTransferList(payload) {
  return asList(payload).map(mapTransfer)
}

export function mapMvpList(payload) {
  return asList(payload).map((raw, index) => {
    const player = mapPlayer(raw)
    return {
      ...player,
      id: player.id || pick(raw, ['player_id'], ''),
      rank: player.rank || index + 1,
    }
  }).sort((a, b) => {
    if (a.rank != null && b.rank != null && a.rank !== b.rank) return a.rank - b.rank
    return (b.rating || 0) - (a.rating || 0)
  })
}

export function mapOverview(payload) {
  const source = asObject(payload)
  return {
    today: num(pick(source, ['today_matches', 'today_match_count', 'match_today', 'today', 'match_count'], null)),
    live: num(pick(source, ['live_matches', 'live_match_count', 'live_count', 'ongoing', 'live'], null)),
    teams: num(pick(source, ['team_count', 'teams', 'team_total'], null)),
    players: num(pick(source, ['player_count', 'players', 'player_total'], null)),
    events: num(pick(source, ['event_count', 'events'], null)),
  }
}

const ABILITY = [
  { keys: ['aim', 'firepower', 'gun', '枪法'], name: '枪法', max: 100 },
  { keys: ['entry', 'opening', 'entrying', '突破'], name: '突破', max: 100 },
  { keys: ['utility', 'prop', 'nades', '道具'], name: '道具', max: 100 },
  { keys: ['clutch', '残局'], name: '残局', max: 100 },
  { keys: ['positioning', 'position', '走位'], name: '走位', max: 100 },
  { keys: ['support', 'assist', '支援'], name: '支援', max: 100 },
]

const PERF = [
  { keys: ['rating', 'rating_2'], name: 'Rating', max: 2 },
  { keys: ['adr'], name: 'ADR', max: 120 },
  { keys: ['kast'], name: 'KAST', max: 100 },
  { keys: ['impact'], name: 'Impact', max: 2 },
  { keys: ['kpr'], name: 'KPR', max: 1.5 },
  { keys: ['hs_percent', 'hs', 'headshot'], name: '爆头率', max: 100 },
]

function readAxis(source, spec) {
  const value = num(pick(source, spec.keys, null))
  if (value == null) return null
  return { name: spec.name, value, max: Math.max(spec.max, value * 1.25, value) }
}

export function mapRadar(payload, fallbackName = '') {
  const root = asObject(payload)
  const nested = [root.player, root.stats, root.ability, root.radar].find((item) => item && typeof item === 'object' && !Array.isArray(item)) || {}
  const source = { ...nested, ...root }
  const name = pick(source, ['name', 'player_name', 'nickname'], fallbackName)
  const indicatorRaw = source.indicators || source.indicator
  const valueRaw = source.values || source.value || source.data
  if (Array.isArray(indicatorRaw) && Array.isArray(valueRaw)) {
    const indicators = indicatorRaw.map((item, index) => {
      if (typeof item === 'string') return { name: item, max: Math.max(100, Number(valueRaw[index]) * 1.25 || 0) }
      const max = num(item.max) || Math.max(100, Number(valueRaw[index]) * 1.25 || 0)
      return { name: item.name || item.text || `指标${index + 1}`, max }
    })
    return { name, indicators, values: valueRaw.map((item) => Number(item) || 0) }
  }
  const ability = ABILITY.map((item) => readAxis(source, item)).filter(Boolean)
  const chosen = ability.length >= 3 ? ability : PERF.map((item) => readAxis(source, item)).filter(Boolean)
  return {
    name,
    indicators: chosen.map((item) => ({ name: item.name, max: item.max })),
    values: chosen.map((item) => item.value),
  }
}

export function alignRadars(radars) {
  const names = []
  radars.forEach((radar) => {
    radar.indicators.forEach((item) => {
      if (!names.includes(item.name)) names.push(item.name)
    })
  })
  const indicators = names.map((axisName) => {
    const max = Math.max(
      1,
      ...radars.map((radar) => {
        const found = radar.indicators.find((item) => item.name === axisName)
        return found ? Number(found.max) || 0 : 0
      }),
    )
    return { name: axisName, max }
  })
  const series = radars.map((radar) => ({
    name: radar.name || '选手',
    values: names.map((axisName) => {
      const index = radar.indicators.findIndex((item) => item.name === axisName)
      return index >= 0 ? Number(radar.values[index]) || 0 : 0
    }),
  }))
  return { indicators, series }
}

function rowValue(raw) {
  return num(pick(raw, ['count', 'value', 'total', 'match_count', 'matches', 'num', 'times', 'points'], 0)) || 0
}

function pickRegionPayload(payload, region) {
  if (!region || region === 'All') return payload
  const source = asObject(payload)
  const keys = [region, regionLabel(region), String(region).toLowerCase()]
  for (const key of keys) {
    if (source[key] != null) return source[key]
  }
  return payload
}

function pairsFrom(payload) {
  const list = asList(payload)
  if (list.length) {
    return list.map((raw) => ({
      label: String(pick(raw, ['month', 'date', 'label', 'dt', 'time', 'name'], '')),
      name: String(pick(raw, ['map', 'map_name', 'name', 'label'], '')),
      value: rowValue(raw),
      region: pick(raw, ['region', 'area'], ''),
      points: num(pick(raw, ['points', 'point', 'integral', 'value'], null)),
    }))
  }
  const source = asObject(payload)
  const labels = source.months || source.labels || source.xAxis || source.x
  if (Array.isArray(labels)) {
    const values = source.values || source.counts || source.data || source.y || []
    return labels.map((label, index) => ({
      label: String(label),
      name: String(label),
      value: Number(values[index]) || 0,
      region: '',
      points: Number(values[index]) || 0,
    }))
  }
  const entries = Object.entries(source).filter(([, value]) => typeof value === 'number')
  if (entries.length) {
    return entries.map(([label, value]) => ({
      label,
      name: label,
      value: Number(value) || 0,
      region: '',
      points: Number(value) || 0,
    }))
  }
  return []
}

function filterRegionRows(rows, region) {
  if (!region || region === 'All' || !rows.some((row) => row.region)) return rows
  return rows.filter((row) => regionCode(row.region) === regionCode(region) || regionLabel(row.region) === regionLabel(region))
}

export function mapTrend(payload, region) {
  return filterRegionRows(pairsFrom(pickRegionPayload(payload, region)), region)
    .filter((row) => row.label)
}

export function mapMapDist(payload, region) {
  return filterRegionRows(pairsFrom(pickRegionPayload(payload, region)), region)
    .map((row) => ({ name: row.name || row.label, value: row.value }))
    .filter((row) => row.name)
}

export function mapRegionDist(payload) {
  const rows = pairsFrom(payload)
  return rows.map((row) => {
    const raw = row.region || row.name || row.label
    return { code: regionCode(raw), name: regionLabel(raw), value: row.value }
  }).filter((row) => row.name && row.name !== '未知')
}

function pointLabel(raw, index) {
  const value = pick(raw, ['time', 'label', 'minute', 'ts', 'datetime', 'date'], '')
  if (!value) return String(index + 1)
  const text = String(value)
  const clock = text.match(/(\d{1,2}:\d{2}(?::\d{2})?)/)
  if (clock) return clock[1]
  return text
}

export function mapRealtime(payload) {
  const source = asObject(payload)
  const list = asList(payload)
  const seriesSource = list.length ? list : asList(source.series || source.points || source.history || source.trend)
  const series = seriesSource.map((raw, index) => {
    if (typeof raw === 'number') return { label: String(index + 1), live: raw, viewers: null }
    return {
      label: pointLabel(raw, index),
      live: num(pick(raw, ['live', 'live_matches', 'matches', 'count', 'value'], null)),
      viewers: num(pick(raw, ['viewers', 'online', 'online_viewers', 'heat'], null)),
    }
  })
  const last = series.length ? series[series.length - 1] : null
  return {
    live: num(pick(source, ['live_matches', 'live_count', 'live', 'ongoing'], null)) ?? last?.live ?? 0,
    viewers: num(pick(source, ['viewers', 'online', 'online_viewers'], null)) ?? last?.viewers ?? null,
    series,
  }
}

export function mapSearch(payload) {
  const source = asObject(payload)
  let teams = asList(source.teams || source.team).map(mapTeam)
  let players = asList(source.players || source.player).map(mapPlayer)
  let events = asList(source.events || source.event).map(mapEvent)
  if (teams.length || players.length || events.length) return { teams, players, events }
  const flat = asList(payload)
  teams = []
  players = []
  events = []
  flat.forEach((item) => {
    const kind = String(item.type || item.category || item.kind || '').toLowerCase()
    if (kind.includes('player') || kind.includes('选手')) players.push(mapPlayer(item))
    else if (kind.includes('event') || kind.includes('赛事')) events.push(mapEvent(item))
    else if (kind.includes('team') || kind.includes('战队')) teams.push(mapTeam(item))
    else if (item.player_name || item.nickname) players.push(mapPlayer(item))
    else if (item.event_name || item.start_date) events.push(mapEvent(item))
    else if (item.team_name || item.region) teams.push(mapTeam(item))
  })
  return { teams, players, events }
}

export function filterEventMatches(list, event) {
  if (!event) return list
  const informed = list.some((item) => item.eventId || (item.eventName && item.eventName !== '其他赛事'))
  if (!informed) return list
  return list.filter((item) => {
    if (item.eventId && event.id) return String(item.eventId) === String(event.id)
    if (item.eventName && event.name) return item.eventName === event.name
    return false
  })
}

export function filterTeamMatches(list, teamId) {
  if (!teamId) return list
  const informed = list.some((item) => item.teamA?.id || item.teamB?.id)
  if (!informed) return list
  return list.filter((item) => String(item.teamA?.id) === String(teamId) || String(item.teamB?.id) === String(teamId))
}

export function narrowMatches(list, params) {
  let next = list
  if (params.date && next.some((item) => item.date)) {
    next = next.filter((item) => item.date === params.date)
  }
  if (params.status && next.some((item) => item.status)) {
    next = next.filter((item) => item.status === params.status)
  }
  if (params.live_only && next.some((item) => item.status)) {
    next = next.filter((item) => item.status === 'live')
  }
  if (params.event_id) next = filterEventMatches(next, { id: params.event_id, name: params.event_name })
  if (params.team_id) next = filterTeamMatches(next, params.team_id)
  return next
}
