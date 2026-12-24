<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { assetUrl, getPlayers, getTeams } from '../../api/request'
import { monogram, readJson, writeJson } from '../../utils/ui'

const STORAGE_KEY = 'csgo_manager_save_v1'
const MAX_ROSTER = 7
const MIN_ROSTER = 5
const MAX_ROUNDS = 7
const MAP_NAMES = ['Mirage', 'Inferno', 'Nuke', 'Ancient', 'Anubis', 'Dust II', 'Train', 'Overpass']

const TACTICS = [
  { key: 'balanced', name: '均衡默认', short: '均衡', desc: '攻守两端不额外加成，适合阵容尚未磨合的球队。', atk: 1.0, def: 1.0, tag: '稳健' },
  { key: 'rush', name: '快攻凶压', short: '快攻', desc: 'T 方提速抢点、靠突破手撕开防线：进攻 +8%，防守 -5%，突破手与步枪手发挥 +5%。', atk: 1.08, def: 0.95, tag: '激进' },
  { key: 'control', name: '控图运营', short: '控图', desc: '慢节奏默认控图：进攻 -3%，防守 +6%，指挥（IGL）作用 +12%。', atk: 0.97, def: 1.06, tag: '运营' },
  { key: 'sniper', name: '狙击核心', short: '狙核', desc: '围绕狙击手打默认：狙击手（AWPer）发挥 +15%，其余选手 -4%。', atk: 1.03, def: 1.02, tag: '核心' },
]

const ROLE_FILTERS = [
  { value: '', label: '全部' },
  { value: 'IGL', label: '指挥' },
  { value: 'AWPer', label: '狙击手' },
  { value: 'Entry', label: '突破手' },
  { value: 'Rifler', label: '步枪手' },
  { value: 'Support', label: '辅助' },
  { value: 'Lurker', label: '游离' },
]

