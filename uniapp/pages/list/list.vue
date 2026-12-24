<script setup>
import { computed, inject, nextTick, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import MatchCard from '../../components/MatchCard.vue'
import { asMatch, assetUrl, getMatches, searchAll } from '../../api/request'
import { formatDateRange, readJson, writeJson } from '../../utils/ui'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const keyword = ref(props.query.keyword || props.query.q || '')
const inputEl = ref(null)
const status = ref(keyword.value ? 'loading' : 'idle')
const message = ref('')
const teams = ref([])
const players = ref([])
const events = ref([])
const matches = ref([])
const history = ref(readJson('csgo_search_history', []) || [])

const HOT_WORDS = ['ZywOo', 'Vitality', 'NaVi', 'Anubis', 'donk', 'Spirit', 'MOUZ', 'IEM Rio']

const hasResult = computed(() => teams.value.length || players.value.length || events.value.length || matches.value.length)
const resultCount = computed(() => teams.value.length + players.value.length + events.value.length + matches.value.length)

async function search(text) {
  const q = String(text ?? keyword.value).trim()
  keyword.value = q
  if (!q) {
    status.value = 'idle'
    return
  }
  status.value = 'loading'
  message.value = ''
  history.value = [q, ...history.value.filter((item) => item !== q)].slice(0, 8)
  writeJson('csgo_search_history', history.value)
  try {
    const [data, matchPage] = await Promise.all([
      searchAll(q),
      getMatches({ page: 1, size: 100 }).catch(() => ({ list: [] })),
    ])
    teams.value = data?.teams || []
    players.value = data?.players || []
    events.value = data?.events || []
    const needle = q.toLowerCase()
    matches.value = (matchPage?.list || [])
      .map(asMatch)
      .filter((row) => `${row.event_name} ${row.team1_name} ${row.team2_name} ${row.map_name}`.toLowerCase().includes(needle))
      .slice(0, 5)
    status.value = hasResult.value ? 'ok' : 'empty'
  } catch (err) {
    message.value = err?.message || '搜索失败'
    status.value = 'error'
  }
}

function clearKeyword() {
  keyword.value = ''
  status.value = 'idle'
  message.value = ''
  clearResults()
  nextTick(() => inputEl.value?.focus?.())
}

function clearResults() {
  teams.value = []
  players.value = []
  events.value = []
  matches.value = []
}

function clearHistory() {
  history.value = []
  localStorage.removeItem('csgo_search_history')
}

function pickWord(word) {
  keyword.value = word
  search(word)
}

function openEvent(event) {
  nav(`/pages/matches/matches?event_id=${event.id}&event_name=${encodeURIComponent(event.name)}`)
}

onMounted(() => {
  if (keyword.value) search(keyword.value)
  if (props.query.focus || !keyword.value) {
    nextTick(() => inputEl.value?.focus?.())
  }
})
</script>

<template>
  <view class="page inner search-page">
    <PageHeader title="搜索" subtitle="战队、选手、赛事与比赛" />

    <div class="search-row">
      <div class="search-box">
        <AppIcon name="search" :size="17" />
        <input
          ref="inputEl"
          v-model="keyword"
          class="search-input"
          placeholder="搜索战队、选手、赛事或地图"
          confirm-type="search"
          @keyup.enter="search()"
        />
        <button v-if="keyword" class="search-clear" type="button" aria-label="清空" @click="clearKeyword">
          <AppIcon name="close" :size="13" />
        </button>
      </div>
      <button class="btn primary search-btn" type="button" @click="search()">搜索</button>
    </div>

    <!-- 搜索首页 -->
    <template v-if="status === 'idle'">
      <template v-if="history.length">
        <div class="section-head">
          <h3 class="section-title">最近搜索</h3>
          <button class="section-more" type="button" @click="clearHistory"><AppIcon name="trash" :size="13" /> 清空</button>
        </div>
        <div class="chips wrap">
          <button v-for="item in history" :key="item" class="chip" type="button" @click="pickWord(item)">{{ item }}</button>
        </div>
      </template>

      <div class="section-head">
        <h3 class="section-title">热门搜索</h3>
      </div>
      <div class="chips wrap">
        <button v-for="word in HOT_WORDS" :key="word" class="chip hot-chip" type="button" @click="pickWord(word)">
          <AppIcon name="fire" :size="11" /> {{ word }}
        </button>
      </div>

      <div class="quick-grid">
        <button type="button" class="quick-link" @click="nav('/pages/teams/teams')">
          <span class="ql-ic cyan"><AppIcon name="shield" :size="19" /></span>
          <b>战队排行</b>
          <small>36 支战队积分榜</small>
        </button>
        <button type="button" class="quick-link" @click="nav('/pages/maps/maps')">
          <span class="ql-ic amber"><AppIcon name="map" :size="19" /></span>
          <b>地图图池</b>
          <small>8 张现役地图雷达</small>
        </button>
        <button type="button" class="quick-link" @click="nav('/pages/data/data')">
          <span class="ql-ic purple"><AppIcon name="chart" :size="19" /></span>
          <b>数据总览</b>
          <small>趋势 · 榜单 · 赛区</small>
        </button>
        <button type="button" class="quick-link" @click="nav('/pages/recommend/recommend')">
          <span class="ql-ic blue"><AppIcon name="sparkles" :size="19" /></span>
          <b>AI 推荐</b>
          <small>智能挑选比赛</small>
        </button>
      </div>
    </template>

    <template v-else-if="status === 'loading'">
      <view class="skeleton search-skeleton"></view>
      <view class="skeleton search-skeleton"></view>
      <view class="skeleton search-skeleton"></view>
    </template>

    <view v-else-if="status === 'error'" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ message }}</view>
      <button class="btn primary small" type="button" @click="search(keyword)">重试</button>
    </view>

    <template v-else-if="status === 'ok'">
      <div class="result-summary">找到 {{ resultCount }} 条与「{{ keyword }}」相关的结果</div>

      <template v-if="teams.length">
        <div class="section-head">
          <h3 class="section-title">战队</h3>
          <span class="result-count">{{ teams.length }}</span>
        </div>
        <view class="result-card">
          <button v-for="team in teams" :key="team.id" class="result-row" type="button" @click="nav(`/pages/team/team?id=${team.id}`)">
            <TeamLogo :name="team.short_name || team.name" :size="38" />
            <span class="grow">
              <b>{{ team.name }}</b>
              <small>{{ team.region_label || team.region }} · {{ team.country || '—' }} · 积分 {{ team.ranking_points }}</small>
            </span>
            <AppIcon name="chevron-right" :size="15" />
          </button>
        </view>
      </template>

      <template v-if="players.length">
        <div class="section-head">
          <h3 class="section-title">选手</h3>
          <span class="result-count">{{ players.length }}</span>
        </div>
        <view class="result-card">
          <button v-for="player in players" :key="player.id" class="result-row" type="button" @click="nav(`/pages/player/player?id=${player.id}`)">
            <img class="res-avatar" :src="assetUrl(player.avatar_url)" :alt="player.nickname" loading="lazy" />
            <span class="grow">
              <b>{{ player.nickname }} <i class="res-role">{{ player.role_label || player.role }}</i></b>
              <small>{{ player.real_name || '—' }} · {{ player.team_name || '自由人' }}</small>
            </span>
            <span class="res-rating">{{ Number(player.rating || 0).toFixed(2) }}</span>
            <AppIcon name="chevron-right" :size="15" />
          </button>
        </view>
      </template>

      <template v-if="events.length">
        <div class="section-head">
          <h3 class="section-title">赛事</h3>
          <span class="result-count">{{ events.length }}</span>
        </div>
        <view class="result-card">
          <button v-for="event in events" :key="event.id" class="result-row event-row" type="button" @click="openEvent(event)">
            <span class="ev-badge" :class="event.status">{{ event.tier || 'A' }}</span>
            <span class="grow">
              <b>{{ event.name }}</b>
              <small>{{ formatDateRange(event.start_date, event.end_date) }} · {{ event.location || '待定' }} · {{ event.match_count || 0 }} 场</small>
            </span>
            <AppIcon name="chevron-right" :size="15" />
          </button>
        </view>
      </template>

      <template v-if="matches.length">
        <div class="section-head">
          <h3 class="section-title">相关比赛</h3>
          <span class="result-count">{{ matches.length }}</span>
        </div>
        <MatchCard v-for="item in matches" :key="item.id" :match="item" compact />
      </template>
    </template>

    <view v-else-if="status === 'empty'" class="state">
      <AppIcon name="search" :size="26" />
      <view style="margin-top: 8px">没有找到与「{{ keyword }}」相关的内容</view>
      <div class="chips wrap empty-hot">
        <button v-for="word in HOT_WORDS.slice(0, 5)" :key="word" class="chip" type="button" @click="pickWord(word)">{{ word }}</button>
      </div>
    </view>
  </view>
