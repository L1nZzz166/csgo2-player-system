<script setup>
import { computed, inject, onMounted, onUnmounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { assetUrl, getLiveCenter } from '../../api/request'

const nav = inject('nav')

const loading = ref(true)
const error = ref('')
const staleError = ref('')
const data = ref(null)
const paused = ref(false)
const countdown = ref(5)
const refreshing = ref(false)
let timer = 0

const KIND = {
  community: { icon: 'community', tone: 'purple' },
  comment: { icon: 'message', tone: 'blue' },
  match: { icon: 'trophy', tone: 'red' },
  upcoming: { icon: 'clock', tone: 'cyan' },
  result: { icon: 'check', tone: 'gray' },
  pulse: { icon: 'bolt', tone: 'amber' },
}

const live = computed(() => data.value?.live || { count: 0, matches: [], today: {} })
const today = computed(() => live.value.today || {})
const pulse = computed(
  () => data.value?.pulse || { mode: 'idle', points: [], regions: [], maps: [], viewers_total: 0, events_per_sec: 0 }
)
const pipeline = computed(() => data.value?.pipeline || { layers: [], stream_queries: [], run: {}, hosts: [] })
const feed = computed(() => data.value?.feed || [])
const clock = computed(() => data.value?.clock || { date: '', time: '--:--:--', weekday: '' })
const community = computed(() => data.value?.community || {})
const refreshSeconds = computed(() => Math.max(1, Math.round((data.value?.refresh_ms || 5000) / 1000)))
const modeLabel = computed(() => ({ live: '直播热度', warm: '赛前 / 回放热度', idle: '暂无直播' }[pulse.value.mode] || '直播热度'))

const topMaps = computed(() => (pulse.value.maps || []).slice(0, 4))
const maxRegionEvents = computed(() => Math.max(1, ...(pulse.value.regions || []).map((r) => Number(r.events) || 0)))
const maxMapPeak = computed(() => Math.max(1, ...topMaps.value.map((m) => Number(m.peak_viewers) || 0)))

const chart = computed(() => {
  const pts = pulse.value.points || []
  const W = 320
  const H = 96
  const padX = 6
  const top = 10
  const bottom = 16
  if (pts.length < 2) return { line: '', area: '', dot: null, grid: [], first: '', last: '' }
  const values = pts.map((p) => Number(p.viewers) || 0)
  const max = Math.max(...values)
  const min = Math.min(...values)
  const span = Math.max(1, max - min)
  const stepX = (W - padX * 2) / (pts.length - 1)
  const floor = H - bottom
  const coords = pts.map((p, i) => {
    const x = padX + i * stepX
    const ratio = max === min ? 0.55 : ((Number(p.viewers) || 0) - min) / span
    const y = top + (1 - ratio) * (floor - top)
    return { x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10 }
  })
  const line = coords.map((c, i) => `${i ? 'L' : 'M'}${c.x} ${c.y}`).join(' ')
  const lastPoint = coords[coords.length - 1]
  const area = `${line} L${lastPoint.x} ${floor} L${coords[0].x} ${floor} Z`
  return {
    line,
    area,
    dot: lastPoint,
    grid: [top, (top + floor) / 2, floor],
    first: pts[0].t,
    last: pts[pts.length - 1].t,
  }
})

function formatWan(value) {
  const n = Number(value) || 0
  if (n >= 10000) return `${(n / 10000).toFixed(1)}万`
  return String(n)
}

function formatInt(value) {
  return Number(value || 0).toLocaleString('en-US')
}

function kindMeta(kind) {
  return KIND[kind] || { icon: 'dot', tone: 'gray' }
}

function regionWidth(row) {
  return `${Math.max(6, Math.round(((Number(row.events) || 0) / maxRegionEvents.value) * 100))}%`
}

function mapWidth(row) {
  return `${Math.max(6, Math.round(((Number(row.peak_viewers) || 0) / maxMapPeak.value) * 100))}%`
}

async function refresh(silent = false) {
  if (refreshing.value) return
  if (!silent) loading.value = true
  refreshing.value = true
  try {
    data.value = await getLiveCenter()
    error.value = ''
    staleError.value = ''
    countdown.value = refreshSeconds.value
  } catch (err) {
    if (!data.value) error.value = err?.message || '实时数据加载失败'
    else staleError.value = err?.message || '刷新失败，展示上一次数据'
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function togglePause() {
  paused.value = !paused.value
  if (!paused.value) countdown.value = refreshSeconds.value
}

function goDetail(match) {
  if (match?.detail_id != null) nav(`/pages/detail/detail?id=${match.detail_id}`)
}

function openNext(match) {
  if (match?.detail_id != null) nav(`/pages/detail/detail?id=${match.detail_id}`)
}

function openFeed(item) {
  if (item?.to) nav(item.to)
}

function tick() {
  if (paused.value || loading.value || refreshing.value) return
  countdown.value -= 1
  if (countdown.value <= 0) refresh(true)
}

onMounted(() => {
  refresh()
  timer = setInterval(tick, 1000)
})

onUnmounted(() => clearInterval(timer))
</script>

<template>
  <view class="page inner live-page">
    <PageHeader title="实时大屏" subtitle="直播场次 · 实时热度 · 数据链路">
      <template #right>
        <button class="auto-btn" :class="{ off: paused }" type="button" @click="togglePause">
          <span class="auto-dot"></span>{{ paused ? '已暂停' : `${countdown}s 刷新` }}
        </button>
        <button class="icon-btn" type="button" aria-label="立即刷新" :disabled="refreshing" @click="refresh()">
          <AppIcon name="refresh" :size="17" />
        </button>
      </template>
    </PageHeader>

    <!-- 首屏加载 -->
    <template v-if="loading && !data">
      <view class="skeleton hero-skeleton"></view>
      <view class="kpi-grid">
        <view v-for="n in 4" :key="n" class="skeleton kpi-skeleton"></view>
      </view>
      <view class="skeleton block-skeleton"></view>
    </template>

    <view v-else-if="error && !data" class="state error">
      <AppIcon name="info" :size="24" />
      <div style="margin-top: 6px">{{ error }}</div>
      <button class="btn primary small" type="button" @click="refresh()">重新加载</button>
    </view>

    <template v-else-if="data">
      <!-- 实时时钟头部 -->
      <view class="hero-card" :class="{ idle: pulse.mode === 'idle' }">
        <div class="hero-top">
          <div>
            <div class="hero-badge" :class="{ warm: pulse.mode !== 'live' }">
              <span class="pulse-dot"></span>{{ pulse.mode === 'live' ? 'LIVE DATA CENTER' : 'DATA CENTER' }}
            </div>
            <div class="hero-time">{{ clock.time }}</div>
            <div class="hero-date">{{ clock.date }} · {{ clock.weekday }}</div>
          </div>
          <div class="hero-side">
            <small>自动刷新</small>
            <b>{{ paused ? '已暂停' : `每 ${refreshSeconds} 秒` }}</b>
            <small>{{ refreshing ? '同步中…' : modeLabel }}</small>
          </div>
        </div>
        <div class="hero-chips">
          <span><i class="dot red"></i>直播中 {{ live.count }} 场</span>
          <span><i class="dot cyan"></i>今日 {{ today.total ?? 0 }} 场</span>
          <span><i class="dot amber"></i>今日社区 {{ (community.today_posts ?? 0) + (community.today_comments ?? 0) }} 条</span>
        </div>
        <div v-if="staleError" class="stale-tip">
          <AppIcon name="info" :size="11" /> {{ staleError }}
        </div>
      </view>

      <!-- KPI -->
      <view class="kpi-grid">
        <view class="kpi-card">
          <div class="kpi-top">
            <span class="kpi-ic red"><AppIcon name="trophy" :size="14" /></span>
            <small>直播中</small>
          </div>
          <b class="kpi-val">{{ live.count }}<i>场</i></b>
          <small class="kpi-sub">真实 {{ live.real_live_count ?? 0 }} · 演示 {{ live.demo_live_count ?? 0 }}</small>
        </view>
        <view class="kpi-card">
          <div class="kpi-top">
            <span class="kpi-ic cyan"><AppIcon name="calendar" :size="14" /></span>
            <small>今日场次</small>
          </div>
          <b class="kpi-val">{{ today.total ?? 0 }}<i>场</i></b>
          <small class="kpi-sub">已结束 {{ today.finished ?? 0 }} · 待开赛 {{ today.upcoming ?? 0 }}</small>
        </view>
        <view class="kpi-card">
          <div class="kpi-top">
            <span class="kpi-ic amber"><AppIcon name="eye" :size="14" /></span>
            <small>{{ modeLabel }}</small>
          </div>
          <b class="kpi-val">{{ formatWan(pulse.viewers_total) }}<i>人</i></b>
          <small class="kpi-sub">约 {{ formatInt(pulse.viewers_total) }} 在线 · 演示口径</small>
        </view>
        <view class="kpi-card">
          <div class="kpi-top">
            <span class="kpi-ic blue"><AppIcon name="bolt" :size="14" /></span>
            <small>事件速率</small>
          </div>
          <b class="kpi-val">{{ Number(pulse.events_per_sec || 0).toFixed(1) }}<i>条/秒</i></b>
          <small class="kpi-sub">近 1 分钟 {{ pulse.events_per_minute ?? 0 }} 条</small>
        </view>
      </view>

      <!-- 直播中 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">直播中</h3>
          <div class="section-sub">真实赛程与演示联赛合并 · 点击进入比赛详情</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/matches/matches')">
          全部赛事 <AppIcon name="chevron-right" :size="13" />
        </button>
      </div>

      <template v-if="live.matches.length">
        <button v-for="m in live.matches" :key="`${m.source}-${m.id}`" class="live-card" type="button" @click="goDetail(m)">
          <div class="lc-head">
            <span class="lc-tag" :class="m.source">{{ m.source_label }}</span>
            <span class="lc-event">{{ m.event_name }}</span>
            <span class="lc-format">{{ m.format_label }}<template v-if="m.map_name"> · {{ m.map_name }}</template></span>
          </div>
          <div class="lc-body">
            <div class="lc-team">
              <TeamLogo :name="m.team1.name" :size="34" />
              <b>{{ m.team1.short_name }}</b>
            </div>
            <div class="lc-score" :class="{ lead1: m.score1 > m.score2, lead2: m.score2 > m.score1 }">
              <b>{{ m.score1 }}<i>:</i>{{ m.score2 }}</b>
              <small><span class="live-dot"></span>进行中</small>
            </div>
            <div class="lc-team right">
              <b>{{ m.team2.short_name }}</b>
              <TeamLogo :name="m.team2.name" :size="34" />
            </div>
          </div>
        </button>
      </template>
      <view v-else class="card empty-live">
        <AppIcon name="info" :size="20" />
        <b>当前没有直播中的比赛</b>
        <small>{{ pulse.mode === 'warm' ? '下面展示最近一场的热度与动态' : '等待下一场开赛，数据会自动刷新' }}</small>
      </view>

      <template v-if="data.next && data.next.length">
        <div class="next-title">即将开赛</div>
        <view class="next-card">
          <button v-for="m in data.next" :key="`n-${m.source}-${m.id}`" class="next-row" type="button" @click="openNext(m)">
            <span class="next-time">{{ m.start_time.slice(11, 16) }}</span>
            <div class="grow">
              <b>{{ m.team1.short_name }} <i>vs</i> {{ m.team2.short_name }}</b>
              <small>{{ m.event_name }} · {{ m.format_label }}</small>
            </div>
            <span class="next-tag" :class="m.source">{{ m.source_label }}</span>
            <AppIcon name="chevron-right" :size="14" />
          </button>
        </view>
      </template>

      <!-- 实时热度 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">实时热度</h3>
          <div class="section-sub">最近 1 分钟 · 每 5 秒采样 · 演示口径</div>
        </div>
        <span class="pulse-chip"><span class="live-dot"></span>{{ pulse.mode === 'idle' ? '空闲' : '采样中' }}</span>
      </div>
      <view class="heat-card">
        <div class="heat-top">
          <div>
            <small>{{ modeLabel }}· 当前在线</small>
            <div class="heat-val">{{ formatWan(pulse.viewers_total) }}<i>人</i></div>
          </div>
          <div class="heat-side">
            <span class="heat-chip">{{ Number(pulse.events_per_sec || 0).toFixed(1) }} 条/秒</span>
            <small>{{ chart.first }} ~ {{ chart.last }}</small>
          </div>
        </div>

        <svg class="heat-chart" viewBox="0 0 320 96" role="img" aria-label="直播热度曲线">
          <defs>
            <linearGradient id="heatFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#c9410b" stop-opacity="0.38" />
              <stop offset="100%" stop-color="#c9410b" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <line
            v-for="(y, index) in chart.grid"
            :key="index"
            x1="6"
            :y1="y"
            x2="314"
            :y2="y"
            stroke="rgba(255, 255, 255, 0.07)"
            stroke-width="1"
            stroke-dasharray="3 5"
          />
          <path v-if="chart.area" :d="chart.area" fill="url(#heatFill)" />
          <path v-if="chart.line" :d="chart.line" fill="none" stroke="#e66836" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
          <circle v-if="chart.dot" :cx="chart.dot.x" :cy="chart.dot.y" r="3.4" fill="#110f0e" stroke="#e66836" stroke-width="2" />
        </svg>
        <div class="heat-axis">
          <span>{{ chart.first }}</span>
          <span>每格 5 秒</span>
          <span>{{ chart.last }}</span>
        </div>

        <div class="heat-split">
          <div class="heat-col">
            <div class="heat-col-title">赛区事件分布 <small>region_1m · 1 分钟窗口</small></div>
            <div v-for="r in pulse.regions" :key="r.region" class="bar-row">
              <span class="bar-label">{{ r.label }}</span>
              <span class="bar-track"><i class="cyan" :style="{ width: regionWidth(r) }"></i></span>
              <span class="bar-val">{{ r.events }} 条</span>
            </div>
          </div>
          <div class="heat-col">
            <div class="heat-col-title">地图峰值观众 <small>map_5m · 5 分钟窗口</small></div>
            <div v-for="m in topMaps" :key="m.slug" class="bar-row">
              <span class="bar-label">{{ m.label }}</span>
              <span class="bar-track"><i class="amber" :style="{ width: mapWidth(m) }"></i></span>
              <span class="bar-val">{{ formatWan(m.peak_viewers) }}</span>
            </div>
          </div>
        </div>
        <p class="heat-note"><AppIcon name="info" :size="11" /> {{ pulse.note }}</p>
      </view>

      <!-- 实时动态 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">实时动态</h3>
          <div class="section-sub">社区帖子 / 评论、直播赛况与热度脉冲</div>
        </div>
      </div>
      <view class="feed-card">
        <button v-for="item in feed" :key="item.id" class="feed-row" type="button" @click="openFeed(item)">
          <span class="feed-ic" :class="kindMeta(item.kind).tone"><AppIcon :name="kindMeta(item.kind).icon" :size="13" /></span>
          <div class="grow">
            <p>{{ item.text }}</p>
            <small>{{ item.when }}<template v-if="item.tag"> · {{ item.tag }}</template></small>
          </div>
          <AppIcon v-if="item.to" name="chevron-right" :size="13" />
        </button>
        <view v-if="!feed.length" class="state">暂无动态</view>
      </view>

      <!-- 数据链路 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">数据链路</h3>
          <div class="section-sub">七层链路 · VMware 集群最近一次实测快照</div>
        </div>
      </div>
      <view class="layer-list">
        <view v-for="layer in pipeline.layers" :key="layer.key" class="layer-card">
          <div class="layer-head">
            <span class="layer-code">{{ layer.code }}</span>
            <div class="grow">
              <b>{{ layer.name }}</b>
              <small>{{ layer.tech }}</small>
            </div>
            <span class="layer-status"><i></i>就绪</span>
          </div>
          <div class="layer-headline">{{ layer.headline }}</div>
          <div class="layer-metrics">
            <span v-for="pair in layer.metrics" :key="pair[0]"><small>{{ pair[0] }}</small>{{ pair[1] }}</span>
          </div>
        </view>
      </view>

      <!-- 流查询 -->
      <view class="stream-card">
        <div class="stream-head">
          <span class="stream-ic"><AppIcon name="bolt" :size="14" /></span>
          <div class="grow">
            <b>实时流查询</b>
            <small>Structured Streaming · 连续运行 {{ pipeline.run?.duration_seconds ?? 0 }} 秒 · 触发 {{ pipeline.run?.trigger_seconds ?? 10 }} 秒 · 水位 {{ pipeline.run?.watermark || '2 分钟' }}</small>
          </div>
          <span class="stream-ok">{{ pipeline.run?.status || 'UNKNOWN' }}</span>
        </div>
        <div v-for="q in pipeline.stream_queries" :key="q.name" class="query-row">
          <div class="query-top">
            <b>{{ q.name }}</b>
            <span class="q-chip mode" :class="q.mode">{{ q.mode }}</span>
            <span class="q-chip">{{ q.window }}</span>
          </div>
          <div class="query-meta">
            <span>分组 {{ q.group }}</span>
            <span>{{ q.agg }}</span>
            <span>{{ q.batches }} 批 · {{ q.status }}</span>
          </div>
          <small class="query-cp">{{ q.checkpoint }}</small>
        </div>
        <div v-if="(pipeline.ads_tables || []).length" class="ads-row">
          <span v-for="t in pipeline.ads_tables" :key="t.name" class="ads-chip">
            <b>{{ t.name }}</b> {{ t.label }} · {{ formatInt(t.rows) }} 行
          </span>
        </div>
        <p class="stream-note">{{ pipeline.note }}</p>
        <small class="stream-src">快照采集：{{ pipeline.collected_at }} · {{ pipeline.source }}</small>
      </view>
    </template>
  </view>
</template>

<style scoped>
.live-page { padding-top: env(safe-area-inset-top); }
.live-page .page-head { margin-bottom: 10px; }
.hero-skeleton { height: 132px; border-radius: 14px; }
.kpi-skeleton { height: 86px; border-radius: 14px; }
.block-skeleton { height: 220px; margin-top: 14px; border-radius: 14px; }

/* 头部自动刷新按钮 */
.auto-btn {
  display: inline-flex; align-items: center; gap: 5px; height: 30px; padding: 0 10px;
  border-radius: 5px; font-size: 9.5px; font-weight: 650; color: var(--accent);
  background: rgba(201, 65, 11, 0.1); border: 1px solid rgba(201, 65, 11, 0.22);
  font-variant-numeric: tabular-nums;
}
.auto-btn.off { color: var(--muted); background: rgba(255, 255, 255, 0.05); border-color: var(--line); }
.auto-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }

/* Hero */
.hero-card {
  padding: 15px 15px 12px; border-radius: 14px;
  background:
    radial-gradient(ellipse at 12% 0%, rgba(201, 65, 11, 0.22), transparent 55%),
    radial-gradient(ellipse at 92% 10%, rgba(217, 141, 146, 0.14), transparent 50%),
    linear-gradient(160deg, #2a2622, #1c1916);
  border: 1px solid rgba(201, 65, 11, 0.2);
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.28);
}
.hero-card.idle { border-color: var(--line); }
.hero-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.hero-badge {
  display: inline-flex; align-items: center; gap: 6px; font-size: 9px; font-weight: 750;
  letter-spacing: 0.08em; color: #f4a39a;
}
.hero-badge.warm { color: var(--amber); }
.pulse-dot { width: 7px; height: 7px; border-radius: 50%; background: #ef796c; box-shadow: 0 0 0 0 rgba(239, 121, 108, 0.6); animation: pulse 1.6s infinite; }
.hero-badge.warm .pulse-dot { background: var(--amber); animation: none; box-shadow: none; }
@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(239, 121, 108, 0.55); }
  70% { box-shadow: 0 0 0 7px rgba(239, 121, 108, 0); }
  100% { box-shadow: 0 0 0 0 rgba(239, 121, 108, 0); }
}
.hero-time { margin-top: 4px; font-size: 32px; font-weight: 850; line-height: 1.05; letter-spacing: 0.01em; font-variant-numeric: tabular-nums; }
.hero-date { margin-top: 3px; font-size: 10px; color: var(--muted); }
.hero-side { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; text-align: right; flex: 0 0 auto; }
.hero-side small { font-size: 8.5px; color: var(--muted); }
.hero-side b { font-size: 12px; font-weight: 750; color: var(--accent); }
.hero-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 11px; }
.hero-chips span {
  display: inline-flex; align-items: center; gap: 5px; padding: 4px 8px; border-radius: 5px;
  font-size: 9px; color: var(--text-2); background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.05);
}
.dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
.dot.red { background: #ef796c; }
.dot.cyan { background: #e66836; }
.dot.amber { background: var(--amber); }
.stale-tip { display: flex; align-items: center; gap: 4px; margin-top: 8px; font-size: 9px; color: #f7c1bb; }

/* KPI */
.kpi-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; margin-top: 11px; }
.kpi-card {
  padding: 11px 12px 10px; border-radius: 14px;
  background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line);
}
.kpi-top { display: flex; align-items: center; gap: 6px; }
.kpi-top small { font-size: 9px; color: var(--muted); }
.kpi-ic { width: 24px; height: 24px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 8px; }
.kpi-ic.red { color: #f5afa7; background: rgba(239, 121, 108, 0.14); }
.kpi-ic.cyan { color: #ec8c66; background: rgba(201, 65, 11, 0.14); }
.kpi-ic.amber { color: #e8c78f; background: rgba(217, 173, 98, 0.14); }
.kpi-ic.blue { color: #a7c0d4; background: rgba(128, 163, 192, 0.14); }
.kpi-val { display: block; margin-top: 7px; font-size: 23px; font-weight: 850; line-height: 1; letter-spacing: -0.01em; font-variant-numeric: tabular-nums; }
.kpi-val i { font-style: normal; font-size: 9.5px; font-weight: 600; color: var(--muted); margin-left: 3px; }
.kpi-sub { display: block; margin-top: 5px; font-size: 8.5px; color: #7c90a0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* 直播卡片 */
.live-card {
  display: block; width: 100%; text-align: left; padding: 11px 12px 12px; margin-bottom: 9px;
  border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line);
  transition: transform 0.14s, border-color 0.14s;
}
.live-card:active { transform: scale(0.99); border-color: rgba(201, 65, 11, 0.32); }
.lc-head { display: flex; align-items: center; gap: 6px; }
.lc-tag { flex: 0 0 auto; padding: 1px 6px; border-radius: 6px; font-size: 8px; font-weight: 750; }
.lc-tag.demo { color: #f5afa7; background: rgba(239, 121, 108, 0.14); }
.lc-tag.real { color: #ec8c66; background: rgba(201, 65, 11, 0.14); }
.lc-event { flex: 1; min-width: 0; font-size: 9.5px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lc-format { flex: 0 0 auto; font-size: 8.5px; color: var(--muted); }
.lc-body { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 10px; }
.lc-team { flex: 1; min-width: 0; display: flex; align-items: center; gap: 7px; }
.lc-team.right { justify-content: flex-end; }
.lc-team b { font-size: 13px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lc-score { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 62px; }
.lc-score b { font-size: 21px; font-weight: 850; line-height: 1.05; font-variant-numeric: tabular-nums; letter-spacing: 0.02em; }
.lc-score b i { font-style: normal; margin: 0 3px; color: var(--muted); font-weight: 700; }
.lc-score.lead1 b { color: var(--accent); }
.lc-score.lead2 b { color: var(--amber); }
.lc-score small { display: inline-flex; align-items: center; gap: 4px; font-size: 8.5px; color: #f4a39a; }
.live-dot { width: 5px; height: 5px; border-radius: 50%; background: #ef796c; animation: pulse 1.6s infinite; }
.empty-live { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 20px 14px; text-align: center; }
.empty-live b { font-size: 12px; font-weight: 700; }
.empty-live small { font-size: 9.5px; color: var(--muted); }

.next-title { margin: 6px 2px 7px; font-size: 10px; font-weight: 700; color: var(--muted); letter-spacing: 0.04em; }
.next-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.next-row { display: flex; align-items: center; gap: 8px; width: 100%; padding: 9px 0; text-align: left; color: var(--text-2); }
.next-row + .next-row { border-top: 1px solid rgba(255, 255, 255, 0.055); }
.next-time { flex: 0 0 auto; width: 38px; font-size: 11px; font-weight: 750; color: var(--accent); font-variant-numeric: tabular-nums; }
.next-row .grow { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.next-row b { font-size: 11px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.next-row b i { font-style: normal; font-size: 8.5px; color: var(--muted); margin: 0 2px; }
.next-row small { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.next-tag { flex: 0 0 auto; padding: 1px 6px; border-radius: 6px; font-size: 8px; font-weight: 700; }
.next-tag.demo { color: #f5afa7; background: rgba(239, 121, 108, 0.13); }
.next-tag.real { color: #ec8c66; background: rgba(201, 65, 11, 0.13); }

/* 热度卡 */
.pulse-chip {
  display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 5px;
  font-size: 9px; color: var(--accent); background: rgba(201, 65, 11, 0.1); border: 1px solid rgba(201, 65, 11, 0.2);
}
.heat-card { padding: 13px 13px 11px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.heat-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.heat-top small { display: block; font-size: 9px; color: var(--muted); }
.heat-val { font-size: 28px; font-weight: 850; line-height: 1.1; letter-spacing: -0.01em; font-variant-numeric: tabular-nums; }
.heat-val i { font-style: normal; font-size: 11px; font-weight: 600; color: var(--muted); margin-left: 2px; }
.heat-side { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; flex: 0 0 auto; }
.heat-chip { padding: 3px 8px; border-radius: 5px; font-size: 9px; font-weight: 700; color: #e8c78f; background: rgba(217, 173, 98, 0.13); font-variant-numeric: tabular-nums; }
.heat-side small { font-size: 8px; color: var(--muted); font-variant-numeric: tabular-nums; }
.heat-chart { display: block; width: 100%; height: auto; margin-top: 8px; overflow: visible; }
.heat-axis { display: flex; justify-content: space-between; margin-top: 2px; font-size: 8px; color: #637788; font-variant-numeric: tabular-nums; }
.heat-split { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; padding-top: 11px; border-top: 1px dashed rgba(255, 255, 255, 0.07); }
.heat-col { min-width: 0; }
.heat-col-title { font-size: 9.5px; font-weight: 700; color: var(--text-2); margin-bottom: 7px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.heat-col-title small { display: block; font-size: 8px; font-weight: 500; color: var(--muted); margin-top: 1px; }
.bar-row { display: grid; grid-template-columns: 44px 1fr 42px; align-items: center; gap: 6px; margin-bottom: 6px; }
.bar-label { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bar-track { display: block; height: 5px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.06); }
.bar-track i { display: block; height: 100%; border-radius: 5px; }
.bar-track i.cyan { background: #b03809; }
.bar-track i.amber { background: #d9ad62; }
.bar-val { font-size: 8.5px; color: var(--text-2); text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.heat-note { display: flex; align-items: flex-start; gap: 4px; margin: 8px 0 0; font-size: 8.5px; line-height: 1.6; color: #768a9b; }

/* 动态 */
.feed-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.feed-row { display: flex; align-items: flex-start; gap: 8px; width: 100%; padding: 9px 0; text-align: left; color: var(--text); }
.feed-row + .feed-row { border-top: 1px solid rgba(255, 255, 255, 0.055); }
.feed-ic { width: 24px; height: 24px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; }
.feed-ic.purple { color: var(--purple); background: rgba(222, 197, 167, 0.14); }
.feed-ic.blue { color: #a7c0d4; background: rgba(128, 163, 192, 0.14); }
.feed-ic.red { color: #f5afa7; background: rgba(239, 121, 108, 0.14); }
.feed-ic.cyan { color: #ec8c66; background: rgba(201, 65, 11, 0.14); }
.feed-ic.amber { color: #e8c78f; background: rgba(217, 173, 98, 0.14); }
.feed-ic.gray { color: var(--muted); background: rgba(255, 255, 255, 0.06); }
.feed-row .grow { flex: 1; min-width: 0; }
.feed-row p { margin: 0; font-size: 10px; line-height: 1.55; color: var(--text-2); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.feed-row small { display: block; margin-top: 2px; font-size: 8px; color: #6a8193; }
.feed-row .app-icon { margin-top: 5px; color: #5a6d7d; flex: 0 0 auto; }

/* 数据链路 */
.layer-list { display: flex; flex-direction: column; gap: 8px; }
.layer-card { padding: 10px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.layer-head { display: flex; align-items: center; gap: 8px; }
.layer-code {
  width: 28px; height: 28px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
  border-radius: 9px; font-size: 9.5px; font-weight: 850; color: #110f0e;
  background: #e97141;
}
.layer-head .grow { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.layer-head b { font-size: 11.5px; font-weight: 750; }
.layer-head small { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.layer-status { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px; border-radius: 5px; font-size: 8px; font-weight: 700; color: #dc8766; background: rgba(209, 106, 65, 0.12); }
.layer-status i { width: 5px; height: 5px; border-radius: 50%; background: #d16a41; }
.layer-headline { margin-top: 8px; font-size: 12.5px; font-weight: 800; color: var(--text); letter-spacing: 0.01em; }
.layer-metrics { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px; }
.layer-metrics span {
  display: inline-flex; align-items: baseline; gap: 4px; padding: 3px 7px; border-radius: 8px;
  font-size: 8.5px; color: var(--text-2); background: rgba(255, 255, 255, 0.045); border: 1px solid rgba(255, 255, 255, 0.045);
}
.layer-metrics small { font-size: 8px; color: #768a9b; }

/* 流查询 */
.stream-card { margin-top: 10px; padding: 12px 13px; border-radius: 14px; background: linear-gradient(160deg, #2e2924, #1d1a17); border: 1px solid rgba(201, 65, 11, 0.18); }
.stream-head { display: flex; align-items: center; gap: 8px; }
.stream-ic { width: 26px; height: 26px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 9px; color: #ec8c66; background: rgba(201, 65, 11, 0.13); }
.stream-head .grow { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.stream-head b { font-size: 11.5px; font-weight: 750; }
.stream-head small { font-size: 8.5px; line-height: 1.45; color: var(--muted); }
.stream-ok { flex: 0 0 auto; padding: 2px 7px; border-radius: 5px; font-size: 8px; font-weight: 750; color: #dc8766; background: rgba(209, 106, 65, 0.12); }
.query-row { margin-top: 9px; padding: 8px 9px; border-radius: 12px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.045); }
.query-top { display: flex; align-items: center; flex-wrap: wrap; gap: 5px; }
.query-top b { font-size: 10.5px; font-weight: 750; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color: var(--accent); }
.q-chip { padding: 1px 6px; border-radius: 6px; font-size: 8px; color: var(--text-2); background: rgba(255, 255, 255, 0.06); }
.q-chip.mode.update { color: #a7c0d4; background: rgba(128, 163, 192, 0.13); }
.q-chip.mode.append { color: #e8c78f; background: rgba(217, 173, 98, 0.13); }
.query-meta { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 5px; font-size: 8.5px; color: #94a4b2; }
.query-cp { display: block; margin-top: 4px; font-size: 7.5px; color: #5d7080; word-break: break-all; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.ads-row { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 9px; }
.ads-chip { padding: 3px 7px; border-radius: 8px; font-size: 8px; color: #94a4b2; background: rgba(255, 255, 255, 0.045); }
.ads-chip b { color: var(--text-2); font-weight: 650; margin-right: 3px; }
.stream-note { margin: 10px 0 0; font-size: 8.5px; line-height: 1.65; color: #7c90a0; }
.stream-src { display: block; margin-top: 4px; font-size: 8px; line-height: 1.5; color: #637788; }
</style>