const REGIONS = [
  { value: '', label: '全部赛区' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
  { value: 'ALL', label: '全球' },
]

const toast = inject('toast')
const routerNav = inject('nav')

const loading = ref(true)
const loadError = ref('')
const teams = ref([])
const allPlayers = ref([])
const playersByTeam = ref({})
const state = ref(null)

const regionFilter = ref('')
const tab = ref('roster')
const marketRole = ref('')
const marketLimit = ref(28)
const resultModal = ref(null)
const seasonModal = ref(false)

/* ---------- 基础数据 ---------- */
function round2(value) {
  return Math.round(Number(value || 0) * 100) / 100
}

function round4(value) {
  return Math.round(Number(value || 0) * 10000) / 10000
}

function money(value) {
  return `${Math.round(Number(value) || 0)} 万`
}

function findTeam(id) {
  return teams.value.find((t) => Number(t.id) === Number(id)) || null
}

function teamAvgRating(teamId) {
  const list = playersByTeam.value[teamId] || []
  if (!list.length) return 1
  return round2(list.reduce((sum, p) => sum + Number(p.rating), 0) / list.length)
}

// 只有现役满 5 人的队伍可以执教（v1.23.0 起个别队伍现役 3~4 人或暂无现役阵容）
function canCoach(team) {
  return (playersByTeam.value[team.id] || []).length >= 5
}

function rankOf(team) {
  return teams.value.findIndex((t) => Number(t.id) === Number(team.id)) + 1
}

function initialBudget(team) {
  const rank = rankOf(team) || teams.value.length
  return 900 + Math.round((teams.value.length - rank + 1) * 55)
}

function difficultyOf(team) {
  const rank = rankOf(team) || 99
  if (rank <= 6) return { label: '豪门', cls: 'gold', desc: '阵容豪华，目标冠军' }
  if (rank <= 14) return { label: '劲旅', cls: 'blue', desc: '有实力冲击四强' }
  if (rank <= 24) return { label: '黑马', cls: 'green', desc: '需要补强阵容' }
  return { label: '草根', cls: 'gray', desc: '从零开始建队' }
}

function avatarUrl(p) {
  const raw = String(p?.avatar_url || '')
  if (raw.startsWith('/media/')) return assetUrl(raw)
  return ''
}

function priceOf(player) {
  const rating = Number(player?.rating || 1)
  return Math.max(60, Math.round(((rating - 0.55) * 1100) / 10) * 10)
}

function sellValue(player) {
  return Math.round(priceOf(player) * 0.7)
}

function trainCost(player) {
  return 40 + Math.round((Number(player?.rating || 1) - 0.7) * 120)
}

function clamp(value, low, high) {
  return Math.max(low, Math.min(high, value))
}

/* ---------- RNG ---------- */
function hashStr(text) {
  let hash = 2166136261
  for (const ch of String(text)) {
    hash ^= ch.charCodeAt(0)
    hash = Math.imul(hash, 16777619)
  }
  return hash >>> 0
}

function mulberry32(seed) {
  let a = seed >>> 0
  return function next() {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function baseTeamPower(teamId) {
  const list = playersByTeam.value[teamId] || []
  const avg = list.length ? list.reduce((sum, p) => sum + Number(p.rating), 0) / list.length : 1
  const team = findTeam(teamId)
  const maxPoints = Math.max(1, ...teams.value.map((t) => Number(t.ranking_points) || 0))
  return round4(avg * (0.88 + 0.12 * (Number(team?.ranking_points || 0) / maxPoints)))
}

/* ---------- 存档 ---------- */
function save() {
  if (state.value) writeJson(STORAGE_KEY, state.value)
}

function buildLeague(userTeam) {
  const sameRegion = teams.value
    .filter((t) => Number(t.id) !== Number(userTeam.id) && t.region === userTeam.region)
    .sort((a, b) => Number(b.ranking_points) - Number(a.ranking_points))
  const others = teams.value
    .filter((t) => Number(t.id) !== Number(userTeam.id) && t.region !== userTeam.region)
    .sort((a, b) => Number(b.ranking_points) - Number(a.ranking_points))
  const opponents = [...sameRegion, ...others].slice(0, MAX_ROUNDS)
  const ids = [Number(userTeam.id), ...opponents.map((t) => Number(t.id))]
  const arr = ids.slice()
  const rounds = []
  for (let r = 0; r < MAX_ROUNDS; r++) {
    const pairs = []
    for (let i = 0; i < 4; i++) pairs.push({ home: arr[i], away: arr[7 - i] })
    rounds.push(pairs)
    arr.splice(1, 0, arr.pop())
  }
  return { ids, rounds }
}

function startCareer(team) {
  if (!canCoach(team)) {
    pushToast('该队现役选手不足 5 人，无法执教')
    return
  }
  const league = buildLeague(team)
  const teamPlayers = (playersByTeam.value[team.id] || []).slice().sort((a, b) => Number(b.rating) - Number(a.rating))
  const roster = teamPlayers.map((p, index) => ({
    id: p.id,
    nickname: p.nickname,
    role: p.role,
    role_label: p.role_label || p.role,
    rating: round2(p.rating),
    form: 70,
    stamina: 100,
    starter: index < 5,
    avatar_url: p.avatar_url || '',
  }))
  const rank = rankOf(team)
  const leaguePower = {}
  for (const id of league.ids) {
    if (Number(id) !== Number(team.id)) leaguePower[id] = baseTeamPower(id)
  }
  const standings = {}
  for (const id of league.ids) standings[id] = { w: 0, l: 0, rw: 0, rl: 0 }
  state.value = {
    version: 1,
    teamId: Number(team.id),
    season: 1,
    round: 0,
    budget: initialBudget(team),
    roster,
    tactics: 'balanced',
    ap: 2,
    leagueTeamIds: league.ids,
    rounds: league.rounds,
    leaguePower,
    standings,
    log: [],
    lastMatch: null,
    seasonSummary: null,
    target: rank <= 8 ? 4 : rank <= 20 ? 6 : 4,
    startedAt: Date.now(),
  }
  save()
  tab.value = 'roster'
  resultModal.value = null
  seasonModal.value = false
  toast(`已签约 ${team.short_name}，开始你的执教生涯`)
}

function resetCareer() {
  if (typeof window !== 'undefined' && !window.confirm('确定放弃当前执教进度，重新选择战队吗？')) return
  state.value = null
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    /* ignore */
  }
  tab.value = 'roster'
  resultModal.value = null
  seasonModal.value = false
}

/* ---------- 计算属性 ---------- */
const myTeam = computed(() => (state.value ? findTeam(state.value.teamId) : null))
const starters = computed(() => (state.value ? state.value.roster.filter((p) => p.starter).slice(0, 5) : []))
const bench = computed(() => (state.value ? state.value.roster.filter((p) => !p.starter) : []))
const tactic = computed(() => TACTICS.find((t) => t.key === state.value?.tactics) || TACTICS[0])

const myStanding = computed(() => {
  if (!state.value) return { w: 0, l: 0, rw: 0, rl: 0 }
  return state.value.standings[state.value.teamId] || { w: 0, l: 0, rw: 0, rl: 0 }
})

const standingsRows = computed(() => {
  const s = state.value
  if (!s) return []
  return s.leagueTeamIds
    .map((id) => {
      const row = s.standings[id] || { w: 0, l: 0, rw: 0, rl: 0 }
      const team = findTeam(id)
      return {
        teamId: id,
        name: team?.name || '',
        short: team?.short_name || '',
        isMe: Number(id) === Number(s.teamId),
        ...row,
        diff: row.rw - row.rl,
      }
    })
    .sort((a, b) => b.w - a.w || b.diff - a.diff || b.rw - a.rw || a.teamId - b.teamId)
})

const myRank = computed(() => {
  const index = standingsRows.value.findIndex((row) => row.isMe)
  return index >= 0 ? index + 1 : 0
})

const userFixtures = computed(() => {
  const s = state.value
  if (!s) return []
  return s.rounds.map((pairs, index) => {
    const pair = pairs.find((p) => Number(p.home) === Number(s.teamId) || Number(p.away) === Number(s.teamId))
    if (!pair) return null
    const isHome = Number(pair.home) === Number(s.teamId)
    const oppId = isHome ? pair.away : pair.home
    const opp = findTeam(oppId)
    const log = (s.log || []).find((row) => row.season === s.season && row.round === index + 1)
    return {
      round: index + 1,
      oppId,
      oppName: opp?.name || '',
      oppShort: opp?.short_name || '',
      home: isHome,
      done: !!log,
      win: log?.win,
      score: log?.score || '',
    }
  }).filter(Boolean)
})

const nextFixture = computed(() => {
  const s = state.value
  if (!s || s.round >= MAX_ROUNDS) return null
  return userFixtures.value.find((row) => row.round === s.round + 1) || null
})

const nextOpponent = computed(() => (nextFixture.value ? findTeam(nextFixture.value.oppId) : null))
const nextOppPower = computed(() => {
  if (!state.value || !nextFixture.value) return 0
  return state.value.leaguePower[nextFixture.value.oppId] || baseTeamPower(nextFixture.value.oppId)
})

function playerEffective(player) {
  const tac = tactic.value
  let rating = Number(player.rating)
  if (tac.key === 'sniper') rating *= player.role === 'AWPer' ? 1.15 : 0.96
  if (tac.key === 'control' && player.role === 'IGL') rating *= 1.12
  if (tac.key === 'rush' && (player.role === 'Entry' || player.role === 'Rifler')) rating *= 1.05
  const staminaFactor = 0.82 + (clamp(player.stamina, 0, 100) / 100) * 0.18
  const formFactor = 0.94 + (clamp(player.form, 0, 100) / 100) * 0.12
  return rating * staminaFactor * formFactor
}

const teamPower = computed(() => {
  if (!starters.value.length) return 0
  const list = starters.value
  const avg = list.reduce((sum, p) => sum + playerEffective(p), 0) / list.length
  return round4(avg * ((tactic.value.atk + tactic.value.def) / 2))
})

const powerGap = computed(() => {
  if (!state.value || !nextFixture.value) return 0
  const raw = teamPower.value - nextOppPower.value
  return Math.round((1 / (1 + Math.exp(-6.5 * raw))) * 100)
})

const filteredTeams = computed(() => {
  if (!regionFilter.value) return teams.value
  return teams.value.filter((t) => t.region === regionFilter.value)
})

const marketPlayers = computed(() => {
  const s = state.value
  if (!s) return []
  const owned = new Set(s.roster.map((p) => Number(p.id)))
  return allPlayers.value
    .filter((p) => !owned.has(Number(p.id)))
    .filter((p) => !marketRole.value || p.role === marketRole.value)
    .map((p) => ({
      id: p.id,
      nickname: p.nickname,
      role: p.role,
      role_label: p.role_label || p.role,
      rating: round2(p.rating),
      team_short_name: p.team_short_name || '自由人',
      avatar_url: p.avatar_url || '',
      price: priceOf(p),
    }))
    .sort((a, b) => b.rating - a.rating || a.id - b.id)
})

const marketShown = computed(() => marketPlayers.value.slice(0, marketLimit.value))

/* ---------- 阵容操作 ---------- */
function pushToast(message) {
  if (typeof toast === 'function') toast(message)
}

function trainPlayer(player) {
  const s = state.value
  if (!s) return
  if (s.ap <= 0) return pushToast('本周特训次数已用完，打一场比赛后恢复')
  if (player.stamina < 20) return pushToast(`${player.nickname} 体力不足，先安排休息`)
  const cost = trainCost(player)
  if (s.budget < cost) return pushToast('预算不足，先去打比赛赚取奖金')
  s.budget -= cost
  s.ap -= 1
  player.stamina = Math.max(0, player.stamina - 22)
  player.form = Math.min(100, player.form + 3)
  const chance = Math.max(0.35, 0.9 - (Number(player.rating) - 0.8) * 0.75)
  let gain = 0
  if (Number(player.rating) < 1.6 && Math.random() < chance) {
    gain = round2(Math.min(0.04, 0.01 + Math.random() * 0.025 + (player.rating < 1.0 ? 0.008 : 0)))
    player.rating = round2(Math.min(1.6, Number(player.rating) + gain))
  }
  pushToast(gain > 0 ? `${player.nickname} 特训突破，Rating +${gain.toFixed(2)}` : `${player.nickname} 完成特训，本次未突破`)
  save()
}

function restPlayer(player) {
  const s = state.value
  if (!s) return
  if (s.ap <= 0) return pushToast('本周特训次数已用完，打一场比赛后恢复')
  s.ap -= 1
  player.stamina = Math.min(100, player.stamina + 38)
  player.form = Math.min(100, player.form + 5)
  pushToast(`${player.nickname} 休息调整，体力 +38`)
  save()
}

function teamDrill() {
  const s = state.value
  if (!s) return
  if (s.ap <= 0) return pushToast('本周特训次数已用完，打一场比赛后恢复')
  if (s.budget < 180) return pushToast('预算不足，团队合练需要 180 万')
  s.budget -= 180
  s.ap -= 1
  s.roster.forEach((p) => {
    p.stamina = Math.max(0, p.stamina - 12)
    p.form = Math.min(100, p.form + 2)
  })
  let raised = 0
  starters.value.forEach((p) => {
    if (Number(p.rating) < 1.6) {
      p.rating = round2(Number(p.rating) + 0.01)
      raised += 1
    }
  })
  pushToast(`团队合练完成：${raised} 名首发 Rating +0.01`)
  save()
}

function toggleStarter(player) {
  const s = state.value
  if (!s) return
  if (player.starter) {
    const count = s.roster.filter((p) => p.starter).length
    if (count <= MIN_ROSTER) return pushToast('首发必须保持 5 人')
    player.starter = false
    pushToast(`${player.nickname} 下放替补席`)
  } else {
    const current = s.roster.filter((p) => p.starter)
    if (current.length < MIN_ROSTER) {
      player.starter = true
    } else {
      const weakest = current.slice().sort((a, b) => Number(a.rating) - Number(b.rating))[0]
      weakest.starter = false
      player.starter = true
      pushToast(`${player.nickname} 顶替 ${weakest.nickname} 进入首发`)
    }
  }
  save()
}

function autoStarters() {
  const s = state.value
  if (!s) return
  const sorted = s.roster.slice().sort((a, b) => Number(b.rating) - Number(a.rating))
  sorted.forEach((p, index) => {
    p.starter = index < MIN_ROSTER
  })
  pushToast('已按 Rating 自动安排首发五人')
  save()
}

function canSell(player) {
  const s = state.value
  if (!s || s.roster.length <= MIN_ROSTER) return false
  if (player.starter && starters.value.length <= MIN_ROSTER) return false
  return true
}

function sellPlayer(player) {
  const s = state.value
  if (!s) return
  if (s.roster.length <= MIN_ROSTER) return pushToast('至少保留 5 名选手')
  if (player.starter && starters.value.length <= MIN_ROSTER) return pushToast('首发至少 5 人，先调整首发再出售')
  const fee = sellValue(player)
  s.roster = s.roster.filter((p) => Number(p.id) !== Number(player.id))
  s.budget += fee
  pushToast(`已出售 ${player.nickname}，回收 ${fee} 万`)
  save()
}

/* ---------- 转会市场 ---------- */
function buyPlayer(player) {
  const s = state.value
  if (!s) return
  if (s.roster.length >= MAX_ROSTER) return pushToast(`阵容已满（最多 ${MAX_ROSTER} 人），请先出售一名选手`)
  if (s.budget < player.price) return pushToast(`预算不足，还差 ${Math.ceil(player.price - s.budget)} 万`)
  s.budget -= player.price
  s.roster.push({
    id: player.id,
    nickname: player.nickname,
    role: player.role,
    role_label: player.role_label,
    rating: round2(player.rating),
    form: 70,
    stamina: 100,
    starter: false,
    avatar_url: player.avatar_url || '',
  })
  if (s.roster.filter((p) => p.starter).length < MIN_ROSTER) {
    s.roster[s.roster.length - 1].starter = true
  }
  pushToast(`签下 ${player.nickname}，转会费 ${player.price} 万`)
  save()
}

function setTactic(key) {
  if (!state.value) return
  state.value.tactics = key
  const found = TACTICS.find((t) => t.key === key)
  pushToast(`战术已切换为「${found?.name || key}」`)
  save()
}

function moreMarket() {
  marketLimit.value += 30
}

/* ---------- 比赛模拟 ---------- */
function simulateSeries(powerA, powerB, tacA, tacB, rng) {
  const pool = MAP_NAMES.slice()
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1))
    const tmp = pool[i]
    pool[i] = pool[j]
    pool[j] = tmp
  }
  const maps = []
  let winsA = 0
  let winsB = 0
  let mapIndex = 0
  while (winsA < 2 && winsB < 2) {
    const name = pool[mapIndex % pool.length]
    let edge = powerA - powerB
    if (tacA && tacB) {
      const attackA = mapIndex % 2 === 0
      edge = powerA * (attackA ? tacA.atk : tacA.def) - powerB * (attackA ? tacB.def : tacB.atk)
    }
    let prob = 1 / (1 + Math.exp(-6.5 * edge))
    prob = clamp(prob, 0.1, 0.9)
    const aWins = rng() < prob
    const loser = clamp(Math.round(4 + rng() * 6 + Math.abs(prob - 0.5) * 6), 2, 11)
    const s1 = aWins ? 13 : loser
    const s2 = aWins ? loser : 13
    maps.push({ name, s1, s2, win: aWins })
    if (aWins) winsA += 1
    else winsB += 1
    mapIndex += 1
  }
  return { maps, w1: winsA, w2: winsB, win: winsA > winsB }
}

