<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import TrendChart from '../../components/TrendChart.vue'
import { assetUrl, getMaps, getMvpRanking, getOverview, getRankings, getRegionDist, getTrends } from '../../api/request'
import { formatMoney } from '../../utils/ui'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const overview = ref({})
const trends = ref({ categories: [], match_count: [], team1_win: [], team2_win: [] })
const rankings = ref([])
const mvp = ref([])
const maps = ref([])
const regionDist = ref({ teams: [], matches: [] })
const trendMode = ref('matches')
const updatedAt = ref('')

const REGION_COLORS = { EU: '#c9410b', AM: '#d9ad62', AS: '#dec5a7', ALL: '#7c90a0' }
const REGION_NAMES = { EU: '欧洲', AM: '美洲', AS: '亚洲', ALL: '全球' }

const maxRankPoints = computed(() => Math.max(1, ...rankings.value.map((team) => Number(team.ranking_points) || 0)))
const maxMapCount = computed(() => Math.max(1, ...maps.value.map((item) => Number(item.match_count) || 0)))
const maxRegionCount = computed(() => Math.max(1, ...(regionDist.value.matches || []).map((item) => Number(item.count) || 0)))
const totalRegionMatches = computed(() => (regionDist.value.matches || []).reduce((sum, item) => sum + Number(item.count || 0), 0))
const maxMvp = computed(() => Math.max(1, ...mvp.value.map((item) => Number(item.mvp_count) || 0)))

const regionRows = computed(() => {
  const teamsMap = {}
  for (const item of regionDist.value.teams || []) teamsMap[item.region] = Number(item.count) || 0
  return (regionDist.value.matches || [])
    .filter((item) => Number(item.count) > 0)
    .map((item) => ({
      ...item,
      teams: teamsMap[item.region] || 0,
      color: REGION_COLORS[item.region] || '#c9410b',
      name: item.label || REGION_NAMES[item.region] || item.region,
    }))
})

const trendValues = computed(() => (trendMode.value === 'win' ? trends.value.team1_win : trends.value.match_count))
const trendSecondary = computed(() => (trendMode.value === 'win' ? trends.value.team2_win : []))

function rankClass(rank) {
  return rank === 1 ? 'gold' : rank === 2 ? 'silver' : rank === 3 ? 'bronze' : ''
}

function barWidth(value, max) {
  return `${Math.max(6, Math.round((Number(value) / Number(max || 1)) * 100))}%`
}

