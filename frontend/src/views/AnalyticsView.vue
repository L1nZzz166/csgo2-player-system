<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import RegionTabs from '@/components/RegionTabs.vue'
import ChartBox from '@/components/ChartBox.vue'
import MapPool from '@/components/MapPool.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useRegionStore } from '@/stores/region'
import { fetchMapDist, fetchRealtime, fetchRegionDist, fetchTeamRanking, fetchTrends } from '@/api/stats'
import { gaugeOption, mapBarOption, pieOption, rankBarOption, realtimeLineOption, trendOption } from '@/utils/charts'
import { regionLabel } from '@/utils/format'

const regionStore = useRegionStore()
const region = computed({
  get: () => regionStore.region,
  set: (value) => regionStore.setRegion(value),
})

const trend = ref(emptyBox())
const dist = ref(emptyBox())
const maps = ref(emptyBox())
const ranks = ref(emptyBox())
const live = ref({ loading: true, error: '', live: 0, viewers: null, series: [], updated: '' })
const trail = ref([])
let seq = 0
let liveSeq = 0
let timer = 0

function emptyBox() {
  return { loading: true, error: '', rows: [] }
}

const regionText = computed(() => (region.value === 'All' ? '全部地区' : regionLabel(region.value)))
const trendOpt = computed(() => (trend.value.rows.length ? trendOption(trend.value.rows) : null))
const distOpt = computed(() => (dist.value.rows.length ? pieOption(dist.value.rows, region.value) : null))
const mapOpt = computed(() => (maps.value.rows.length ? mapBarOption(maps.value.rows) : null))
const rankOpt = computed(() => {
  const rows = ranks.value.rows.slice(0, 10).map((item) => ({
    name: item.name,
    points: item.points ?? item.rating ?? 0,
  }))
  return rows.length ? rankBarOption(rows) : null
})
const liveOpt = computed(() => (live.value.series.length ? realtimeLineOption(live.value.series) : null))
const gaugeOpt = computed(() => gaugeOption(live.value.live || 0))

const cards = computed(() => [
  { key: 'trend', title: '月度比赛趋势', sub: regionText.value, state: trend.value, option: trendOpt.value, retry: loadMain },
  { key: 'dist', title: '地区分布', sub: '点击扇区联动', state: dist.value, option: distOpt.value, retry: loadMain, onClick: onPie },
  { key: 'map', title: '地图使用分布', sub: regionText.value, state: maps.value, option: mapOpt.value, retry: loadMain },
  { key: 'rank', title: '战队积分 Top10', sub: regionText.value, state: ranks.value, option: rankOpt.value, retry: loadMain },
  {
    key: 'live',
    title: '实时比赛监控',
    sub: `每 30 秒刷新${live.value.updated ? ` · ${live.value.updated}` : ''}`,
    state: { loading: live.value.loading, error: live.value.error },
    option: liveOpt.value,
    retry: () => loadLive(false),
  },
  {
    key: 'gauge',
    title: '进行中场次',
    sub: regionText.value,
    state: { loading: live.value.loading, error: live.value.error },
    option: gaugeOpt.value,
    allowEmpty: true,
    retry: () => loadLive(false),
  },
])

async function loadBox(target, task, token) {
  target.value = { loading: true, error: '', rows: [] }
  try {
    const rows = await task()
    if (token !== seq) return
    target.value = { loading: false, error: '', rows }
  } catch (error) {
    if (token !== seq) return
    target.value = { loading: false, error: error.message || '加载失败', rows: [] }
  }
}

function loadMain() {
  const token = ++seq
  const selected = region.value
  loadBox(trend, () => fetchTrends(selected), token)
  loadBox(dist, () => fetchRegionDist(), token)
  loadBox(maps, () => fetchMapDist(selected), token)
  loadBox(ranks, () => fetchTeamRanking(selected), token)
}

function applyLive(data) {
  let series = data.series || []
  if (series.length < 2) {
    trail.value = [...trail.value, {
      label: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
      live: data.live ?? 0,
      viewers: data.viewers,
    }].slice(-20)
    series = trail.value
  } else {
    trail.value = series
  }
  live.value = {
    loading: false,
    error: '',
    live: data.live ?? series.at(-1)?.live ?? 0,
    viewers: data.viewers,
    series,
    updated: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
  }
}

async function loadLive(silent = false) {
  const token = ++liveSeq
  const selected = region.value
  if (!silent) live.value = { ...live.value, loading: true, error: '' }
  try {
    const data = await fetchRealtime(selected)
    if (token !== liveSeq) return
    applyLive(data)
  } catch (error) {
    if (token !== liveSeq) return
    live.value = { ...live.value, loading: false, error: error.message || '加载失败' }
  }
}

function onPie(params) {
  const code = params?.data?.code
  if (!code) return
  const next = code === 'NA' || code === 'SA' ? 'AM' : code
  if (!['EU', 'AM', 'AS'].includes(next)) return
  region.value = region.value === next ? 'All' : next
}

function masked(card) {
  if (card.state.loading || card.state.error) return true
  if (card.allowEmpty) return false
  return !card.option
}

watch(region, () => {
  trail.value = []
  loadMain()
  loadLive(false)
})

onMounted(() => {
  loadMain()
  loadLive(false)
  timer = window.setInterval(() => loadLive(true), 30000)
})

onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>数据分析</h1>
        <p>切换地区后，趋势、地图分布、积分榜与实时监控会一起更新。点击环图扇区也可筛选。</p>
      </div>
      <RegionTabs v-model="region" />
    </div>
    <div class="chart-grid">
      <article v-for="card in cards" :key="card.key" class="panel">
        <header class="panel-hd">
          <h2>{{ card.title }}</h2>
          <span class="sub-inline">{{ card.sub }}</span>
        </header>
        <div class="chart-wrap">
          <ChartBox :option="card.option" @chart-click="card.onClick && card.onClick($event)" />
          <div v-if="masked(card)" class="chart-mask">
            <StateBlock
              :loading="card.state.loading"
              :error="card.state.error"
              :empty="!card.state.loading && !card.state.error"
              @retry="card.retry"
            />
          </div>
        </div>
      </article>
    </div>
    <section class="panel analytics-maps">
      <header class="panel-hd">
        <h2>地图图池</h2>
        <span class="sub">CS2 官方雷达俯视图 · 点击卡片查看地图详情</span>
      </header>
      <div class="panel-bd">
        <MapPool compact />
      </div>
    </section>
  </div>
</template>

<style scoped>
.chart-grid {
  display: grid;
  grid-template-columns: 1.35fr 0.85fr;
  gap: 12px;
}
.sub-inline { margin-left: auto; color: var(--faint); font-size: 12px; }
.analytics-maps { margin-top: 12px; }
.analytics-maps .sub { margin-left: auto; color: var(--faint); font-size: 12px; }
.chart-wrap { position: relative; min-height: 300px; }
.chart-mask {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  background: #1a1d24;
}
@media (max-width: 960px) {
  .chart-grid { grid-template-columns: 1fr; }
}
</style>