</template>

<style scoped>
.search-page { padding-top: env(safe-area-inset-top); }
.search-page .page-head { margin-bottom: 10px; }
.search-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.search-box { flex: 1; display: flex; align-items: center; gap: 7px; height: 42px; padding: 0 12px; border-radius: 13px; background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.08); color: var(--muted); }
.search-input { flex: 1; min-width: 0; border: 0; background: transparent; font-size: 13px; color: var(--text); height: 100%; }
.search-input::placeholder { color: #5c7080; }
.search-clear { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; background: rgba(255, 255, 255, 0.12); color: var(--text-2); flex: 0 0 auto; }
.search-btn { flex: 0 0 auto; min-height: 42px; padding: 0 14px; }
.hot-chip { display: inline-flex; align-items: center; gap: 3px; }
.quick-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 20px; }
.quick-link { display: flex; flex-direction: column; align-items: flex-start; gap: 3px; padding: 12px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; }
.quick-link:active { transform: scale(0.97); }
.ql-ic { width: 34px; height: 34px; display: inline-flex; align-items: center; justify-content: center; border-radius: 11px; margin-bottom: 5px; color: #110f0d; }
.ql-ic.cyan { background: #e97141; }
.ql-ic.amber { background: #e6c284; }
.ql-ic.purple { background: #e9d9c6; color: #ffffff; }
.ql-ic.blue { background: #a2bcd1; color: #ffffff; }
.quick-link b { font-size: 13px; font-weight: 700; }
.quick-link small { font-size: 10px; color: var(--muted); }

.result-summary { padding: 6px 2px 2px; font-size: 11px; color: var(--muted); }
.result-count { font-size: 10.5px; color: var(--muted); padding-top: 4px; }
.result-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); }
.result-row { display: flex; align-items: center; gap: 9px; width: 100%; padding: 10px 0; text-align: left; }
.result-row + .result-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.result-row:active { opacity: 0.75; }
.result-row b { display: block; font-size: 12.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.result-row small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.result-row > .app-icon { flex: 0 0 auto; color: #5c7080; }
.res-avatar { width: 40px; height: 40px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: #1a1715; border: 1px solid rgba(255, 255, 255, 0.1); }
.res-role { margin-left: 4px; padding: 1px 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); color: var(--muted); font-size: 9px; font-style: normal; font-weight: 500; }
.res-rating { flex: 0 0 auto; font-size: 12px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }
.ev-badge { width: 38px; height: 38px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 12px; background: rgba(217, 173, 98, 0.13); color: var(--amber); font-size: 13px; font-weight: 850; }
.ev-badge.ongoing { background: rgba(239, 121, 108, 0.14); color: #f4a197; }
.ev-badge.upcoming { background: rgba(128, 163, 192, 0.13); color: #a7c0d4; }
.empty-hot { justify-content: center; margin-top: 10px; }
.search-skeleton { height: 66px; margin-top: 12px; border-radius: 14px; }
</style>