function scrollToId(id) {
  const el = document.getElementById(id)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

async function load(isRefresh = false) {
  if (isRefresh) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    const [summary, trendData, rankData, mvpData, mapData, regionData] = await Promise.all([
      getOverview(),
      getTrends(),
      getRankings({ page: 1, size: 8 }),
      getMvpRanking({ page: 1, size: 6 }),
      getMaps(),
      getRegionDist(),
    ])
    overview.value = summary || {}
    trends.value = trendData || { categories: [], match_count: [], team1_win: [], team2_win: [] }
    rankings.value = rankData?.list || []
    mvp.value = mvpData?.list || []
    maps.value = (mapData?.items || []).slice().sort((a, b) => Number(b.match_count) - Number(a.match_count))
    regionDist.value = regionData || { teams: [], matches: [] }
    const now = new Date()
    updatedAt.value = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
    if (props.query.focus === 'mvp') {
      setTimeout(() => scrollToId('mvp-section'), 120)
    }
  } catch (err) {
    error.value = err?.message || '数据加载失败'
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(() => load())
</script>

<template>
  <view class="page data-page">
    <header class="page-head">
      <div class="page-head-text">
        <h1>数据总览</h1>
        <p>2025–2026 赛季 · 离线数仓 + 实时指标</p>
      </div>
      <div class="page-head-extra">
        <button class="icon-btn" type="button" aria-label="刷新" @click="load(true)">
          <AppIcon name="refresh" :size="18" :class="{ spinning: refreshing }" />
        </button>
      </div>
    </header>

    <template v-if="loading">
      <view class="skeleton data-hero-skeleton"></view>
      <view class="skeleton data-card-skeleton"></view>
      <view class="skeleton data-card-skeleton"></view>
    </template>
    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load()">重新加载</button>
    </view>

    <template v-else>
      <!-- 数据全景 -->
      <view class="overview-card">
        <div class="ov-glow"></div>
        <div class="ov-head">
          <span class="ov-label">赛季数据全景</span>
          <span class="live-pill"><i></i> 数据更新于 {{ updatedAt }}</span>
        </div>
        <div class="ov-main">
          <div class="ov-stat">
            <b>{{ overview.match_count ?? 0 }}</b>
            <span>总比赛</span>
          </div>
          <div class="ov-divider"></div>
          <div class="ov-stat">
            <b>{{ overview.team_count ?? 0 }}</b>
            <span>战队</span>
          </div>
          <div class="ov-divider"></div>
          <div class="ov-stat">
            <b>{{ overview.player_count ?? 0 }}</b>
            <span>选手</span>
          </div>
        </div>
        <div class="ov-grid">
          <div class="ov-mini"><span>赛事</span><b>{{ overview.event_count ?? 0 }}</b></div>
          <div class="ov-mini"><span>直播中</span><b class="red">{{ overview.live_match_count ?? 0 }}</b></div>
          <div class="ov-mini"><span>未开始</span><b class="blue">{{ overview.upcoming_match_count ?? 0 }}</b></div>
          <div class="ov-mini"><span>总奖金</span><b>{{ formatMoney(overview.total_prize_pool) }}</b></div>
        </div>
      </view>

      <div class="chips quick-nav">
        <button class="nav-chip" type="button" @click="scrollToId('rank-section')"><AppIcon name="shield" :size="13" /> 战队榜</button>
        <button class="nav-chip" type="button" @click="scrollToId('mvp-section')"><AppIcon name="star" :size="13" /> 选手榜</button>
        <button class="nav-chip" type="button" @click="scrollToId('map-section')"><AppIcon name="map" :size="13" /> 地图分布</button>
        <button class="nav-chip" type="button" @click="scrollToId('region-section')"><AppIcon name="globe" :size="13" /> 赛区分布</button>
      </div>

      <!-- 月度趋势 -->
      <view class="card trend-card">
        <div class="row-between">
          <div>
            <div class="card-title">月度比赛趋势</div>
            <div class="card-sub">按月份聚合的场次与胜负分布</div>
          </div>
          <div class="segmented trend-seg">
            <button type="button" :class="{ on: trendMode === 'matches' }" @click="trendMode = 'matches'">场次</button>
            <button type="button" :class="{ on: trendMode === 'win' }" @click="trendMode = 'win'">胜负</button>
          </div>
        </div>
        <TrendChart
          :categories="trends.categories"
          :values="trendValues"
          :secondary="trendSecondary"
          :mode="trendMode"
          :height="160"
        />
        <div class="chart-legend">
          <template v-if="trendMode === 'matches'">
            <span><i class="legend-dot cyan"></i> 月比赛场次（2025-01 至 2026-12）</span>
          </template>
          <template v-else>
            <span><i class="legend-dot cyan"></i> 积分较高方获胜场次</span>
            <span><i class="legend-dot amber"></i> 另一方获胜场次</span>
          </template>
        </div>
      </view>

      <!-- 战队积分榜 -->
      <div id="rank-section" class="section-head">
        <div>
          <h3 class="section-title">战队积分榜</h3>
          <div class="section-sub">{{ overview.team_count ?? 36 }} 支战队 · 按赛季积分排序</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/teams/teams')">
          完整排行 <AppIcon name="chevron-right" :size="13" />
        </button>
      </div>
      <view class="card list-card">
        <div v-for="team in rankings" :key="team.id" class="rank-row" @click="nav(`/pages/team/team?id=${team.id}`)">
          <span class="rank-no" :class="rankClass(team.rank)">{{ team.rank }}</span>
          <TeamLogo :name="team.short_name || team.name" :size="34" />
          <div class="grow">
            <div class="row-between">
              <b class="rank-name">{{ team.name }}</b>
              <span class="rank-pts">{{ team.ranking_points }}<small>分</small></span>
            </div>
            <div class="rank-sub">
              <span>{{ team.region_label || team.region }} · {{ team.country }}</span>
            </div>
            <div class="rank-bar"><i :style="{ width: barWidth(team.ranking_points, maxRankPoints) }"></i></div>
          </div>
        </div>
      </view>

      <!-- 选手 MVP 榜 -->
      <div id="mvp-section" class="section-head">
        <div>
          <h3 class="section-title">选手 MVP 榜</h3>
          <div class="section-sub">个人荣誉与 Rating 综合排名</div>
        </div>
        <span class="section-note">{{ overview.player_count ?? 164 }} 名选手</span>
      </div>
      <view class="card list-card">
        <div v-for="player in mvp" :key="player.id" class="mvp-row" @click="nav(`/pages/player/player?id=${player.id}`)">
          <span class="mvp-rank" :class="rankClass(player.rank)">{{ player.rank }}</span>
          <img class="mvp-avatar" :src="assetUrl(player.avatar_url)" :alt="player.nickname" loading="lazy" />
          <div class="grow">
            <b class="mvp-name">{{ player.nickname }}</b>
            <div class="mvp-team">{{ player.team_short_name || player.team_name }} · {{ player.country }}</div>
            <div class="mvp-bar"><i :style="{ width: barWidth(player.mvp_count, maxMvp) }"></i></div>
          </div>
          <div class="mvp-right">
            <span class="mvp-count">{{ player.mvp_count }}<small>MVP</small></span>
            <span class="rating-pill">{{ Number(player.rating || 0).toFixed(2) }}</span>
          </div>
        </div>
      </view>

      <!-- 地图分布 -->
      <div id="map-section" class="section-head">
        <div>
          <h3 class="section-title">地图出场分布</h3>
          <div class="section-sub">8 张现役地图 · 按场次排序</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/maps/maps')">
          地图图库 <AppIcon name="chevron-right" :size="13" />
        </button>
      </div>
      <view class="card list-card">
        <div v-for="item in maps" :key="item.slug" class="map-row" @click="nav(`/pages/maps/maps?map=${item.slug}`)">
          <img :src="assetUrl(item.icon)" :alt="item.label" />
          <div class="grow">
            <div class="row-between">
              <b>{{ item.label }} <small>{{ item.name_cn }}</small></b>
              <span class="map-num">{{ item.match_count }} 场</span>
            </div>
            <div class="map-row-bar"><i :style="{ width: barWidth(item.match_count, maxMapCount), background: item.accent || 'var(--accent)' }"></i></div>
          </div>
        </div>
      </view>

      <!-- 赛区分布 -->
      <div id="region-section" class="section-head">
        <div>
          <h3 class="section-title">赛区分布</h3>
          <div class="section-sub">比赛场次与战队数量对比</div>
        </div>
      </div>
      <view class="card region-card">
        <div class="region-stack">
          <i
            v-for="row in regionRows"
            :key="row.region"
            :style="{ width: `${(row.count / (totalRegionMatches || 1)) * 100}%`, background: row.color }"
          ></i>
        </div>
        <div v-for="row in regionRows" :key="row.region" class="region-row">
          <span class="region-dot" :style="{ background: row.color }"></span>
          <b>{{ row.name }}</b>
          <span class="muted region-teams">{{ row.teams }} 支战队</span>
          <div class="region-bar"><i :style="{ width: barWidth(row.count, maxRegionCount), background: row.color }"></i></div>
          <span class="region-count">{{ row.count }} 场</span>
        </div>
      </view>

      <!-- AI 推荐 -->
      <div class="ai-card" @click="nav('/pages/recommend/recommend')">
        <div class="ai-icon"><AppIcon name="sparkles" :size="22" /></div>
        <div class="grow">
          <b>AI 智能选赛</b>
          <p>结合赛区偏好与关注战队，为你推荐最值得看的比赛</p>
        </div>
        <AppIcon name="arrow-right" :size="18" />
      </div>

      <div class="data-foot">
        <span>数据来源：Hive ADS 指标表 / MySQL 导出表</span>
        <span>刷新时间 {{ updatedAt }} · 下拉或点击右上角刷新</span>
      </div>
    </template>
  </view>
</template>

<style scoped>
.data-page { padding-top: env(safe-area-inset-top); }
.data-page .page-head { margin-bottom: 10px; }
.spinning { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.overview-card {
  position: relative;
  padding: 16px;
  border-radius: 14px;
  background: linear-gradient(140deg, #322d28 0%, #2b2622 46%, #25211e 100%);
  border: 1px solid rgba(224, 154, 126, 0.16);
  overflow: hidden;
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.32);
}
.ov-glow { position: absolute; right: -40px; top: -60px; width: 180px; height: 180px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.28), transparent 68%); pointer-events: none; }
.ov-head { position: relative; display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.ov-label { font-size: 11px; font-weight: 700; letter-spacing: 0.08em; color: rgba(255, 255, 255, 0.65); }
.live-pill { display: inline-flex; align-items: center; gap: 4px; font-size: 9.5px; color: #ebb5a0; padding: 3px 8px; border-radius: 5px; background: rgba(201, 65, 11, 0.13); }
.live-pill i { width: 5px; height: 5px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 6px var(--accent); }
.ov-main { position: relative; display: flex; align-items: center; justify-content: space-between; }
.ov-stat { flex: 1; text-align: center; }
.ov-stat b { display: block; font-size: 28px; line-height: 1.1; font-weight: 800; letter-spacing: -0.02em; color: #ffffff; font-variant-numeric: tabular-nums; }
.ov-stat span { display: block; margin-top: 4px; font-size: 10px; color: rgba(255, 255, 255, 0.58); }
.ov-divider { width: 1px; height: 30px; background: rgba(255, 255, 255, 0.12); }
.ov-grid { position: relative; display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin-top: 14px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.1); }
.ov-mini { display: flex; flex-direction: column; gap: 2px; }
.ov-mini span { font-size: 9.5px; color: rgba(255, 255, 255, 0.5); }
.ov-mini b { font-size: 13px; font-weight: 700; color: #f9eeea; }
.ov-mini b.red { color: #f4a197; }
.ov-mini b.blue { color: #b3c8da; }

.quick-nav { gap: 7px; margin: 11px 0 2px; }
.nav-chip { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 4px; padding: 7px 11px; border-radius: 5px; font-size: 11px; color: var(--text-2); background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.055); }
.nav-chip:active { color: var(--accent); border-color: rgba(201, 65, 11, 0.3); }

.card-title { font-size: 14px; font-weight: 750; }
.card-sub { margin-top: 2px; font-size: 10.5px; color: var(--muted); }

.trend-card { margin-top: 14px; padding: 14px 12px 10px; }
.trend-seg { width: 112px; padding: 3px; border-radius: 10px; }
.trend-seg button { height: 26px; font-size: 11px; border-radius: 7px; }
.chart-legend { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 4px 4px 2px; font-size: 9.5px; color: var(--muted); }
.chart-legend span { display: inline-flex; align-items: center; gap: 4px; }
.legend-dot { width: 6px; height: 6px; border-radius: 2px; }
.legend-dot.cyan { background: var(--accent); }
.legend-dot.amber { background: var(--amber); }

.section-note { font-size: 10.5px; color: var(--muted); padding-top: 4px; }
.list-card { padding: 4px 13px; }
.rank-row { display: flex; align-items: center; gap: 9px; padding: 10px 0; cursor: pointer; }
.rank-row + .rank-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.rank-row:active { opacity: 0.75; }
.rank-no { width: 20px; flex: 0 0 auto; text-align: center; font-size: 13px; font-weight: 800; font-style: italic; color: var(--muted); }
.rank-no.gold { color: #deb266; }
.rank-no.silver { color: #d4dbe0; }
.rank-no.bronze { color: #c6aa79; }
.rank-name { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-pts { flex: 0 0 auto; font-size: 13.5px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }
.rank-pts small { margin-left: 2px; font-size: 9px; font-weight: 500; color: var(--muted); }
.rank-sub { margin-top: 1px; font-size: 10px; color: var(--muted); }
.rank-bar { height: 3px; margin-top: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.rank-bar i { display: block; height: 100%; border-radius: 5px; background: #933915; }

.mvp-row { display: flex; align-items: center; gap: 9px; padding: 10px 0; cursor: pointer; }
.mvp-row + .mvp-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.mvp-rank { width: 18px; flex: 0 0 auto; text-align: center; font-size: 12px; font-weight: 800; font-style: italic; color: var(--muted); }
.mvp-rank.gold { color: #deb266; }
.mvp-rank.silver { color: #d4dbe0; }
.mvp-rank.bronze { color: #c6aa79; }
.mvp-avatar { width: 38px; height: 38px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: linear-gradient(140deg, #3a332d, #26221e); border: 1px solid rgba(255, 255, 255, 0.1); }
.mvp-name { display: block; font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mvp-team { margin-top: 1px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mvp-bar { height: 3px; margin-top: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.mvp-bar i { display: block; height: 100%; border-radius: 5px; background: #7b5f2e; }
.mvp-right { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 4px; }
.mvp-count { font-size: 13px; font-weight: 800; color: var(--amber); font-variant-numeric: tabular-nums; }
.mvp-count small { margin-left: 2px; font-size: 9px; font-weight: 600; color: var(--muted); }
.rating-pill { padding: 2px 6px; border-radius: 6px; background: rgba(201, 65, 11, 0.13); color: var(--accent); font-size: 10px; font-weight: 750; }

.map-row { display: flex; align-items: center; gap: 10px; padding: 9px 0; cursor: pointer; }
.map-row + .map-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.map-row img { width: 34px; height: 34px; flex: 0 0 auto; object-fit: contain; border-radius: 9px; background: #181614; padding: 3px; border: 1px solid rgba(255, 255, 255, 0.06); }
.map-row b { font-size: 12.5px; font-weight: 700; }
.map-row b small { margin-left: 4px; font-size: 10px; font-weight: 400; color: var(--muted); }
.map-num { font-size: 11px; color: var(--text-2); font-variant-numeric: tabular-nums; }
.map-row-bar { height: 4px; margin-top: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.map-row-bar i { display: block; height: 100%; border-radius: 5px; opacity: 0.85; }

.region-card { padding: 14px 13px 10px; }
.region-stack { display: flex; height: 8px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.07); margin-bottom: 12px; }
.region-stack i { display: block; height: 100%; }
.region-row { display: flex; align-items: center; gap: 7px; padding: 6px 0; font-size: 11.5px; }
.region-dot { width: 7px; height: 7px; border-radius: 50%; flex: 0 0 auto; }
.region-row b { width: 30px; flex: 0 0 auto; font-weight: 650; }
.region-teams { width: 66px; flex: 0 0 auto; font-size: 10px; }
.region-bar { flex: 1; height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.region-bar i { display: block; height: 100%; border-radius: 5px; opacity: 0.9; }
.region-count { width: 40px; flex: 0 0 auto; text-align: right; font-size: 10.5px; color: var(--text-2); font-variant-numeric: tabular-nums; }

.ai-card {
  display: flex;
  align-items: center;
  gap: 11px;
  margin-top: 16px;
  padding: 14px;
  border-radius: 14px;
  background: linear-gradient(120deg, rgba(134, 168, 196, 0.28), rgba(201, 65, 11, 0.16) 55%, rgba(222, 197, 167, 0.2)), #201d1a;
  border: 1px solid rgba(178, 199, 217, 0.25);
  color: #eaf0f4;
  cursor: pointer;
}
.ai-icon { width: 42px; height: 42px; flex: 0 0 auto; display: flex; align-items: center; justify-content: center; border-radius: 14px; color: #ffffff; background: #a7bfd3; box-shadow: 0 8px 18px rgba(167, 191, 211, 0.32); }
.ai-card b { display: block; font-size: 13.5px; font-weight: 750; color: #ffffff; }
.ai-card p { margin: 3px 0 0; font-size: 10.5px; line-height: 1.45; color: #b0bcc5; }

.data-foot { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 20px 0 4px; font-size: 9.5px; color: #5c7080; text-align: center; }
.data-hero-skeleton { height: 172px; border-radius: 14px; }
.data-card-skeleton { height: 220px; margin-top: 14px; border-radius: 14px; }
</style>