function buildBoxScore(players, maps, win, rng) {
  const rounds = maps.reduce((sum, m) => sum + m.s1 + m.s2, 0)
  return players.map((p) => {
    const base = 0.55 + (Number(p.rating) - 0.85) * 0.65 + (win ? 0.06 : -0.04) + (rng() - 0.5) * 0.16
    const kills = Math.max(3, Math.round(rounds * base * 0.95))
    const deathsBase = 0.62 - (Number(p.rating) - 0.9) * 0.22 + (win ? -0.05 : 0.05)
    const deaths = Math.max(3, Math.round(rounds * deathsBase + (rng() - 0.5) * 4))
    const assists = Math.max(0, Math.round(kills * 0.22 * (rng() * 0.8 + 0.6)))
    const adr = Math.round((65 + (Number(p.rating) - 0.8) * 65 + (win ? 6 : -4) + (rng() - 0.5) * 10) * 10) / 10
    const matchRating = round2(clamp(0.72 + (kills / Math.max(1, deaths)) * 0.42 + (win ? 0.08 : 0) + (rng() - 0.5) * 0.12, 0.55, 1.9))
    return {
      id: p.id,
      nickname: p.nickname,
      role_label: p.role_label,
      kills,
      deaths,
      assists,
      adr,
      matchRating,
      avatar_url: p.avatar_url || '',
    }
  })
}

function applyResult(homeId, awayId, homeWinsScore, awayWinsScore) {
  const s = state.value
  const home = s.standings[homeId] || (s.standings[homeId] = { w: 0, l: 0, rw: 0, rl: 0 })
  const away = s.standings[awayId] || (s.standings[awayId] = { w: 0, l: 0, rw: 0, rl: 0 })
  home.rw += homeWinsScore
  home.rl += awayWinsScore
  away.rw += awayWinsScore
  away.rl += homeWinsScore
  if (homeWinsScore > awayWinsScore) {
    home.w += 1
    away.l += 1
  } else {
    away.w += 1
    home.l += 1
  }
}

function playRound() {
  const s = state.value
  if (!s || s.round >= MAX_ROUNDS) return
  if (starters.value.length < MIN_ROSTER) return pushToast('首发不足 5 人，请先调整阵容')
  const roundIndex = s.round
  const pairs = s.rounds[roundIndex]
  const myPair = pairs.find((p) => Number(p.home) === Number(s.teamId) || Number(p.away) === Number(s.teamId))
  if (!myPair) return
  const isHome = Number(myPair.home) === Number(s.teamId)
  const oppId = isHome ? myPair.away : myPair.home
  const opp = findTeam(oppId)
  const rng = mulberry32(hashStr(`${s.teamId}|${s.season}|${roundIndex}`))
  const oppPower = s.leaguePower[oppId] || baseTeamPower(oppId)
  const series = simulateSeries(teamPower.value, oppPower, tactic.value, { atk: 1, def: 1 }, rng)
  const box = buildBoxScore(starters.value, series.maps, series.win, rng)
  const mvp = box.slice().sort((a, b) => b.matchRating - a.matchRating)[0]
  const gain = series.win ? 220 : 90

  s.roster.forEach((p) => {
    if (!p.starter) return
    p.stamina = clamp(Math.round(p.stamina - 16 + (series.win ? 2 : 0)), 5, 100)
    p.form = clamp(Math.round(p.form + (series.win ? 5 : -4)), 20, 100)
  })

  for (const pair of pairs) {
    if (Number(pair.home) === Number(s.teamId) || Number(pair.away) === Number(s.teamId)) {
      if (Number(pair.home) === Number(s.teamId)) applyResult(pair.home, pair.away, series.w1, series.w2)
      else applyResult(pair.home, pair.away, series.w2, series.w1)
    } else {
      const pH = s.leaguePower[pair.home] || 1
      const pA = s.leaguePower[pair.away] || 1
      const sim = simulateSeries(pH, pA, null, null, rng)
      applyResult(pair.home, pair.away, sim.w1, sim.w2)
    }
  }

  s.budget += gain
  s.round = roundIndex + 1
  s.ap = 2
  const score = `${series.w1} : ${series.w2}`
  const record = {
    season: s.season,
    round: roundIndex + 1,
    oppId,
    oppName: opp?.name || '',
    oppShort: opp?.short_name || '',
    home: isHome,
    win: series.win,
    score,
  }
  s.log = [record, ...(s.log || [])].slice(0, 60)
  const lastMatch = {
    ...record,
    maps: series.maps,
    box,
    mvp: mvp?.nickname || '',
    gain,
    roundLabel: `第 ${roundIndex + 1} / ${MAX_ROUNDS} 轮`,
  }
  s.lastMatch = lastMatch
  resultModal.value = lastMatch
  save()

  if (s.round >= MAX_ROUNDS) {
    finishSeason()
  }
}

function finishSeason() {
  const s = state.value
  if (!s) return
  const table = standingsRows.value
  const rank = table.findIndex((row) => row.isMe) + 1
  const champion = table[0]
  const prize = rank === 1 ? 2200 : rank === 2 ? 1200 : rank === 3 ? 700 : 300
  s.budget += prize
  s.seasonSummary = {
    season: s.season,
    rank,
    total: table.length,
    championId: champion?.teamId || 0,
    championName: champion?.name || '',
    championShort: champion?.short || '',
    prize,
    wins: myStanding.value.w,
    losses: myStanding.value.l,
    targetHit: rank <= (s.target || 4),
    target: `联赛前 ${s.target || 4}`,
  }
  s.ap = 0
  save()
  seasonModal.value = true
}

function closeResult() {
  resultModal.value = null
}

function openSeasonSummary() {
  resultModal.value = null
  seasonModal.value = true
}

function nextSeason() {
  const s = state.value
  if (!s) return
  const team = myTeam.value
  s.season += 1
  s.round = 0
  s.ap = 2
  s.seasonSummary = null
  s.lastMatch = null
  const league = buildLeague(team)
  s.leagueTeamIds = league.ids
  s.rounds = league.rounds
  const power = {}
  for (const id of league.ids) {
    if (Number(id) !== Number(s.teamId)) power[id] = baseTeamPower(id)
  }
  s.leaguePower = power
  const standings = {}
  for (const id of league.ids) standings[id] = { w: 0, l: 0, rw: 0, rl: 0 }
  s.standings = standings
  s.log = []
  s.roster.forEach((p) => {
    p.stamina = 100
    p.form = 70
  })
  seasonModal.value = false
  tab.value = 'league'
  save()
  pushToast(`第 ${s.season} 赛季开始，加油！`)
}

/* ---------- 初始化 ---------- */
function normalizeSaved(saved) {
  if (!saved || !saved.teamId || !Array.isArray(saved.roster) || !Array.isArray(saved.rounds)) return null
  if (!Array.isArray(saved.leagueTeamIds) || !saved.standings) return null
  return saved
}

async function loadBase() {
  loading.value = true
  loadError.value = ''
  try {
    const [teamPage, playerPage1, playerPage2] = await Promise.all([
      getTeams({ page: 1, size: 100 }),
      getPlayers({ page: 1, size: 100 }),
      getPlayers({ page: 2, size: 100 }),
    ])
    teams.value = (teamPage?.list || []).slice().sort((a, b) => Number(b.ranking_points) - Number(a.ranking_points))
    const players = [...(playerPage1?.list || []), ...(playerPage2?.list || [])]
    allPlayers.value = players
    const grouped = {}
    for (const p of players) {
      if (p.team_id == null) continue
      // 经理阵容只取现役（active）选手；替补/板凳进入转会市场
      if (p.status && p.status !== 'active') continue
      const key = p.team_id
      if (!grouped[key]) grouped[key] = []
      grouped[key].push(p)
    }
    playersByTeam.value = grouped
    const saved = normalizeSaved(readJson(STORAGE_KEY, null))
    if (saved && teams.value.some((t) => Number(t.id) === Number(saved.teamId)) && (grouped[saved.teamId] || []).length >= 5) {
      state.value = saved
    } else if (saved) {
      try {
        localStorage.removeItem(STORAGE_KEY)
      } catch {
        /* ignore */
      }
    }
  } catch (err) {
    loadError.value = err?.message || '数据加载失败'
  } finally {
    loading.value = false
  }
}

