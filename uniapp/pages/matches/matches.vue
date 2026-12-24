<script setup>
import { computed, inject, nextTick, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import MatchCard from '../../components/MatchCard.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { asMatch, assetUrl, getOverview, getPlayers, getRankings, getSchedule } from '../../api/request'
import { formatDateRange, formatMoney } from '../../utils/ui'
import { syncQuery } from '../../utils/route'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const TAB_KEYS = ['matches', 'teams', 'players', 'events']
const STATUS_KEYS = ['live', 'upcoming', 'finished']
const REGION_KEYS = ['EU', 'AM', 'AS']
const TEAM_REGION_KEYS = ['EU', 'AM', 'AS', 'ALL']
const EVENT_STATUS_KEYS = ['ongoing', 'upcoming', 'finished']
const PLAYER_MODE_KEYS = ['mvp', 'rating', 'adr', 'kpr']

const tab = ref(TAB_KEYS.includes(props.query.tab) ? props.query.tab : 'matches')
const statusFilter = ref(STATUS_KEYS.includes(props.query.status) ? props.query.status : 'all')
const region = ref(REGION_KEYS.includes(props.query.region) ? props.query.region : '')
const eventFilter = ref(props.query.event_id ? { id: props.query.event_id, name: props.query.event_name || '指定赛事' } : null)

const statusOptions = [
  { value: 'all', label: '全部' },
  { value: 'live', label: '直播中' },
  { value: 'upcoming', label: '未开始' },
  { value: 'finished', label: '已结束' },
]
const regions = [
  { value: '', label: '全部赛区' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
]
const eventStatusOptions = [
  { value: '', label: '全部' },
  { value: 'ongoing', label: '进行中' },
  { value: 'upcoming', label: '未开始' },
  { value: 'finished', label: '已结束' },
]
const teamRegions = [
  { value: '', label: '全部' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
  { value: 'ALL', label: '全球' },
]
const playerModes = [
  { value: 'mvp', label: 'MVP榜', unit: 'MVP', desc: '按赛季 MVP 次数排序' },
  { value: 'rating', label: 'Rating榜', unit: 'Rating', desc: '按个人综合 Rating 排序' },
  { value: 'adr', label: 'ADR榜', unit: 'ADR', desc: '按场均伤害 ADR 排序' },
  { value: 'kpr', label: 'KPR榜', unit: 'KPR', desc: '按每回合击杀 KPR 排序' },
]

const overview = ref({})
const rows = ref([])
const scheduleAll = ref([])
const scheduleMeta = ref({ since: '', historyTotal: 0 })
const total = ref(0)
const loading = ref(false)
const error = ref('')
const initialDay = /^\d{4}-\d{2}-\d{2}$/.test(String(props.query.day || '')) ? String(props.query.day) : ''
const selectedDate = ref(initialDay)
const selectedMonth = ref(initialDay.slice(0, 7))
const events = ref([])
const eventsLoading = ref(false)
const eventsError = ref('')
const eventStatus = ref(EVENT_STATUS_KEYS.includes(props.query.event_status) ? props.query.event_status : '')

// 战队 Tab
const teamList = ref([])
const teamsTotal = ref(0)
const teamRegion = ref(TEAM_REGION_KEYS.includes(props.query.team_region) ? props.query.team_region : '')
const teamsLoading = ref(false)
const teamsError = ref('')
const teamsLoaded = ref(false)

// 选手 Tab
const allPlayers = ref([])
const playersTotal = ref(0)
const playerMode = ref(PLAYER_MODE_KEYS.includes(props.query.player_mode) ? props.query.player_mode : 'mvp')
const playersLoading = ref(false)
const playersError = ref('')
const playersLoaded = ref(false)
const ROLE_META = [
  { role: 'AWPer', label: '狙击手', color: '#c9410b' },
  { role: 'Rifler', label: '步枪手', color: '#80a3c0' },
  { role: 'Entry', label: '突破手', color: '#d9ad62' },
  { role: 'IGL', label: '指挥', color: '#dec5a7' },
  { role: 'Support', label: '辅助', color: '#ee846a' },
]

const liveCount = computed(() => scheduleAll.value.filter((item) => item.status === 'live').length)

// ---------- 点击式赛程时间轴：按比赛日聚合，点哪天只看当天 ----------
// 日期条按自然日期正序排列（早 → 晚），最早有比赛的日期开始，最晚有比赛的日期结束
const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const NOW = new Date()
const TODAY_START = new Date(NOW.getFullYear(), NOW.getMonth(), NOW.getDate())
const pad2 = (value) => String(value).padStart(2, '0')
const STATUS_ORDER = { live: 0, upcoming: 1, finished: 2 }

function dayParts(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  const start = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diff = Math.round((start.getTime() - TODAY_START.getTime()) / 86400000)
  let relative = ''
  let relativeKind = ''
  if (diff === 0) { relative = '今天'; relativeKind = 'today' }
  else if (diff === 1) { relative = '明天'; relativeKind = 'tomorrow' }
  else if (diff === -1) { relative = '昨天'; relativeKind = 'yesterday' }
  return {
    date,
    diff,
    key: `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`,
    dayText: `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`,
    weekday: WEEKDAYS[date.getDay()],
    yearText: date.getFullYear() !== TODAY_START.getFullYear() ? `${date.getFullYear()}` : '',
    relative,
    relativeKind,
  }
}

const dateList = computed(() => {
  const groups = new Map()
  for (const item of rows.value) {
    const parts = dayParts(item.start_time)
    if (!parts) continue
    let group = groups.get(parts.key)
    if (!group) {
      group = { ...parts, items: [], liveCount: 0, hasLive: false }
      groups.set(parts.key, group)
    }
    group.items.push(item)
    if ((item.status || 'upcoming') === 'live') {
      group.liveCount += 1
      group.hasLive = true
    }
  }
  const list = Array.from(groups.values())
  for (const group of list) {
    group.items.sort((a, b) => {
      const orderA = STATUS_ORDER[a.status] ?? 3
      const orderB = STATUS_ORDER[b.status] ?? 3
      if (orderA !== orderB) return orderA - orderB
      return new Date(a.start_time).getTime() - new Date(b.start_time).getTime()
    })
  }
  return list.sort((a, b) => a.key.localeCompare(b.key))
})

const monthList = computed(() => {
  const groups = new Map()
  for (const day of dateList.value) {
    const key = day.key.slice(0, 7)
    let group = groups.get(key)
    if (!group) {
      const [year, month] = key.split('-')
      group = {
        key,
        year,
        month: Number(month),
        label: `${Number(month)}月`,
        yearText: year !== String(TODAY_START.getFullYear()) ? `${year}年` : '',
        total: 0,
        days: 0,
        liveCount: 0,
      }
      groups.set(key, group)
    }
    group.total += day.items.length
    group.days += 1
    group.liveCount += day.liveCount
  }
  const list = Array.from(groups.values())
  for (let i = 1; i < list.length; i += 1) {
    const prev = list[i - 1]
    if (prev.month === 12 && list[i].month === 1 && prev.year !== list[i].year) {
      prev.label = `${prev.year}年12月`
      list[i].label = `${list[i].year}年1月`
    }
  }
  return list
})
const monthDays = computed(() => dateList.value.filter((day) => day.key.slice(0, 7) === selectedMonth.value))

const liveDay = computed(() => dateList.value.find((day) => day.hasLive) || null)
const activeDay = computed(() => dateList.value.find((day) => day.key === selectedDate.value) || monthDays.value[0] || dateList.value[0] || null)

const tlStrip = ref(null)
const tlMonths = ref(null)

function scrollMonthActive(smooth = true) {
  const wrap = tlMonths.value
  if (!wrap) return
  const chip = wrap.querySelector('.tl-month.on')
  if (!chip) return
  const target = chip.offsetLeft - (wrap.clientWidth - chip.offsetWidth) / 2
  wrap.scrollTo({ left: Math.max(0, target), behavior: smooth ? 'smooth' : 'auto' })
}

function scrollToActive(smooth = true) {
  const wrap = tlStrip.value
  if (!wrap || !selectedDate.value) return
  const chip = wrap.querySelector(`.tl-chip[data-key="${selectedDate.value}"]`)
  if (!chip) return
  const target = chip.offsetLeft - (wrap.clientWidth - chip.offsetWidth) / 2
  wrap.scrollTo({ left: Math.max(0, target), behavior: smooth ? 'smooth' : 'auto' })
}

function pickDefaultDay(list) {
  if (!list.length) return ''
  const live = list.find((day) => day.hasLive)
  if (live) return live.key
  const today = list.find((day) => day.diff === 0)
  if (today) return today.key
  // 默认落在最近一个有比赛的历史比赛日，往前翻月份看更早的记录
  const past = list.filter((day) => day.diff <= 0)
  if (past.length) return past[past.length - 1].key
  return list[0].key
}

function defaultDayKey() {
  return pickDefaultDay(dateList.value)
}

function defaultDayKeyInMonth(monthKey) {
  return pickDefaultDay(dateList.value.filter((day) => day.key.slice(0, 7) === monthKey))
}

function syncSelectedDate() {
  if (!dateList.value.some((day) => day.key === selectedDate.value)) {
    selectedDate.value = defaultDayKey()
  }
  if (!monthList.value.some((month) => month.key === selectedMonth.value)) {
    selectedMonth.value = selectedDate.value.slice(0, 7)
  }
}

function pickDate(key) {
  if (!key) return
  selectedMonth.value = key.slice(0, 7)
  if (selectedDate.value === key) return
  selectedDate.value = key
}

function pickMonth(key) {
  if (!key || selectedMonth.value === key) return
  selectedMonth.value = key
  const dayKey = defaultDayKeyInMonth(key)
  if (dayKey) selectedDate.value = dayKey
  nextTick(() => scrollMonthActive(true))
}

const headerSub = computed(() => {
  if (tab.value === 'teams') return `${teamsTotal.value} 支战队 · 按赛季积分排序`
  if (tab.value === 'players') return `${playersTotal.value} 名选手 · 排行榜与数据图`
  if (tab.value === 'events') return `${events.value.length} 项赛事 · 近半年赛事记录`
  return `共 ${total.value} 场 · 近半年比赛记录 · 点击日期查看当日`
})

async function loadMatches() {
  loading.value = true
  error.value = ''
  try {
    const data = await getSchedule()
    const all = (data?.list || []).map(asMatch)
    scheduleAll.value = all
    scheduleMeta.value = {
      since: data?.since || '',
      historyTotal: Number(data?.history_total) || 0,
    }
    let filtered = all
    if (statusFilter.value !== 'all') filtered = filtered.filter((item) => item.status === statusFilter.value)
    if (region.value) filtered = filtered.filter((item) => item.region === region.value)
    if (eventFilter.value?.name) filtered = filtered.filter((item) => item.event_name === eventFilter.value.name)
    rows.value = filtered
    total.value = filtered.length
    syncSelectedDate()
    nextTick(() => {
      scrollMonthActive(false)
      scrollToActive(false)
    })
  } catch (err) {
    rows.value = []
    total.value = 0
    error.value = err?.message || '赛程加载失败'
  } finally {
    loading.value = false
  }
}

async function loadEvents() {
  eventsLoading.value = true
  eventsError.value = ''
  try {
    const data = await getSchedule()
    let list = data?.events || []
    if (eventStatus.value) list = list.filter((item) => item.status === eventStatus.value)
    events.value = list
  } catch (err) {
    eventsError.value = err?.message || '赛事加载失败'
    events.value = []
  } finally {
    eventsLoading.value = false
  }
}

async function loadTeams() {
  teamsLoading.value = true
  teamsError.value = ''
  try {
    const data = await getRankings({ page: 1, size: 100, region: teamRegion.value || undefined })
    teamList.value = data.list || []
    teamsTotal.value = Number(data.total || teamList.value.length)
    teamsLoaded.value = true
  } catch (err) {
    teamsError.value = err?.message || '战队加载失败'
    teamList.value = []
  } finally {
    teamsLoading.value = false
  }
}

async function loadPlayers() {
  playersLoading.value = true
  playersError.value = ''
  try {
    const [first, second] = await Promise.all([
      getPlayers({ page: 1, size: 100 }),
      getPlayers({ page: 2, size: 100 }).catch(() => ({ list: [], total: 0 })),
    ])
    const merged = [...(first.list || []), ...(second.list || [])]
    const seen = new Set()
    allPlayers.value = merged.filter((item) => (seen.has(item.id) ? false : seen.add(item.id)))
    playersTotal.value = Number(first.total || allPlayers.value.length)
    playersLoaded.value = true
  } catch (err) {
    playersError.value = err?.message || '选手加载失败'
    allPlayers.value = []
  } finally {
    playersLoading.value = false
  }
}

function pickEvent(event) {
  eventFilter.value = { id: event.id, name: event.name }
  statusFilter.value = 'all'
  region.value = ''
  tab.value = 'matches'
  loadMatches()
}

function clearEvent() {
  eventFilter.value = null
  loadMatches()
}

function selectTab(name) {
  if (tab.value === name) {
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  tab.value = name
}

function refresh() {
  if (tab.value === 'matches') loadMatches()
  else if (tab.value === 'teams') loadTeams()
  else if (tab.value === 'players') loadPlayers()
  else loadEvents()
}

// 选手榜与数据图
const metricConfig = computed(() => playerModes.find((item) => item.value === playerMode.value) || playerModes[0])

function metricValue(player) {
  if (playerMode.value === 'mvp') return Number(player.mvp_count) || 0
  if (playerMode.value === 'rating') return Number(player.rating) || 0
  if (playerMode.value === 'adr') return Number(player.adr) || 0
  return Number(player.kpr) || 0
}

function metricText(player) {
  if (playerMode.value === 'mvp') return `${Number(player.mvp_count) || 0}`
  if (playerMode.value === 'rating') return (Number(player.rating) || 0).toFixed(2)
  if (playerMode.value === 'adr') return (Number(player.adr) || 0).toFixed(1)
  return (Number(player.kpr) || 0).toFixed(2)
}

const playersSorted = computed(() => {
  return allPlayers.value.slice().sort((a, b) => {
    const diff = metricValue(b) - metricValue(a)
    if (diff !== 0) return diff
    return (Number(b.rating) || 0) - (Number(a.rating) || 0)
  })
})
const topPlayers = computed(() => playersSorted.value.slice(0, 20))
const chartPlayers = computed(() => playersSorted.value.slice(0, 10))
const chartMax = computed(() => Math.max(1e-6, ...chartPlayers.value.map((player) => metricValue(player))))

function metricBarWidth(player) {
  const ratio = metricValue(player) / chartMax.value
  return `${Math.max(8, Math.round(ratio * 100))}%`
}

const roleDist = computed(() => {
  const counts = {}
  for (const player of allPlayers.value) {
    const role = player.role || 'Rifler'
    counts[role] = (counts[role] || 0) + 1
  }
  const totalCount = allPlayers.value.length || 1
  return ROLE_META.filter((item) => counts[item.role]).map((item) => ({
    ...item,
    count: counts[item.role],
    percent: Math.round((counts[item.role] / totalCount) * 1000) / 10,
  }))
})
const roleTotal = computed(() => roleDist.value.reduce((sum, item) => sum + item.count, 0))
const roleDonutStyle = computed(() => {
  let acc = 0
  const parts = roleDist.value.map((item) => {
    const start = acc
    acc += item.percent
    return `${item.color} ${start}% ${Math.min(100, acc)}%`
  })
  return { background: `conic-gradient(${parts.join(', ')})` }
})

function rankClass(rank) {
  return rank === 1 ? 'gold' : rank === 2 ? 'silver' : rank === 3 ? 'bronze' : ''
}

watch(statusFilter, () => { if (tab.value === 'matches') loadMatches() })
watch(region, () => { if (tab.value === 'matches') loadMatches() })
watch(eventStatus, () => { if (tab.value === 'events') loadEvents() })
watch(teamRegion, () => { if (tab.value === 'teams') loadTeams() })
watch(tab, (value) => {
  if (value === 'matches') {
    if (!rows.value.length && !loading.value) loadMatches()
    else nextTick(() => scrollToActive(false))
  }
  if (value === 'teams' && !teamsLoaded.value && !teamsLoading.value) loadTeams()
  if (value === 'players' && !playersLoaded.value && !playersLoading.value) loadPlayers()
  if (value === 'events' && !events.value.length && !eventsLoading.value) loadEvents()
})
watch(selectedDate, () => { nextTick(() => scrollToActive(true)) })

// 把当前标签 / 筛选写回地址栏：进入战队、选手、比赛详情再返回时仍是离开前的视图
function syncUrl() {
  const ev = eventFilter.value
  const hasEvent = ev?.id && ev?.name && ev.name !== '指定赛事'
  syncQuery('/pages/matches/matches', {
    tab: tab.value === 'matches' ? '' : tab.value,
    status: statusFilter.value === 'all' ? '' : statusFilter.value,
    region: region.value,
    event_id: hasEvent ? ev.id : '',
    event_name: hasEvent ? ev.name : '',
    event_status: eventStatus.value,
    team_region: teamRegion.value,
    player_mode: playerMode.value === 'mvp' ? '' : playerMode.value,
    day: selectedDate.value,
  })
}

watch([tab, statusFilter, region, eventStatus, teamRegion, playerMode, selectedDate, () => eventFilter.value], syncUrl)

onMounted(() => {
  syncUrl()
  getOverview().then((data) => { overview.value = data || {} }).catch(() => {})
  if (tab.value === 'matches') loadMatches()
  else if (tab.value === 'teams') loadTeams()
  else if (tab.value === 'players') loadPlayers()
  else loadEvents()
})
</script>

<template>
  <view class="page matches-page">
    <header class="page-head">
      <div class="page-head-text">
        <h1>赛事中心</h1>
        <p>{{ headerSub }}</p>
      </div>
      <div class="page-head-extra">
        <button class="icon-btn" type="button" aria-label="搜索" @click="nav('/pages/list/list?focus=1')">
          <AppIcon name="search" :size="18" />
        </button>
        <button class="icon-btn" type="button" aria-label="刷新" @click="refresh">
          <AppIcon name="refresh" :size="17" />
        </button>
      </div>
    </header>

    <div class="segmented main-seg four-seg">
      <button type="button" :class="{ on: tab === 'matches' }" @click="selectTab('matches')">
        <AppIcon name="trophy" :size="14" /> 比赛
      </button>
      <button type="button" :class="{ on: tab === 'teams' }" @click="selectTab('teams')">
        <AppIcon name="shield" :size="14" /> 战队
      </button>
      <button type="button" :class="{ on: tab === 'players' }" @click="selectTab('players')">
        <AppIcon name="user" :size="14" /> 选手
      </button>
      <button type="button" :class="{ on: tab === 'events' }" @click="selectTab('events')">
        <AppIcon name="calendar" :size="14" /> 赛事
      </button>
    </div>

    <!-- 比赛 -->
    <template v-if="tab === 'matches'">
      <div v-if="eventFilter" class="event-filter">
        <div class="grow">
          <span class="tag amber">当前赛事</span>
          <b>{{ eventFilter.name }}</b>
        </div>
        <button class="ef-clear" type="button" @click="clearEvent"><AppIcon name="close" :size="13" /> 清除</button>
      </div>

      <div class="filter-block">
        <div class="chips">
          <button
            v-for="item in statusOptions"
            :key="item.value"
            class="chip"
            :class="{ on: statusFilter === item.value }"
            type="button"
            @click="statusFilter = item.value"
          >
            <i v-if="item.value === 'live' && statusFilter !== 'live'" class="chip-live"></i>
            {{ item.label }}<template v-if="item.value === 'live' && liveCount"> {{ liveCount }}</template>
          </button>
        </div>
        <div class="chips region-chips">
          <button
            v-for="item in regions"
            :key="item.value"
            class="chip region-chip"
            :class="{ on: region === item.value }"
            type="button"
            @click="region = item.value"
          >
            {{ item.label }}
          </button>
        </div>
      </div>

      <template v-if="loading">
        <view class="skeleton match-skeleton"></view>
        <view class="skeleton match-skeleton"></view>
        <view class="skeleton match-skeleton"></view>
      </template>
      <view v-else-if="error" class="state error">
        <AppIcon name="info" :size="24" />
        <view style="margin-top: 6px">{{ error }}</view>
        <button class="btn primary small" type="button" @click="loadMatches()">重试</button>
      </view>
      <template v-else>
        <template v-if="rows.length && activeDay">
          <div class="tl-summary">
            <span class="tl-sum-title"><AppIcon name="calendar" :size="12" /> 赛程时间轴</span>
            <span class="tl-hint">{{ dateList.length }} 个比赛日 · {{ monthList.length }} 个月</span>
            <button
              v-if="liveDay && activeDay.key !== liveDay.key"
              class="tl-jump"
              type="button"
              @click="pickDate(liveDay.key)"
            >
              <i class="tlc-dot"></i>直播日 {{ liveDay.dayText }}
            </button>
          </div>
          <div ref="tlMonths" class="tl-months" role="tablist" aria-label="按月份选择赛程">
            <button
              v-for="month in monthList"
              :key="month.key"
              class="tl-month"
              :class="{ on: selectedMonth === month.key, 'has-live': month.liveCount }"
              type="button"
              role="tab"
              :aria-selected="selectedMonth === month.key"
              :data-month="month.key"
              @click="pickMonth(month.key)"
            >
              <b><small v-if="month.yearText">{{ month.yearText }}</small>{{ month.label }}</b>
              <span><i v-if="month.liveCount" class="tlc-dot"></i>{{ month.total }} 场</span>
            </button>
          </div>
          <div ref="tlStrip" class="tl-strip" role="tablist" aria-label="按比赛日选择赛程">
            <button
              v-for="day in monthDays"
              :key="day.key"
              :data-key="day.key"
              class="tl-chip"
              :class="{ on: activeDay.key === day.key, 'has-live': day.liveCount, 'is-today': day.diff === 0 }"
              type="button"
              role="tab"
              :aria-selected="activeDay.key === day.key"
              @click="pickDate(day.key)"
            >
              <span class="tlc-week"><i v-if="day.liveCount" class="tlc-dot"></i>{{ day.weekday }}</span>
              <b class="tlc-day"><small v-if="day.yearText">{{ day.yearText }}</small>{{ day.dayText }}</b>
              <span class="tlc-sub"><template v-if="day.relative">{{ day.relative }}·</template>{{ day.items.length }}场</span>
            </button>
          </div>

          <div class="tl-panel">
            <div class="tld-head">
              <div class="tld-date">
                <span class="tld-node" :class="{ live: activeDay.liveCount, today: activeDay.diff === 0 }"><i v-if="activeDay.liveCount"></i></span>
                <b><small v-if="activeDay.yearText">{{ activeDay.yearText }}年</small>{{ activeDay.dayText }} {{ activeDay.weekday }}</b>
                <span v-if="activeDay.relative" class="tld-rel" :class="activeDay.relativeKind">{{ activeDay.relative }}</span>
                <span v-if="activeDay.liveCount" class="tld-live"><i></i>直播中 {{ activeDay.liveCount }}</span>
              </div>
              <span class="tld-count">{{ activeDay.items.length }} 场</span>
            </div>
            <div class="tl-cards">
              <MatchCard v-for="item in activeDay.items" :key="item.id" :match="item" compact time-only />
            </div>
          </div>
          <div class="list-end">— 共 {{ total }} 场 · {{ dateList.length }} 个比赛日 · 近半年 {{ scheduleMeta.since }} 起 · 站内赛事库 + HLTV / 虎扑 —</div>
        </template>
        <view v-else class="state">
          <AppIcon name="trophy" :size="26" />
          <view style="margin-top: 8px">该筛选条件下暂无比赛</view>
          <button class="btn ghost small" type="button" @click="statusFilter = 'all'; region = ''; eventFilter = null">重置筛选</button>
        </view>
      </template>
    </template>

    <!-- 战队 -->
    <template v-else-if="tab === 'teams'">
      <div class="chips teams-filter">
        <button
          v-for="item in teamRegions"
          :key="item.value"
          class="chip"
          :class="{ on: teamRegion === item.value }"
          type="button"
          @click="teamRegion = item.value"
        >
          {{ item.label }}
        </button>
      </div>

      <template v-if="teamsLoading">
        <view class="team-grid">
          <view v-for="n in 6" :key="n" class="skeleton team-skeleton"></view>
        </view>
      </template>
      <view v-else-if="teamsError" class="state error">
        <AppIcon name="info" :size="24" />
        <view style="margin-top: 6px">{{ teamsError }}</view>
        <button class="btn primary small" type="button" @click="loadTeams">重试</button>
      </view>
      <template v-else-if="teamList.length">
        <div class="team-grid">
          <button
            v-for="team in teamList"
            :key="team.id"
            class="team-card"
            type="button"
            @click="nav(`/pages/team/team?id=${team.id}`)"
          >
            <div class="tc-top">
              <span class="tc-rank" :class="rankClass(team.rank)">{{ team.rank }}</span>
              <span class="tc-region">{{ team.region_label || team.region }}</span>
            </div>
            <TeamLogo :name="team.short_name || team.name" :size="54" />
            <b class="tc-name">{{ team.short_name || team.name }}</b>
            <small class="tc-full">{{ team.name }}</small>
            <div class="tc-bottom">
              <span class="tc-pts">{{ team.ranking_points }}<small>分</small></span>
              <span class="tc-country">{{ team.country }}</span>
            </div>
          </button>
        </div>
        <div class="list-end">— 共 {{ teamsTotal }} 支战队 · 点击查看阵容与核心选手 —</div>
      </template>
      <view v-else class="state">该赛区暂无战队</view>
    </template>

    <!-- 选手 -->
    <template v-else-if="tab === 'players'">
      <div class="chips mode-chips">
        <button
          v-for="mode in playerModes"
          :key="mode.value"
          class="chip"
          :class="{ on: playerMode === mode.value }"
          type="button"
          @click="playerMode = mode.value"
        >
          {{ mode.label }}
        </button>
      </div>

      <template v-if="playersLoading">
        <view class="skeleton chart-skeleton"></view>
        <view class="skeleton lb-skeleton"></view>
        <view class="skeleton lb-skeleton"></view>
      </template>
      <view v-else-if="playersError" class="state error">
        <AppIcon name="info" :size="24" />
        <view style="margin-top: 6px">{{ playersError }}</view>
        <button class="btn primary small" type="button" @click="loadPlayers">重试</button>
      </view>
      <template v-else-if="allPlayers.length">
        <!-- 数据图：Top10 对比 + 位置分布 -->
        <view class="chart-card">
          <div class="row-between">
            <div>
              <div class="chart-title">选手 {{ metricConfig.unit }} Top 10</div>
              <div class="chart-sub">{{ metricConfig.desc }}</div>
            </div>
            <span class="tag">{{ metricConfig.label }}</span>
          </div>

          <div class="p-bar-list">
            <button
              v-for="(player, index) in chartPlayers"
              :key="player.id"
              class="p-bar-row"
              type="button"
              @click="nav(`/pages/player/player?id=${player.id}`)"
            >
              <span class="pb-rank" :class="`r${index + 1}`">{{ index + 1 }}</span>
              <img class="pb-avatar" :src="assetUrl(player.avatar_url)" :alt="player.nickname" loading="lazy" />
              <span class="pb-name">{{ player.nickname }}</span>
              <span class="pb-track"><i :style="{ width: metricBarWidth(player) }"></i></span>
              <b class="pb-value">{{ metricText(player) }}</b>
            </button>
          </div>

          <div class="role-chart">
            <div class="role-donut" :style="roleDonutStyle">
              <div class="donut-center"><b>{{ roleTotal }}</b><span>选手</span></div>
            </div>
            <div class="role-legend">
              <div class="role-title">选手位置分布</div>
              <div v-for="item in roleDist" :key="item.role" class="role-row">
                <i :style="{ background: item.color }"></i>
                <span>{{ item.label }}</span>
                <b>{{ item.count }} 人</b>
                <small>{{ item.percent }}%</small>
              </div>
            </div>
          </div>
          <div class="chart-note">统计范围：{{ roleTotal }} 名选手 · 数据来自 GET /api/players/</div>
        </view>

        <!-- 排行榜 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">选手排行榜</h3>
            <div class="section-sub">{{ metricConfig.desc }} · Top 20</div>
          </div>
          <button class="section-more" type="button" @click="nav(`/pages/player/player?id=${topPlayers[0].id}`)">
            查看榜首 <AppIcon name="chevron-right" :size="13" />
          </button>
        </div>

        <view class="lb-list">
          <button
            v-for="(player, index) in topPlayers"
            :key="player.id"
            class="lb-row"
            :class="`top-${index + 1}`"
            type="button"
            @click="nav(`/pages/player/player?id=${player.id}`)"
          >
            <div class="lb-rank" :class="`r${index + 1}`">
              <small>TOP</small>
              <b>{{ index + 1 }}</b>
            </div>
            <div class="lb-photo" :class="`bg-${index % 3}`">
              <img :src="assetUrl(player.avatar_url)" :alt="player.nickname" loading="lazy" />
            </div>
            <div class="grow lb-info">
              <div class="lb-name-row">
                <b>{{ player.nickname }}</b>
                <span v-if="player.status === 'active'" class="lb-active">现役</span>
              </div>
              <div class="lb-team-row">
                <TeamLogo :name="player.team_short_name || player.team_name" :size="20" />
                <span class="lb-team-name">{{ player.team_short_name || player.team_name }}</span>
                <span class="lb-role">{{ player.role_label || player.role }}</span>
              </div>
              <div class="lb-tags">
                <span class="tag amber">Rating {{ Number(player.rating || 0).toFixed(2) }}</span>
                <span class="tag">{{ player.mvp_count }} MVP</span>
                <span class="tag blue">ADR {{ Number(player.adr || 0).toFixed(1) }}</span>
              </div>
            </div>
            <div class="lb-right">
              <b>{{ metricText(player) }}</b>
              <span>{{ metricConfig.unit }}</span>
              <AppIcon name="chevron-right" :size="14" />
            </div>
          </button>
        </view>
        <div class="list-end">— 共 {{ playersTotal }} 名选手 · 点击选手查看七维雷达与 Rating 趋势 —</div>
      </template>
      <view v-else class="state">暂无选手数据</view>
    </template>

    <!-- 赛事 -->
    <template v-else>
      <div class="chips events-filter">
        <button
          v-for="item in eventStatusOptions"
          :key="item.value"
          class="chip"
          :class="{ on: eventStatus === item.value }"
          type="button"
          @click="eventStatus = item.value"
        >
          {{ item.label }}
        </button>
      </div>

      <template v-if="eventsLoading">
        <view class="skeleton event-skeleton"></view>
        <view class="skeleton event-skeleton"></view>
      </template>
      <view v-else-if="eventsError" class="state error">
        {{ eventsError }}
        <button class="btn primary small" type="button" @click="loadEvents">重试</button>
      </view>
      <template v-else-if="events.length">
        <div v-for="item in events" :key="item.id" class="event-card" @click="pickEvent(item)">
          <div class="ev-head">
            <span class="ev-tier">{{ item.tier_label || `${item.tier} 级` }}</span>
            <span class="ev-status" :class="item.status">{{ item.status_label || item.status }}</span>
            <span class="ev-date">{{ formatDateRange(item.start_date, item.end_date) }}</span>
          </div>
          <h3>{{ item.name }}</h3>
          <p class="ev-desc">{{ item.description || 'CS2 职业赛事' }}</p>
          <div class="ev-meta">
            <span><AppIcon name="pin" :size="12" />{{ item.location || '待定' }}</span>
            <span><AppIcon name="trophy" :size="12" />{{ item.match_count || 0 }} 场比赛</span>
            <span v-if="item.prize_pool"><AppIcon name="bolt" :size="12" />{{ formatMoney(item.prize_pool) }}</span>
            <span v-else><AppIcon name="bolt" :size="12" />官方赛事页可查奖金</span>
          </div>
          <div class="ev-foot">
            <span>查看该赛事比赛</span>
            <AppIcon name="arrow-right" :size="14" />
          </div>
        </div>
      </template>
      <view v-else class="state">暂无赛事</view>
    </template>
  </view>
</template>

<style scoped>
.matches-page { padding-top: env(safe-area-inset-top); }
.matches-page .page-head { margin-bottom: 10px; }
.main-seg { margin-bottom: 12px; }
.four-seg { padding: 4px; }
.four-seg button { display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 34px; font-size: 12px; }
.four-seg button.on { color: var(--accent); background: rgba(201, 65, 11, 0.13); box-shadow: none; font-weight: 700; }
.chip-live { display: inline-block; width: 5px; height: 5px; border-radius: 50%; background: var(--red); margin-right: 3px; vertical-align: 1px; }
.region-chips { margin-top: 8px; }
.region-chip { padding: 5px 11px; font-size: 11px; background: transparent; border-color: rgba(255, 255, 255, 0.08); }
.region-chip.on { background: rgba(201, 65, 11, 0.14); color: var(--accent); border-color: rgba(201, 65, 11, 0.3); box-shadow: none; font-weight: 650; }

.filter-block { margin-bottom: 12px; }
.event-filter {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding: 10px 12px;
  border-radius: 14px;
  background: linear-gradient(120deg, rgba(217, 173, 98, 0.14), rgba(32, 29, 26, 0.9));
  border: 1px solid rgba(217, 173, 98, 0.22);
}
.event-filter b { display: block; margin-top: 3px; font-size: 13px; font-weight: 700; }
.ef-clear { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; color: var(--muted); padding: 6px 9px; border-radius: 5px; background: rgba(0, 0, 0, 0.22); }

.match-skeleton { height: 118px; margin-bottom: 10px; }
.event-skeleton { height: 160px; margin-bottom: 11px; border-radius: 14px; }
.load-more { margin: 4px 0 2px; }
.list-end { padding: 14px 0 4px; text-align: center; font-size: 10px; color: #5c7080; line-height: 1.6; }

/* 战队 Tab */
.teams-filter { margin-bottom: 12px; }
.team-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.team-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 11px 10px 10px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  text-align: center;
  transition: transform 0.16s, border-color 0.16s;
}
.team-card:active { transform: scale(0.97); border-color: rgba(201, 65, 11, 0.35); }
.tc-top { display: flex; align-items: center; justify-content: space-between; width: 100%; margin-bottom: 7px; }
.tc-rank { display: inline-flex; align-items: center; justify-content: center; min-width: 22px; height: 20px; padding: 0 5px; border-radius: 7px; font-size: 11px; font-weight: 800; font-style: italic; color: var(--muted); background: rgba(255, 255, 255, 0.06); }
.tc-rank.gold { color: #34260d; background: #ebcf9e; }
.tc-rank.silver { color: #3a3633; background: linear-gradient(140deg, #f0f3f6, #bbc5cd); }
.tc-rank.bronze { color: #302513; background: #dcc193; }
.tc-region { font-size: 9px; color: var(--muted); padding: 2px 6px; border-radius: 6px; background: rgba(255, 255, 255, 0.05); }
.tc-name { margin-top: 9px; font-size: 14px; font-weight: 750; max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tc-full { margin-top: 1px; font-size: 9px; color: var(--muted); max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tc-bottom { display: flex; align-items: center; justify-content: space-between; width: 100%; margin-top: 9px; padding-top: 8px; border-top: 1px solid rgba(255, 255, 255, 0.055); }
.tc-pts { font-size: 13px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }
.tc-pts small { margin-left: 2px; font-size: 8.5px; font-weight: 500; color: var(--muted); }
.tc-country { font-size: 9px; color: var(--muted); max-width: 52%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.team-skeleton { height: 164px; border-radius: 14px; }

/* 选手 Tab */
.mode-chips { margin-bottom: 11px; }
.chart-card { padding: 14px 13px 11px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1c1917); border: 1px solid var(--line); }
.chart-title { font-size: 14px; font-weight: 750; }
.chart-sub { margin-top: 2px; font-size: 10px; color: var(--muted); }
.p-bar-list { margin-top: 11px; }
.p-bar-row { display: flex; align-items: center; gap: 7px; width: 100%; padding: 5px 0; text-align: left; }
.p-bar-row:active { opacity: 0.75; }
.pb-rank { width: 13px; flex: 0 0 auto; text-align: center; font-size: 10px; font-weight: 800; color: var(--muted); }
.pb-rank.r1 { color: #deb266; }
.pb-rank.r2 { color: #d4dbe0; }
.pb-rank.r3 { color: #c6aa79; }
.pb-avatar { width: 24px; height: 24px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: #1c1916; border: 1px solid rgba(255, 255, 255, 0.1); }
.pb-name { width: 60px; flex: 0 0 auto; font-size: 11px; font-weight: 600; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pb-track { flex: 1; height: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.065); overflow: hidden; }
.pb-track i { display: block; height: 100%; border-radius: 5px; background: #923916; }
.pb-value { width: 36px; flex: 0 0 auto; text-align: right; font-size: 11px; font-weight: 750; color: var(--accent); font-variant-numeric: tabular-nums; }
.p-bar-row:nth-child(1) .pb-track i { background: #b38a44; }

.role-chart { display: flex; align-items: center; gap: 14px; margin-top: 12px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.06); }
.role-donut { position: relative; width: 82px; height: 82px; flex: 0 0 auto; border-radius: 50%; }
.donut-center { position: absolute; inset: 13px; display: flex; flex-direction: column; align-items: center; justify-content: center; border-radius: 50%; background: #201c19; }
.donut-center b { font-size: 16px; font-weight: 800; color: var(--text); line-height: 1.1; }
.donut-center span { font-size: 8px; color: var(--muted); margin-top: 1px; }
.role-legend { flex: 1; min-width: 0; }
.role-title { font-size: 10px; font-weight: 650; color: var(--muted); margin-bottom: 4px; }
.role-row { display: flex; align-items: center; gap: 5px; padding: 2px 0; font-size: 10px; }
.role-row i { width: 6px; height: 6px; border-radius: 50%; flex: 0 0 auto; }
.role-row span { flex: 1; color: var(--text-2); white-space: nowrap; }
.role-row b { font-weight: 650; color: var(--text); font-variant-numeric: tabular-nums; }
.role-row small { width: 36px; text-align: right; color: var(--muted); font-size: 9px; }
.chart-note { margin-top: 9px; font-size: 8.5px; color: #5c7080; text-align: right; }
.chart-skeleton { height: 380px; border-radius: 14px; }
.lb-skeleton { height: 86px; margin-top: 10px; border-radius: 14px; }

.lb-list { display: flex; flex-direction: column; gap: 8px; }
.lb-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 9px 10px 9px 6px;
  border-radius: 14px;
  background: linear-gradient(160deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  text-align: left;
  transition: transform 0.16s, border-color 0.16s;
}
.lb-row:active { transform: scale(0.985); }
.lb-row.top-1 { border-color: rgba(217, 173, 98, 0.4); background: linear-gradient(150deg, rgba(217, 173, 98, 0.14), #1f1c1a 62%); }
.lb-row.top-2 { border-color: rgba(207, 215, 221, 0.24); }
.lb-row.top-3 { border-color: rgba(198, 170, 121, 0.28); }
.lb-rank { width: 26px; flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1; }
.lb-rank small { font-size: 6.5px; font-weight: 800; letter-spacing: 0.02em; color: var(--muted); }
.lb-rank b { font-size: 16px; font-weight: 900; font-style: italic; color: var(--muted); margin-top: 1px; }
.lb-rank.r1 small, .lb-rank.r1 b { color: #deb266; }
.lb-rank.r2 small, .lb-rank.r2 b { color: #d4dbe0; }
.lb-rank.r3 small, .lb-rank.r3 b { color: #c6aa79; }
.lb-photo { width: 58px; height: 58px; flex: 0 0 auto; border-radius: 14px; overflow: hidden; border: 1px solid rgba(255, 255, 255, 0.12); background: linear-gradient(145deg, #343f48, #27221e); }
.lb-photo.bg-1 { background: linear-gradient(145deg, #4d4234, #2a2622); }
.lb-photo.bg-2 { background: linear-gradient(145deg, #483a22, #211f1d); }
.lb-photo img { width: 100%; height: 100%; object-fit: cover; object-position: center 18%; transform: scale(1.06); }
.lb-info { min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.lb-name-row { display: flex; align-items: center; gap: 5px; }
.lb-name-row b { font-size: 14px; font-weight: 750; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lb-active { flex: 0 0 auto; padding: 1px 4px; border-radius: 4px; background: rgba(209, 106, 65, 0.13); color: var(--green); font-size: 8px; font-weight: 650; }
.lb-team-row { display: flex; align-items: center; gap: 4px; min-width: 0; font-size: 10px; color: var(--muted); }
.lb-team-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lb-role { flex: 0 0 auto; padding: 1px 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.06); font-size: 8.5px; color: var(--text-2); }
.lb-tags { display: flex; flex-wrap: wrap; gap: 4px; }
.lb-tags .tag { padding: 1px 5px; font-size: 8.5px; border-radius: 5px; }
.lb-right { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; padding-left: 2px; }
.lb-right b { font-size: 16px; font-weight: 850; color: var(--accent); font-variant-numeric: tabular-nums; line-height: 1.1; }
.lb-row.top-1 .lb-right b { color: var(--amber); }
.lb-right span { font-size: 8px; color: var(--muted); }
.lb-right .app-icon { margin-top: 4px; color: #5c7080; }

.events-filter { margin-bottom: 12px; }
.event-card {
  position: relative;
  margin-bottom: 11px;
  padding: 14px;
  border-radius: 14px;
  background: linear-gradient(155deg, #2a2622, #1c1917 80%);
  border: 1px solid var(--line);
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.16s, border-color 0.16s;
}
.event-card:active { transform: scale(0.985); }
.event-card::after {
  content: "";
  position: absolute;
  right: -30px;
  top: -30px;
  width: 110px;
  height: 110px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(201, 65, 11, 0.13), transparent 68%);
  pointer-events: none;
}
.ev-head { display: flex; align-items: center; gap: 6px; margin-bottom: 9px; }
.ev-tier { padding: 2px 7px; border-radius: 6px; font-size: 10px; font-weight: 750; color: var(--amber); background: rgba(217, 173, 98, 0.14); }
.ev-status { padding: 2px 7px; border-radius: 6px; font-size: 10px; font-weight: 650; color: var(--muted); background: rgba(255, 255, 255, 0.06); }
.ev-status.ongoing { color: #f4a197; background: rgba(239, 121, 108, 0.14); }
.ev-status.upcoming { color: #a7c0d4; background: rgba(128, 163, 192, 0.13); }
.ev-date { margin-left: auto; font-size: 10px; color: var(--muted); font-variant-numeric: tabular-nums; }
.event-card h3 { margin: 0; font-size: 16px; line-height: 1.35; font-weight: 750; }
.ev-desc { margin: 6px 0 0; font-size: 11px; line-height: 1.5; color: var(--muted); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.ev-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: 11px; font-size: 10.5px; color: var(--text-2); }
.ev-meta span { display: inline-flex; align-items: center; gap: 3px; }
.ev-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 11px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.055); color: var(--accent); font-size: 11.5px; font-weight: 650; }

/* ---------- 点击式赛程时间轴 ---------- */
.tl-months {
  display: flex;
  gap: 6px;
  margin: 0 -14px 9px;
  padding: 2px 14px 2px;
  overflow-x: auto;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}
.tl-months::-webkit-scrollbar { display: none; }
.tl-month {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  padding: 6px 11px;
  border-radius: 7px;
  background: transparent;
  border: 1px solid var(--line);
  color: var(--muted);
  transition: border-color 0.16s, background 0.16s, color 0.16s;
}
.tl-month b { font-size: 12px; font-weight: 750; color: var(--text-2); white-space: nowrap; }
.tl-month b small { margin-right: 1px; font-size: 9px; font-weight: 600; color: var(--muted); }
.tl-month span { display: inline-flex; align-items: center; gap: 3px; font-size: 9px; color: var(--muted); white-space: nowrap; }
.tl-month:active { transform: scale(0.96); }
.tl-month.on { border-color: var(--accent); background: rgba(255, 90, 31, 0.1); }
.tl-month.on b, .tl-month.on span { color: var(--accent); }
.tl-month.on b small { color: #e4aa94; }
.tl-month.has-live .tlc-dot { background: var(--red); }
.tl-summary { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 1px 2px 9px; }
.tl-sum-title { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 650; color: var(--text-2); white-space: nowrap; }
.tl-sum-title .app-icon { color: var(--accent); }
.tl-hint { font-size: 9.5px; color: var(--muted); white-space: nowrap; }
.tl-jump {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 5px;
  border: 1px solid rgba(239, 121, 108, 0.32);
  background: rgba(239, 121, 108, 0.12);
  color: #f5aca4;
  font-size: 9.5px;
  font-weight: 700;
  white-space: nowrap;
}
.tl-jump .tlc-dot { box-shadow: none; }
.tl-strip {
  position: relative;
  display: flex;
  gap: 8px;
  margin: 0 -14px 12px;
  padding: 2px 14px 8px;
  overflow-x: auto;
  scroll-snap-type: x proximity;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
}
.tl-strip::-webkit-scrollbar { display: none; }
.tl-chip {
  flex: 0 0 auto;
  min-width: 64px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 10px 7px;
  border-radius: 14px;
  scroll-snap-align: start;
  background: linear-gradient(165deg, #24211e, #1b1815);
  border: 1px solid var(--line);
  transition: transform 0.16s, border-color 0.16s, background 0.16s, box-shadow 0.16s;
}
.tl-chip:active { transform: scale(0.96); }
.tl-chip .tlc-week { display: inline-flex; align-items: center; gap: 3px; font-size: 9px; color: var(--muted); white-space: nowrap; }
.tlc-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--red); box-shadow: 0 0 0 2px rgba(239, 121, 108, 0.18); }
.tl-chip .tlc-day { display: inline-flex; align-items: baseline; gap: 2px; font-size: 15px; font-weight: 800; line-height: 1.15; color: var(--text-2); font-variant-numeric: tabular-nums; white-space: nowrap; }
.tlc-day small { font-size: 8px; font-weight: 600; color: var(--muted); }
.tl-chip .tlc-sub { font-size: 8.5px; color: var(--muted); white-space: nowrap; }
.tl-chip.has-live { border-color: rgba(239, 121, 108, 0.28); }
.tl-chip.is-today .tlc-week { color: var(--accent); }
.tl-chip.on {
  border-color: rgba(201, 65, 11, 0.65);
  background: linear-gradient(165deg, rgba(201, 65, 11, 0.22), #221e1a 78%);
  box-shadow: none;
}
.tl-chip.on .tlc-week { color: var(--accent); }
.tl-chip.on .tlc-day { color: #fef0eb; }
.tl-chip.on .tlc-day small, .tl-chip.on .tlc-sub { color: #e4aa94; }
.tl-chip.has-live.on {
  border-color: rgba(240, 136, 125, 0.7);
  background: linear-gradient(165deg, rgba(239, 121, 108, 0.2), #1d1b19 78%);
  box-shadow: 0 6px 16px rgba(239, 121, 108, 0.14);
}
.tl-chip.has-live.on .tlc-week, .tl-chip.has-live.on .tlc-sub { color: #f5aca4; }
.tl-chip.has-live.on .tlc-day { color: #fef4f2; }

.tl-panel {
  margin-top: 2px;
  padding: 11px;
  border-radius: 14px;
  background: linear-gradient(165deg, rgba(42, 38, 34, 0.72), rgba(24, 22, 20, 0.72));
  border: 1px solid var(--line);
}
.tld-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; padding: 0 1px; }
.tld-date { display: flex; align-items: center; gap: 6px; min-width: 0; white-space: nowrap; }
.tld-node { position: relative; display: inline-flex; align-items: center; justify-content: center; width: 11px; height: 11px; flex: 0 0 auto; border-radius: 50%; border: 2px solid rgba(201, 65, 11, 0.6); background: #161311; }
.tld-node.today { border-color: var(--accent); box-shadow: none; }
.tld-node.live { border-color: var(--red); }
.tld-node i { width: 5px; height: 5px; border-radius: 50%; background: var(--red); animation: tlPulse 1.3s ease-in-out infinite; }
@keyframes tlPulse { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.35; transform: scale(0.7); } }
.tld-date b { font-size: 14px; font-weight: 800; color: var(--text); font-variant-numeric: tabular-nums; }
.tld-date b small { margin-right: 2px; font-size: 9.5px; font-weight: 600; color: var(--muted); }
.tld-rel { padding: 1px 6px; border-radius: 5px; font-size: 9px; font-weight: 700; color: var(--text-2); background: rgba(255, 255, 255, 0.06); }
.tld-rel.today { background: rgba(201, 65, 11, 0.15); color: var(--accent); }
.tld-rel.tomorrow { background: rgba(128, 163, 192, 0.14); color: #a7c0d4; }
.tld-live { display: inline-flex; align-items: center; gap: 4px; padding: 1px 6px; border-radius: 5px; background: rgba(239, 121, 108, 0.14); color: #f3a097; font-size: 9px; font-weight: 700; }
.tld-live i { width: 5px; height: 5px; border-radius: 50%; background: var(--red); animation: tlPulse 1.3s ease-in-out infinite; }
.tld-count { font-size: 10px; color: var(--muted); white-space: nowrap; }
.tl-cards :deep(.match-card.compact) { margin-bottom: 8px; }
.tl-cards :deep(.match-card.compact:last-child) { margin-bottom: 0; }
</style>