function gotoPage(path) {
  if (typeof routerNav === 'function') routerNav(path)
}

onMounted(loadBase)
</script>

<template>
  <view class="page inner manager-page">
    <PageHeader :title="state ? '电竞经理' : '电竞经理 · 选择战队'" :subtitle="state ? '第 ' + state.season + ' 赛季 · 执教 ' + (myTeam?.name || '') : '组建阵容 · 战术博弈 · 冲击联赛冠军'">
      <template #right>
        <button v-if="state" class="icon-btn" type="button" aria-label="重新执教" @click="resetCareer">
          <AppIcon name="refresh" :size="17" />
        </button>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton intro-skeleton"></view>
      <view v-for="n in 4" :key="n" class="skeleton team-skeleton"></view>
    </template>

    <view v-else-if="loadError" class="state error">
      <AppIcon name="info" :size="24" />
      <div style="margin-top: 6px">{{ loadError }}</div>
      <button class="btn primary small" type="button" @click="loadBase">重试</button>
    </view>

    <!-- 选择战队开始执教 -->
    <template v-else-if="!state">
      <view class="intro-card">
        <div class="intro-glow"></div>
        <span class="intro-badge"><AppIcon name="medal" :size="12" /> CS2 电竞经理</span>
        <h2>从零打造你的冠军战队</h2>
        <p>选择一支战队签约执教，管理 5 人首发、特训涨分、转会补强、战术博弈，在 8 队联赛的 7 轮单循环里冲击冠军。</p>
        <div class="intro-steps">
          <div><i>1</i><span>选战队</span></div>
          <div><i>2</i><span>练阵容</span></div>
          <div><i>3</i><span>打联赛</span></div>
          <div><i>4</i><span>争冠军</span></div>
        </div>
      </view>

      <div class="chips region-row">
        <button
          v-for="r in REGIONS"
          :key="r.value"
          class="chip"
          :class="{ on: regionFilter === r.value }"
          type="button"
          @click="regionFilter = r.value"
        >
          {{ r.label }}
        </button>
      </div>

      <div class="team-pick-list">
        <button
          v-for="team in filteredTeams"
          :key="team.id"
          class="team-pick-card"
          :class="{ disabled: !canCoach(team) }"
          type="button"
          @click="startCareer(team)"
        >
          <TeamLogo :name="team.name" :size="46" />
          <div class="grow tpc-info">
            <div class="tpc-name">
              <b>{{ team.name }}</b>
              <span class="diff-tag" :class="difficultyOf(team).cls">{{ difficultyOf(team).label }}</span>
            </div>
            <small>{{ team.region_label }} · {{ team.country }} · 积分 {{ team.ranking_points }} · 均评 {{ teamAvgRating(team.id) }}</small>
            <div class="tpc-meta">
              <span><AppIcon name="medal" :size="10" /> 启动资金 {{ money(initialBudget(team)) }}</span>
              <span><AppIcon name="users" :size="10" /> 现役 {{ (playersByTeam[team.id] || []).length }} 人</span>
            </div>
          </div>
          <span v-if="canCoach(team)" class="tpc-go">执教<AppIcon name="chevron-right" :size="12" /></span>
          <span v-else class="tpc-go disabled-go">现役不足</span>
        </button>
      </div>
    </template>

    <!-- 经理主界面 -->
    <template v-else>
      <!-- 顶部信息 -->
      <view class="mgr-hero">
        <div class="mgr-glow"></div>
        <div class="mgr-top">
          <TeamLogo v-if="myTeam" :name="myTeam.name" :size="50" ring />
          <div class="grow">
            <div class="mgr-name">{{ myTeam?.name }}</div>
            <small>{{ myTeam?.region_label }}赛区 · 第 {{ state.season }} 赛季 · 目标 联赛前 {{ state.target }}</small>
          </div>
          <div class="mgr-rank">
            <small>联赛排名</small>
            <b>#{{ myRank || '-' }}</b>
          </div>
        </div>
        <div class="mgr-stats">
          <div class="ms-item">
            <small>预算</small>
            <b class="accent">{{ money(state.budget) }}</b>
          </div>
          <i></i>
          <div class="ms-item">
            <small>战绩</small>
            <b>{{ myStanding.w }} 胜 {{ myStanding.l }} 负</b>
          </div>
          <i></i>
          <div class="ms-item">
            <small>本周特训</small>
            <b :class="{ amber: state.ap > 0 }">{{ state.ap }} / 2</b>
          </div>
          <i></i>
          <div class="ms-item">
            <small>首发战力</small>
            <b>{{ teamPower.toFixed(2) }}</b>
          </div>
        </div>
      </view>

      <!-- 标签页 -->
      <div class="mgr-tabs">
        <button class="mgr-tab" :class="{ on: tab === 'roster' }" type="button" @click="tab = 'roster'">
          <AppIcon name="users" :size="14" /> 阵容
        </button>
        <button class="mgr-tab" :class="{ on: tab === 'market' }" type="button" @click="tab = 'market'">
          <AppIcon name="share" :size="14" /> 转会
        </button>
        <button class="mgr-tab" :class="{ on: tab === 'league' }" type="button" @click="tab = 'league'">
          <AppIcon name="calendar" :size="14" /> 赛程
        </button>
        <button class="mgr-tab" :class="{ on: tab === 'tactics' }" type="button" @click="tab = 'tactics'">
          <AppIcon name="shield" :size="14" /> 战术
        </button>
      </div>

      <!-- ===== 阵容 ===== -->
      <template v-if="tab === 'roster'">
        <div class="section-head">
          <div>
            <h3 class="section-title">首发五人</h3>
            <div class="section-sub">阵容 {{ state.roster.length }} / {{ MAX_ROSTER }} 人 · 首发必须 5 人</div>
          </div>
          <button class="section-more" type="button" @click="autoStarters">
            <AppIcon name="sparkles" :size="12" /> 自动首发
          </button>
        </div>

        <view v-for="p in starters" :key="p.id" class="pl-card">
          <div class="pl-top">
            <img v-if="avatarUrl(p)" class="pl-ava" :src="avatarUrl(p)" :alt="p.nickname" loading="lazy" />
            <span v-else class="pl-ava mono">{{ monogram(p.nickname) }}</span>
            <div class="grow pl-id">
              <div class="pl-name">
                <b>{{ p.nickname }}</b>
                <span class="pl-role">{{ p.role_label }}</span>
                <span class="pl-star">首发</span>
              </div>
              <div class="pl-bars">
                <div class="pl-bar">
                  <small>体力</small>
                  <span><i class="stamina" :style="{ width: p.stamina + '%' }"></i></span>
                  <em :class="{ low: p.stamina < 40 }">{{ p.stamina }}</em>
                </div>
                <div class="pl-bar">
                  <small>状态</small>
                  <span><i class="form" :style="{ width: p.form + '%' }"></i></span>
                  <em :class="{ low: p.form < 40 }">{{ p.form }}</em>
                </div>
              </div>
            </div>
            <div class="pl-rating">
              <b>{{ Number(p.rating).toFixed(2) }}</b>
              <small>Rating</small>
            </div>
          </div>
          <div class="pl-actions">
            <button class="mini-btn primary" type="button" @click="trainPlayer(p)">
              <AppIcon name="bolt" :size="11" /> 特训 {{ trainCost(p) }}万
            </button>
            <button class="mini-btn" type="button" @click="restPlayer(p)">
              <AppIcon name="heart" :size="11" /> 休息
            </button>
            <button class="mini-btn" type="button" @click="toggleStarter(p)">
              <AppIcon name="refresh" :size="11" /> 下放
            </button>
            <button v-if="canSell(p)" class="mini-btn danger" type="button" @click="sellPlayer(p)">
              <AppIcon name="trash" :size="11" /> 出售 {{ sellValue(p) }}万
            </button>
          </div>
        </view>

        <div class="drill-card">
          <div class="drill-info">
            <b><AppIcon name="users" :size="14" /> 团队合练</b>
            <small>消耗 180 万 + 1 次特训 · 首发全员 Rating +0.01、体力 -12、状态 +2</small>
          </div>
          <button class="btn primary small" type="button" :disabled="state.ap <= 0 || state.budget < 180" @click="teamDrill">合练</button>
        </div>

        <template v-if="bench.length">
          <div class="section-head">
            <div>
              <h3 class="section-title">替补席</h3>
              <div class="section-sub">替补不消耗体力，可随时顶替首发</div>
            </div>
          </div>
          <view v-for="p in bench" :key="p.id" class="pl-card bench">
            <div class="pl-top">
              <img v-if="avatarUrl(p)" class="pl-ava" :src="avatarUrl(p)" :alt="p.nickname" loading="lazy" />
              <span v-else class="pl-ava mono">{{ monogram(p.nickname) }}</span>
              <div class="grow pl-id">
                <div class="pl-name">
                  <b>{{ p.nickname }}</b>
                  <span class="pl-role">{{ p.role_label }}</span>
                  <span class="pl-star gray">替补</span>
                </div>
                <div class="pl-bars">
                  <div class="pl-bar">
                    <small>体力</small>
                    <span><i class="stamina" :style="{ width: p.stamina + '%' }"></i></span>
                    <em :class="{ low: p.stamina < 40 }">{{ p.stamina }}</em>
                  </div>
                  <div class="pl-bar">
                    <small>状态</small>
                    <span><i class="form" :style="{ width: p.form + '%' }"></i></span>
                    <em :class="{ low: p.form < 40 }">{{ p.form }}</em>
                  </div>
                </div>
              </div>
              <div class="pl-rating amber">
                <b>{{ Number(p.rating).toFixed(2) }}</b>
                <small>Rating</small>
              </div>
            </div>
            <div class="pl-actions">
              <button class="mini-btn primary" type="button" @click="trainPlayer(p)">
                <AppIcon name="bolt" :size="11" /> 特训 {{ trainCost(p) }}万
              </button>
              <button class="mini-btn" type="button" @click="restPlayer(p)">
                <AppIcon name="heart" :size="11" /> 休息
              </button>
              <button class="mini-btn" type="button" @click="toggleStarter(p)">
                <AppIcon name="star" :size="11" /> 设为首发
              </button>
              <button v-if="canSell(p)" class="mini-btn danger" type="button" @click="sellPlayer(p)">
                <AppIcon name="trash" :size="11" /> 出售 {{ sellValue(p) }}万
              </button>
            </div>
          </view>
        </template>
      </template>

      <!-- ===== 转会 ===== -->
      <template v-else-if="tab === 'market'">
        <view class="market-head">
          <div class="mh-info">
            <b>转会市场</b>
            <small>预算 {{ money(state.budget) }} · 阵容 {{ state.roster.length }} / {{ MAX_ROSTER }} 人 · 出售按 70% 身价回收</small>
          </div>
          <span class="mh-count">{{ marketPlayers.length }} 人可签</span>
        </view>

        <div class="chips market-roles">
          <button
            v-for="r in ROLE_FILTERS"
            :key="r.value"
            class="chip"
            :class="{ on: marketRole === r.value }"
            type="button"
            @click="marketRole = r.value; marketLimit = 28"
          >
            {{ r.label }}
          </button>
        </div>

        <view class="market-list">
          <div v-for="p in marketShown" :key="p.id" class="mk-card">
            <img v-if="avatarUrl(p)" class="pl-ava" :src="avatarUrl(p)" :alt="p.nickname" loading="lazy" />
            <span v-else class="pl-ava mono">{{ monogram(p.nickname) }}</span>
            <div class="grow mk-info">
              <div class="mk-name">
                <b>{{ p.nickname }}</b>
                <span class="pl-role">{{ p.role_label }}</span>
              </div>
              <small>{{ p.team_short_name }} · 身价 {{ p.price }} 万</small>
            </div>
            <div class="mk-rating">
              <b>{{ p.rating.toFixed(2) }}</b>
              <small>Rating</small>
            </div>
            <button
              class="btn primary small mk-buy"
              type="button"
              :disabled="state.budget < p.price || state.roster.length >= MAX_ROSTER"
              @click="buyPlayer(p)"
            >
              签约
            </button>
          </div>
        </view>

        <button v-if="marketShown.length < marketPlayers.length" class="btn ghost block more-btn" type="button" @click="moreMarket">
          加载更多（还有 {{ marketPlayers.length - marketShown.length }} 人）
        </button>
        <div v-else class="market-end">已显示全部 {{ marketPlayers.length }} 名可签约选手</div>
      </template>

      <!-- ===== 赛程 ===== -->
      <template v-else-if="tab === 'league'">
        <!-- 赛季总结入口 -->
        <view v-if="state.seasonSummary" class="season-done-card">
          <div class="sdc-title"><AppIcon name="trophy" :size="16" /> 第 {{ state.season }} 赛季已结束</div>
          <p>最终排名 <b>第 {{ state.seasonSummary.rank }} 名</b> · 冠军 {{ state.seasonSummary.championName }} · 奖金 {{ money(state.seasonSummary.prize) }}</p>
          <button class="btn primary small" type="button" @click="nextSeason">开启第 {{ state.season + 1 }} 赛季</button>
        </view>

        <!-- 下一场 -->
        <view v-else-if="nextFixture && nextOpponent" class="next-match">
          <div class="nm-head">
            <span class="nm-round">第 {{ state.round + 1 }} / {{ MAX_ROUNDS }} 轮</span>
            <span class="nm-venue">{{ nextFixture.home ? '主场' : '客场' }}</span>
          </div>
          <div class="nm-teams">
            <div class="nm-side">
              <TeamLogo :name="myTeam?.name" :size="46" ring />
              <b>{{ myTeam?.short_name }}</b>
              <small>战力 {{ teamPower.toFixed(2) }}</small>
            </div>
            <div class="nm-vs">
              <span>VS</span>
              <small>胜率 {{ powerGap }}%</small>
            </div>
            <div class="nm-side right">
              <TeamLogo :name="nextOpponent.name" :size="46" />
              <b>{{ nextOpponent.short_name }}</b>
              <small>战力 {{ nextOppPower.toFixed(2) }}</small>
            </div>
          </div>
          <div class="nm-tip">
            <AppIcon name="info" :size="11" />
            <span>当前战术「{{ tactic.name }}」 · 首发体力与状态已计入战力 · 本周特训剩 {{ state.ap }} 次</span>
          </div>
          <button class="btn primary block nm-play" type="button" @click="playRound">
            <AppIcon name="play-fill" :size="15" /> 开始比赛
          </button>
        </view>

        <!-- 积分榜 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">联赛积分榜</h3>
            <div class="section-sub">8 支战队 · 7 轮单循环 · 胜场优先、小分决胜</div>
          </div>
        </div>
        <view class="standings">
          <div class="st-head">
            <span>#</span><span>战队</span><span>胜</span><span>负</span><span>小分</span>
          </div>
          <div v-for="(row, idx) in standingsRows" :key="row.teamId" class="st-row" :class="{ me: row.isMe }">
            <span class="st-rank" :class="{ top: idx < 3 }">{{ idx + 1 }}</span>
            <span class="st-team">
              <TeamLogo :name="row.name" :size="22" />
              <b>{{ row.short }}</b>
              <small v-if="row.isMe">我的战队</small>
            </span>
            <span class="st-w">{{ row.w }}</span>
            <span class="st-l">{{ row.l }}</span>
            <span class="st-diff">{{ row.rw }} : {{ row.rl }}</span>
          </div>
        </view>

        <!-- 我的赛程 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">我的赛程</h3>
            <div class="section-sub">7 轮单循环 · 点击最近一场可回看选手数据</div>
          </div>
        </div>
        <view class="fixture-list">
          <button
            v-for="fx in userFixtures"
            :key="fx.round"
            class="fx-row"
            type="button"
            :disabled="!fx.done || !state.lastMatch || state.lastMatch.round !== fx.round"
            @click="resultModal = state.lastMatch"
          >
            <span class="fx-round">R{{ fx.round }}</span>
            <TeamLogo :name="fx.oppName" :size="26" />
            <b class="grow">{{ fx.oppShort }} <small>{{ fx.home ? '主' : '客' }}</small></b>
            <template v-if="fx.done">
              <span class="fx-score" :class="{ win: fx.win }">{{ fx.score }}</span>
              <span class="fx-res" :class="{ win: fx.win }">{{ fx.win ? '胜' : '负' }}</span>
            </template>
            <span v-else class="fx-pending">{{ fx.round === state.round + 1 ? '下一场' : '未开始' }}</span>
          </button>
        </view>
      </template>

      <!-- ===== 战术 ===== -->
      <template v-else-if="tab === 'tactics'">
        <div class="section-head first">
          <div>
            <h3 class="section-title">战术板</h3>
            <div class="section-sub">不同战术会影响进攻 / 防守与位置加成</div>
          </div>
        </div>
        <view class="tactic-list">
          <button
            v-for="t in TACTICS"
            :key="t.key"
            class="tactic-card"
            :class="{ on: state.tactics === t.key }"
            type="button"
            @click="setTactic(t.key)"
          >
            <div class="tc-top">
              <span class="tc-tag">{{ t.tag }}</span>
              <b>{{ t.name }}</b>
              <span class="tc-check"><AppIcon v-if="state.tactics === t.key" name="check" :size="13" /></span>
            </div>
            <p>{{ t.desc }}</p>
            <div class="tc-mods">
              <span :class="{ up: t.atk > 1, down: t.atk < 1 }">进攻 ×{{ t.atk.toFixed(2) }}</span>
              <span :class="{ up: t.def > 1, down: t.def < 1 }">防守 ×{{ t.def.toFixed(2) }}</span>
            </div>
          </button>
        </view>

        <div class="section-head">
          <div>
            <h3 class="section-title">战力分析</h3>
            <div class="section-sub">当前首发在「{{ tactic.name }}」下的实际发挥</div>
          </div>
        </div>
        <view class="power-card">
          <div v-for="p in starters" :key="p.id" class="pw-row">
            <b>{{ p.nickname }}</b>
            <small>{{ p.role_label }}</small>
            <div class="pw-bar"><i :style="{ width: Math.min(100, (playerEffective(p) / 1.6) * 100) + '%' }"></i></div>
            <span>{{ playerEffective(p).toFixed(2) }}</span>
          </div>
          <div class="pw-foot">
            <span>首发平均战力 <b>{{ teamPower.toFixed(2) }}</b></span>
            <span>下轮对手 <b>{{ nextOpponent?.short_name || '—' }}</b> {{ nextOpponent ? nextOppPower.toFixed(2) : '' }}</span>
          </div>
        </view>
        <div class="tactic-tip">
          <AppIcon name="info" :size="12" />
          <span>体力低于 60 会明显拉低发挥，打完每场首发体力 -16 左右；每周 2 次特训可在「阵容」页使用，比赛后自动恢复。</span>
        </div>

        <div class="more-links">
          <button class="link-row" type="button" @click="gotoPage('/pages/predict/predict')">
            <span class="link-ic"><AppIcon name="crosshair" :size="16" /></span>
            <div class="grow"><b>胜负猜测</b><small>用历史数据预测真实战队交手胜率</small></div>
            <AppIcon name="chevron-right" :size="14" />
          </button>
          <button class="link-row" type="button" @click="gotoPage('/pages/mapspots/mapspots')">
            <span class="link-ic amber"><AppIcon name="pin" :size="16" /></span>
            <div class="grow"><b>地图点位</b><small>8 张地图常用点位道具</small></div>
            <AppIcon name="chevron-right" :size="14" />
          </button>
        </div>
      </template>
    </template>

    <!-- 比赛结果弹层 -->
    <view v-if="resultModal" class="sheet-mask" @click.self="closeResult">
      <view class="sheet result-sheet">
        <view class="sheet-grip"></view>
        <div class="res-head" :class="{ win: resultModal.win }">
          <div class="res-badge">{{ resultModal.win ? '胜利' : '失利' }}</div>
          <div class="res-vs">
            <b>{{ myTeam?.short_name }} {{ resultModal.score }} {{ resultModal.oppShort }}</b>
            <small>{{ resultModal.roundLabel }} · {{ resultModal.home ? '主场' : '客场' }} · 奖金 +{{ resultModal.gain }} 万</small>
          </div>
        </div>

        <div class="res-maps">
          <div v-for="(m, i) in resultModal.maps" :key="i" class="res-map" :class="{ win: m.win }">
            <small>图{{ i + 1 }} {{ m.name }}</small>
            <b>{{ m.s1 }} : {{ m.s2 }}</b>
            <span>{{ m.win ? '胜' : '负' }}</span>
          </div>
        </div>

        <div class="res-mvp">
          <AppIcon name="star-fill" :size="12" /> 本场 MVP：<b>{{ resultModal.mvp }}</b>
        </div>

        <div class="res-table">
          <div class="res-tr head">
            <span>选手</span><span>K / D / A</span><span>ADR</span><span>评分</span>
          </div>
          <div v-for="row in resultModal.box" :key="row.id" class="res-tr">
            <span class="res-name">
              <img v-if="avatarUrl(row)" class="res-ava" :src="avatarUrl(row)" :alt="row.nickname" loading="lazy" />
              <i v-else>{{ monogram(row.nickname) }}</i>
              <b>{{ row.nickname }}</b>
            </span>
            <span>{{ row.kills }} / {{ row.deaths }} / {{ row.assists }}</span>
            <span>{{ row.adr.toFixed(1) }}</span>
            <span class="res-rate">{{ row.matchRating.toFixed(2) }}</span>
          </div>
        </div>

        <div class="sheet-actions">
          <button v-if="state.round >= MAX_ROUNDS" class="btn primary" type="button" @click="openSeasonSummary">查看赛季总结</button>
          <button v-else class="btn primary" type="button" @click="closeResult">确定</button>
        </div>
      </view>
    </view>

    <!-- 赛季总结弹层 -->
    <view v-if="seasonModal && state.seasonSummary" class="sheet-mask" @click.self="seasonModal = false">
      <view class="sheet season-sheet">
        <view class="sheet-grip"></view>
        <div class="ss-hero">
          <AppIcon name="trophy" :size="30" />
          <h3>第 {{ state.seasonSummary.season }} 赛季总结</h3>
          <p>{{ state.seasonSummary.targetHit ? '董事会评价：目标达成，干得漂亮！' : '董事会评价：未达预期，下赛季继续补强。' }}</p>
        </div>
        <div class="ss-grid">
          <div><small>最终排名</small><b>第 {{ state.seasonSummary.rank }} 名</b></div>
          <div><small>联赛战绩</small><b>{{ state.seasonSummary.wins }} 胜 {{ state.seasonSummary.losses }} 负</b></div>
          <div><small>赛季奖金</small><b class="accent">{{ money(state.seasonSummary.prize) }}</b></div>
        </div>
        <div class="ss-champ">
          <AppIcon name="medal" :size="14" /> 联赛冠军：<b>{{ state.seasonSummary.championName }}</b>
          <span>（赛季目标：{{ state.seasonSummary.target }}）</span>
        </div>
        <div class="ss-note">新赛季赛程将重新抽签，对手战力重新计算；球员体力恢复满值、状态回到 70。</div>
        <div class="sheet-actions">
          <button class="btn primary block" type="button" @click="nextSeason">开启第 {{ state.season + 1 }} 赛季</button>
        </div>
      </view>
    </view>
  </view>
</template>

<style scoped>
.manager-page { padding-top: env(safe-area-inset-top); }
.manager-page .page-head { margin-bottom: 10px; }
.intro-skeleton { height: 190px; border-radius: 14px; }
.team-skeleton { height: 84px; margin-top: 10px; border-radius: 14px; }

/* 入口介绍 */
.intro-card {
  position: relative;
  padding: 18px 16px 15px;
  border-radius: 14px;
  overflow: hidden;
  background: linear-gradient(150deg, #36302a 0%, #282420 48%, #1c1917 100%);
  border: 1px solid rgba(128, 163, 192, 0.22);
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.3);
}
.intro-glow { position: absolute; right: -40px; top: -60px; width: 190px; height: 190px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.3), transparent 68%); pointer-events: none; }
.intro-badge { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 5px; font-size: 9.5px; font-weight: 700; color: #fde5db; background: rgba(201, 65, 11, 0.16); border: 1px solid rgba(201, 65, 11, 0.3); }
.intro-card h2 { margin: 10px 0 6px; font-size: 21px; font-weight: 850; letter-spacing: 0.01em; color: #ffffff; }
.intro-card p { margin: 0; font-size: 10.5px; line-height: 1.7; color: #b0bcc5; }
.intro-steps { display: flex; align-items: center; justify-content: space-between; gap: 4px; margin-top: 13px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.08); }
.intro-steps div { display: flex; flex-direction: column; align-items: center; gap: 4px; flex: 1; }
.intro-steps i { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; font-style: normal; font-size: 10px; font-weight: 800; color: #141210; background: #e66836; }
.intro-steps span { font-size: 9px; color: #a6b4bf; }

.region-row { margin-top: 14px; }
.team-pick-list { margin-top: 10px; display: flex; flex-direction: column; gap: 9px; }
.team-pick-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 12px;
  border-radius: 14px;
  background: linear-gradient(160deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  text-align: left;
  color: var(--text);
  transition: transform 0.15s, border-color 0.15s;
}
.team-pick-card:active { transform: scale(0.985); border-color: rgba(201, 65, 11, 0.35); }
.team-pick-card.disabled { opacity: 0.55; }
.tpc-go.disabled-go { color: var(--muted); background: rgba(255, 255, 255, 0.08); }
.tpc-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.tpc-name { display: flex; align-items: center; gap: 6px; min-width: 0; }
.tpc-name b { font-size: 13px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.diff-tag { flex: 0 0 auto; padding: 1px 6px; border-radius: 6px; font-size: 8px; font-weight: 750; }
.diff-tag.gold { color: #31230a; background: #ebcf9e; }
.diff-tag.blue { color: #f1f5f8; background: rgba(128, 163, 192, 0.3); }
.diff-tag.green { color: #fde4da; background: rgba(209, 106, 65, 0.26); }
.diff-tag.gray { color: #dce1e5; background: rgba(255, 255, 255, 0.12); }
.tpc-info > small { font-size: 9px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tpc-meta { display: flex; gap: 10px; margin-top: 3px; }
.tpc-meta span { display: inline-flex; align-items: center; gap: 3px; font-size: 8.5px; color: #d9a38e; }
.tpc-go { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 1px; padding: 5px 8px; border-radius: 5px; font-size: 10px; font-weight: 750; color: #141210; background: #e66836; }

/* 顶部经理卡 */
.mgr-hero {
  position: relative;
  padding: 14px 13px 12px;
  border-radius: 14px;
  overflow: hidden;
  background:
    radial-gradient(ellipse at 88% 0%, rgba(128, 163, 192, 0.2), transparent 56%),
    linear-gradient(155deg, #2d2823, #1c1917);
  border: 1px solid rgba(128, 163, 192, 0.18);
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.26);
}
.mgr-glow { position: absolute; left: -50px; bottom: -70px; width: 170px; height: 170px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.18), transparent 68%); pointer-events: none; }
.mgr-top { position: relative; display: flex; align-items: center; gap: 10px; }
.mgr-name { font-size: 16px; font-weight: 800; color: #ffffff; line-height: 1.25; }
.mgr-top small { display: block; margin-top: 2px; font-size: 9px; color: var(--muted); }
.mgr-rank { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; }
.mgr-rank small { font-size: 8px; color: var(--muted); }
.mgr-rank b { font-size: 22px; font-weight: 850; line-height: 1.1; color: var(--amber); font-variant-numeric: tabular-nums; }
.mgr-stats { position: relative; display: flex; align-items: center; justify-content: space-between; margin-top: 12px; padding-top: 11px; border-top: 1px solid rgba(255, 255, 255, 0.08); }
.ms-item { flex: 1; min-width: 0; text-align: center; }
.ms-item small { display: block; font-size: 8px; color: var(--muted); margin-bottom: 2px; }
.ms-item b { display: block; font-size: 12.5px; font-weight: 800; color: var(--text); white-space: nowrap; font-variant-numeric: tabular-nums; }
.ms-item b.accent { color: var(--accent); }
.ms-item b.amber { color: var(--amber); }
.mgr-stats > i { width: 1px; height: 22px; background: rgba(255, 255, 255, 0.08); }

/* 标签 */
.mgr-tabs { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; margin-top: 12px; padding: 4px; border-radius: 14px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.055); }
.mgr-tab { display: inline-flex; align-items: center; justify-content: center; gap: 4px; padding: 8px 2px; border-radius: 11px; font-size: 10.5px; font-weight: 650; color: var(--muted); transition: background 0.16s, color 0.16s; }
.mgr-tab.on { color: #141210; background: #e66836; box-shadow: none; }
.section-head.first { margin-top: 16px; }

/* 选手卡 */
.pl-card { margin-bottom: 9px; padding: 11px 11px 9px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.pl-card.bench { opacity: 0.94; }
.pl-top { display: flex; align-items: center; gap: 9px; }
.pl-ava { width: 38px; height: 38px; flex: 0 0 auto; border-radius: 12px; object-fit: cover; background: radial-gradient(circle at 50% 30%, #35414a, #1d1a17); border: 1px solid rgba(201, 65, 11, 0.3); }
.pl-ava.mono { display: inline-flex; align-items: center; justify-content: center; font-size: 10px; font-weight: 800; color: var(--accent); }
.pl-card.bench .pl-ava { border-color: rgba(217, 173, 98, 0.28); }
.pl-card.bench .pl-ava.mono { color: var(--amber); }
.pl-id { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.pl-name { display: flex; align-items: center; gap: 5px; min-width: 0; }
.pl-name b { font-size: 12.5px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pl-role { flex: 0 0 auto; padding: 1px 5px; border-radius: 5px; font-size: 8px; color: #bfd1df; background: rgba(128, 163, 192, 0.13); }
.pl-star { flex: 0 0 auto; padding: 1px 5px; border-radius: 5px; font-size: 8px; font-weight: 700; color: var(--accent); background: rgba(201, 65, 11, 0.12); }
.pl-star.gray { color: var(--muted); background: rgba(255, 255, 255, 0.07); }
.pl-bars { display: flex; flex-direction: column; gap: 3px; }
.pl-bar { display: flex; align-items: center; gap: 5px; }
.pl-bar small { flex: 0 0 auto; width: 20px; font-size: 8px; color: var(--muted); }
.pl-bar > span { flex: 1; height: 4px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.pl-bar i { display: block; height: 100%; border-radius: 5px; }
.pl-bar i.stamina { background: #a13408; }
.pl-bar i.form { background: #c0913f; }
.pl-bar em { flex: 0 0 auto; width: 20px; font-style: normal; font-size: 8px; text-align: right; color: #a6b4bf; font-variant-numeric: tabular-nums; }
.pl-bar em.low { color: #f5afa7; }
.pl-rating { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.pl-rating b { font-size: 16px; font-weight: 850; line-height: 1; color: var(--accent); font-variant-numeric: tabular-nums; }
.pl-rating.amber b { color: var(--amber); }
.pl-rating small { font-size: 7.5px; color: var(--muted); }
.pl-actions { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 9px; }
.mini-btn { display: inline-flex; align-items: center; gap: 3px; padding: 5px 8px; border-radius: 9px; font-size: 9px; font-weight: 650; color: var(--text-2); background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.055); white-space: nowrap; }
.mini-btn:active { transform: scale(0.96); }
.mini-btn.primary { color: #141210; background: #e66836; border-color: transparent; }
.mini-btn.danger { color: #f5afa7; background: rgba(239, 121, 108, 0.1); border-color: rgba(239, 121, 108, 0.16); }

.drill-card { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 4px; padding: 11px 12px; border-radius: 14px; background: linear-gradient(150deg, rgba(201, 65, 11, 0.1), rgba(255, 255, 255, 0.02)); border: 1px dashed rgba(201, 65, 11, 0.28); }
.drill-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.drill-info b { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 750; color: var(--text); }
.drill-info small { font-size: 8.5px; line-height: 1.5; color: var(--muted); }
.drill-card .btn { flex: 0 0 auto; }

/* 转会 */
.market-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 12px; padding: 11px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.mh-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.mh-info b { font-size: 13px; font-weight: 800; }
.mh-info small { font-size: 8.5px; color: var(--muted); line-height: 1.5; }
.mh-count { flex: 0 0 auto; padding: 3px 7px; border-radius: 5px; font-size: 8.5px; color: var(--accent); background: rgba(201, 65, 11, 0.1); white-space: nowrap; }
.market-roles { margin-top: 10px; }
.market-list { margin-top: 9px; display: flex; flex-direction: column; gap: 7px; }
.mk-card { display: flex; align-items: center; gap: 8px; padding: 9px 10px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.mk-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.mk-name { display: flex; align-items: center; gap: 5px; min-width: 0; }
.mk-name b { font-size: 12px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mk-info small { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mk-rating { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.mk-rating b { font-size: 13px; font-weight: 800; color: var(--accent); line-height: 1; font-variant-numeric: tabular-nums; }
.mk-rating small { font-size: 7px; color: var(--muted); }
.mk-buy { flex: 0 0 auto; padding: 0 10px; min-height: 30px; font-size: 10px; }
.more-btn { margin-top: 11px; }
.market-end { padding: 16px 0 2px; text-align: center; font-size: 9px; color: #627788; }

/* 赛程 */
.season-done-card { margin-top: 12px; padding: 13px; border-radius: 14px; background: linear-gradient(150deg, rgba(217, 173, 98, 0.14), rgba(255, 255, 255, 0.03)); border: 1px solid rgba(217, 173, 98, 0.28); }
.sdc-title { display: flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 800; color: #e8c78f; }
.season-done-card p { margin: 6px 0 10px; font-size: 10px; color: #c7b18b; line-height: 1.6; }
.season-done-card p b { color: #ffffff; }
.next-match { margin-top: 12px; padding: 13px 13px 12px; border-radius: 14px; background: radial-gradient(ellipse at 50% 0%, rgba(201, 65, 11, 0.14), transparent 62%), linear-gradient(160deg, #2d2823, #1c1917); border: 1px solid rgba(201, 65, 11, 0.2); box-shadow: 0 14px 30px rgba(0, 0, 0, 0.26); }
.nm-head { display: flex; align-items: center; justify-content: space-between; }
.nm-round { padding: 3px 8px; border-radius: 5px; font-size: 9px; font-weight: 700; color: var(--accent); background: rgba(201, 65, 11, 0.11); }
.nm-venue { font-size: 9px; color: var(--muted); }
.nm-teams { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 10px; }
.nm-side { display: flex; flex-direction: column; align-items: center; gap: 3px; flex: 1; min-width: 0; }
.nm-side b { max-width: 100%; font-size: 12px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nm-side small { font-size: 8px; color: var(--muted); }
.nm-vs { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 2px; }
.nm-vs span { font-size: 15px; font-weight: 850; font-style: italic; color: rgba(255, 255, 255, 0.5); }
.nm-vs small { font-size: 8px; color: var(--accent); white-space: nowrap; }
.nm-tip { display: flex; align-items: flex-start; gap: 5px; margin-top: 10px; padding: 7px 9px; border-radius: 10px; font-size: 8.5px; line-height: 1.55; color: #91a2af; background: rgba(255, 255, 255, 0.035); }
.nm-play { margin-top: 10px; display: inline-flex; align-items: center; justify-content: center; gap: 6px; }

.standings { padding: 4px 10px 6px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.st-head, .st-row { display: grid; grid-template-columns: 22px 1fr 28px 28px 54px; align-items: center; gap: 4px; }
.st-head { padding: 8px 0 6px; font-size: 8px; color: var(--muted); border-bottom: 1px solid rgba(255, 255, 255, 0.06); }
.st-head span:nth-child(n + 3) { text-align: center; }
.st-row { padding: 7px 0; }
.st-row + .st-row { border-top: 1px solid rgba(255, 255, 255, 0.04); }
.st-rank { width: 18px; height: 18px; display: inline-flex; align-items: center; justify-content: center; border-radius: 6px; font-size: 9px; font-weight: 800; color: var(--muted); background: rgba(255, 255, 255, 0.05); }
.st-rank.top { color: #141210; background: #ebcf9e; }
.st-team { display: flex; align-items: center; gap: 5px; min-width: 0; }
.st-team b { font-size: 10.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.st-team small { flex: 0 0 auto; padding: 1px 4px; border-radius: 4px; font-size: 7px; color: var(--accent); background: rgba(201, 65, 11, 0.11); }
.st-w, .st-l, .st-diff { font-size: 10.5px; text-align: center; font-variant-numeric: tabular-nums; color: var(--text-2); }
.st-w { font-weight: 750; color: var(--text); }
.st-diff { font-size: 9px; color: var(--muted); }
.st-row.me { margin: 0 -6px; padding-left: 6px; padding-right: 6px; border-radius: 9px; background: rgba(201, 65, 11, 0.09); }
.st-row.me .st-team b { color: var(--accent); }

.fixture-list { display: flex; flex-direction: column; gap: 6px; }
.fx-row { display: flex; align-items: center; gap: 7px; width: 100%; padding: 8px 10px; border-radius: 13px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; color: var(--text); }
.fx-row:disabled { opacity: 1; }
.fx-round { flex: 0 0 auto; width: 24px; font-size: 9px; font-weight: 800; color: var(--muted); }
.fx-row b { font-size: 11px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fx-row b small { font-size: 8px; font-weight: 500; color: var(--muted); }
.fx-score { font-size: 11px; font-weight: 750; font-variant-numeric: tabular-nums; color: #f5afa7; }
.fx-score.win { color: #dc8766; }
.fx-res { width: 18px; height: 18px; display: inline-flex; align-items: center; justify-content: center; border-radius: 6px; font-size: 8.5px; font-weight: 800; color: #f5afa7; background: rgba(239, 121, 108, 0.13); }
.fx-res.win { color: #dc8766; background: rgba(209, 106, 65, 0.14); }
.fx-pending { font-size: 8.5px; color: var(--muted); white-space: nowrap; }

/* 战术 */
.tactic-list { display: flex; flex-direction: column; gap: 9px; }
.tactic-card { width: 100%; padding: 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; color: var(--text); transition: border-color 0.16s, background 0.16s; }
.tactic-card.on { border-color: rgba(201, 65, 11, 0.5); background: linear-gradient(160deg, rgba(201, 65, 11, 0.1), #1d1a17); }
.tc-top { display: flex; align-items: center; gap: 7px; }
.tc-tag { flex: 0 0 auto; padding: 2px 6px; border-radius: 6px; font-size: 8px; font-weight: 700; color: var(--amber); background: rgba(217, 173, 98, 0.13); }
.tc-top b { flex: 1; font-size: 13px; font-weight: 800; }
.tc-check { width: 20px; height: 20px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; color: #141210; background: rgba(255, 255, 255, 0.07); }
.tactic-card.on .tc-check { background: var(--accent); }
.tactic-card p { margin: 7px 0 8px; font-size: 9.5px; line-height: 1.65; color: #95a5b3; }
.tc-mods { display: flex; gap: 6px; }
.tc-mods span { padding: 2px 7px; border-radius: 5px; font-size: 8.5px; font-weight: 650; color: var(--muted); background: rgba(255, 255, 255, 0.05); }
.tc-mods span.up { color: #dc8766; background: rgba(209, 106, 65, 0.1); }
.tc-mods span.down { color: #f5afa7; background: rgba(239, 121, 108, 0.1); }

.power-card { padding: 11px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.pw-row { display: grid; grid-template-columns: 82px 42px 1fr 36px; align-items: center; gap: 6px; padding: 5px 0; }
.pw-row b { font-size: 10.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pw-row small { font-size: 8.5px; color: var(--muted); white-space: nowrap; }
.pw-bar { height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.pw-bar i { display: block; height: 100%; border-radius: 5px; background: #a13408; }
.pw-row > span { font-size: 10px; font-weight: 750; text-align: right; color: var(--accent); font-variant-numeric: tabular-nums; }
.pw-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px; padding-top: 9px; border-top: 1px solid rgba(255, 255, 255, 0.055); font-size: 9px; color: var(--muted); }
.pw-foot b { color: var(--text); font-weight: 750; }
.tactic-tip { display: flex; align-items: flex-start; gap: 6px; margin-top: 11px; padding: 9px 11px; border-radius: 12px; font-size: 8.5px; line-height: 1.6; color: #7b8fa0; background: rgba(255, 255, 255, 0.028); border: 1px dashed rgba(255, 255, 255, 0.1); }
.more-links { display: flex; flex-direction: column; gap: 7px; margin-top: 13px; }
.link-row { display: flex; align-items: center; gap: 8px; width: 100%; padding: 10px 11px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; color: var(--text-2); }
.link-ic { width: 32px; height: 32px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 10px; color: #141210; background: #e97141; }
.link-ic.amber { background: #e6c284; }
.link-row .grow { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.link-row b { font-size: 11px; font-weight: 700; color: var(--text); }
.link-row small { font-size: 8px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* 比赛结果弹层 */
.result-sheet { max-height: 86vh; display: flex; flex-direction: column; overflow-y: auto; }
.res-head { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 14px; background: linear-gradient(150deg, rgba(239, 121, 108, 0.16), rgba(255, 255, 255, 0.02)); border: 1px solid rgba(239, 121, 108, 0.22); }
.res-head.win { background: linear-gradient(150deg, rgba(201, 65, 11, 0.16), rgba(255, 255, 255, 0.02)); border-color: rgba(201, 65, 11, 0.26); }
.res-badge { flex: 0 0 auto; padding: 4px 10px; border-radius: 9px; font-size: 12px; font-weight: 850; color: #ffffff; background: #f2948a; }
.res-head.win .res-badge { color: #141210; background: #e66836; }
.res-vs { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.res-vs b { font-size: 14px; font-weight: 850; color: #ffffff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.res-vs small { font-size: 8.5px; color: var(--muted); }
.res-maps { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.res-map { display: flex; align-items: center; gap: 5px; padding: 5px 8px; border-radius: 9px; font-size: 9px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.055); }
.res-map small { color: var(--muted); font-size: 8px; }
.res-map b { font-size: 10px; font-weight: 750; color: #f5afa7; font-variant-numeric: tabular-nums; }
.res-map.win b { color: #dc8766; }
.res-map span { font-size: 8px; font-weight: 700; color: var(--muted); }
.res-mvp { display: flex; align-items: center; gap: 5px; margin-top: 10px; font-size: 10px; color: var(--muted); }
.res-mvp b { color: var(--amber); font-weight: 750; }
.res-table { margin-top: 9px; border-radius: 13px; background: rgba(255, 255, 255, 0.028); border: 1px solid rgba(255, 255, 255, 0.05); padding: 2px 9px; }
.res-tr { display: grid; grid-template-columns: 1.15fr 1.2fr 0.55fr 0.5fr; align-items: center; gap: 4px; padding: 6px 0; font-size: 9.5px; color: var(--text-2); font-variant-numeric: tabular-nums; }
.res-tr + .res-tr { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.res-tr.head { font-size: 8px; color: var(--muted); }
.res-tr span:nth-child(n + 2) { text-align: right; }
.res-name { display: flex; align-items: center; gap: 5px; min-width: 0; }
.res-name b { font-size: 9.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.res-ava { width: 18px; height: 18px; border-radius: 50%; object-fit: cover; }
.res-name i { width: 18px; height: 18px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; font-style: normal; font-size: 7px; font-weight: 800; color: var(--accent); background: rgba(201, 65, 11, 0.14); }
.res-rate { font-weight: 800; color: var(--accent) !important; }

/* 赛季总结 */
.season-sheet { text-align: center; }
.ss-hero { display: flex; flex-direction: column; align-items: center; gap: 5px; padding: 6px 0 10px; color: var(--amber); }
.ss-hero h3 { margin: 0; font-size: 17px; font-weight: 850; color: #ffffff; }
.ss-hero p { margin: 0; font-size: 10px; color: var(--muted); }
.ss-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; margin-top: 6px; }
.ss-grid > div { padding: 10px 4px; border-radius: 13px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.055); }
.ss-grid small { display: block; font-size: 8px; color: var(--muted); margin-bottom: 3px; }
.ss-grid b { font-size: 12px; font-weight: 800; color: var(--text); }
.ss-grid b.accent { color: var(--accent); }
.ss-champ { display: flex; align-items: center; justify-content: center; gap: 4px; flex-wrap: wrap; margin-top: 11px; padding: 8px 10px; border-radius: 11px; font-size: 9.5px; color: var(--text-2); background: rgba(217, 173, 98, 0.08); border: 1px solid rgba(217, 173, 98, 0.18); }
.ss-champ b { color: #e8c78f; }
.ss-champ span { font-size: 8px; color: var(--muted); }
.ss-note { margin-top: 9px; font-size: 8.5px; line-height: 1.6; color: #7b8fa0; text-align: left; }
</style>
