<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import RatingTrendChart from '../../components/RatingTrendChart.vue'
import RelatedBar from '../../components/RelatedBar.vue'
import { assetUrl, getPlayer, getPlayerTrend, getRadar } from '../../api/request'
import { addHistory, formatDate } from '../../utils/ui'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const error = ref('')
const player = ref(null)
const radar = ref(null)
const trend = ref(null)

const transfers = computed(() => player.value?.transfers || [])
const trendPoints = computed(() => trend.value?.points || [])
const related = computed(() => {
  const p = player.value
  if (!p) return []
  const items = []
  if (p.team_id) {
    const teamName = p.team_name || '所属战队'
    items.push({ label: `${teamName} · BP 模拟`, desc: '以该队为主队推演禁用与选用', icon: 'filter', to: `/pages/bp/bp?team1=${p.team_id}`, hot: true })
    items.push({ label: '该队胜负预测', desc: '选对手预测交手胜率与比分', icon: 'crosshair', to: `/pages/predict/predict?team1=${p.team_id}` })
  }
  items.push({ label: '选手排行榜', desc: '回到选手榜看其他选手', icon: 'medal', to: '/pages/matches/matches?tab=players' })
  return items
})
const ATTRIBUTE_COLORS = ['#c9410b', '#80a3c0', '#d9ad62', '#f6a483', '#dec5a7', '#ee846a', '#d16a41']

const attributeRows = computed(() => {
  const indicators = radar.value?.indicators || []
  const values = radar.value?.values || []
  const rows = indicators.map((item, index) => ({
    name: item.name,
    value: Number(values[index]) || 0,
    color: ATTRIBUTE_COLORS[index % ATTRIBUTE_COLORS.length],
  }))
  const max = Math.max(0, ...rows.map((row) => row.value))
  return rows.map((row) => ({ ...row, top: rows.length > 1 && row.value === max }))
})

const radarSvg = computed(() => {
  const indicators = radar.value?.indicators || []
  const values = radar.value?.values || []
  const n = indicators.length
  if (!n) return null
  const cx = 120
  const cy = 102
  const radius = 62
  const angleAt = (i) => (-90 + (360 / n) * i) * (Math.PI / 180)
  const pointAt = (i, scale) => ({
    x: cx + Math.cos(angleAt(i)) * radius * scale,
    y: cy + Math.sin(angleAt(i)) * radius * scale,
  })
  const rings = [0.25, 0.5, 0.75, 1].map((scale) =>
    Array.from({ length: n }, (_, i) => {
      const p = pointAt(i, scale)
      return `${p.x.toFixed(1)},${p.y.toFixed(1)}`
    }).join(' ')
  )
  const axes = Array.from({ length: n }, (_, i) => pointAt(i, 1))
  const points = values.map((value, i) => {
    const ratio = Math.max(0.04, Math.min(1, (Number(value) || 0) / 100))
    const p = pointAt(i, ratio)
    return { ...p, value: Number(value) || 0 }
  })
  const polygon = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')
  const labels = indicators.map((item, i) => {
    const p = pointAt(i, 1.36)
    return {
      x: p.x,
      y: p.y,
      text: item.name,
      value: Math.round(points[i]?.value ?? 0),
      anchor: Math.abs(p.x - cx) < 8 ? 'middle' : p.x > cx ? 'start' : 'end',
    }
  })
  return { cx, cy, radius, rings, axes, points, polygon, labels }
})

async function load() {
  if (!props.query.id) {
    error.value = '缺少选手 id'
    loading.value = false
    return
  }
  loading.value = true
  error.value = ''
  try {
    const [detail, radarData, trendData] = await Promise.all([
      getPlayer(props.query.id),
      getRadar(props.query.id).catch(() => null),
      getPlayerTrend(props.query.id).catch(() => null),
    ])
    player.value = detail
    radar.value = radarData
    trend.value = trendData
    addHistory({
      type: 'player',
      id: detail.id,
      title: detail.nickname,
      subtitle: `${detail.team_short_name || detail.team_name || ''} · Rating ${Number(detail.rating || 0).toFixed(2)}`,
      path: `/pages/player/player?id=${detail.id}`,
    })
  } catch (err) {
    error.value = err?.message || '选手加载失败'
  } finally {
    loading.value = false
  }
}

function num(value, digits = 2) {
  const n = Number(value)
  return Number.isFinite(n) ? n.toFixed(digits) : '—'
}

onMounted(load)
watch(() => props.query.id, load)
</script>

<template>
  <view class="page inner player-page">
    <PageHeader title="选手详情" :subtitle="player ? `${player.team_name} · ${player.role_label || player.role}` : '正在加载'">
      <template #right>
        <button class="rank-btn" type="button" @click="nav('/pages/matches/matches?tab=players')">
          <AppIcon name="medal" :size="14" /> 排行榜
        </button>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton player-hero-skeleton"></view>
      <view class="skeleton player-card-skeleton"></view>
    </template>
    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重新加载</button>
    </view>

    <template v-else-if="player">
      <!-- 选手卡 -->
      <view class="player-hero">
        <div class="ph-glow"></div>
        <div class="ph-main">
          <div class="ph-avatar">
            <img :src="assetUrl(player.avatar_url)" :alt="player.nickname" />
          </div>
          <div class="grow">
            <div class="ph-nick">{{ player.nickname }}</div>
            <div class="ph-real">{{ player.real_name || '—' }}</div>
            <div class="ph-tags">
              <span class="tag">{{ player.role_label || player.role }}</span>
              <span class="tag gray">{{ player.country || '—' }}</span>
              <span class="tag amber">{{ player.status_label || '现役' }}</span>
            </div>
            <button class="ph-team" type="button" @click="nav(`/pages/team/team?id=${player.team_id}`)">
              <TeamLogo :name="player.team_short_name || player.team_name" :size="20" />
              {{ player.team_name }}
              <AppIcon name="chevron-right" :size="12" />
            </button>
          </div>
          <div class="ph-rating">
            <b>{{ num(player.rating) }}</b>
            <span>Rating</span>
          </div>
        </div>
      </view>

      <!-- 关键数据 -->
      <view class="stat-grid">
        <div class="stat-tile">
          <span>Rating</span>
          <b class="accent">{{ num(player.rating) }}</b>
        </div>
        <div class="stat-tile">
          <span>KPR</span>
          <b>{{ num(player.kpr) }}</b>
        </div>
        <div class="stat-tile">
          <span>ADR</span>
          <b>{{ num(player.adr, 1) }}</b>
        </div>
        <div class="stat-tile">
          <span>KAST</span>
          <b>{{ num(player.kast, 1) }}%</b>
        </div>
        <div class="stat-tile">
          <span>存活率</span>
          <b>{{ num(player.survival_rate, 1) }}%</b>
        </div>
        <div class="stat-tile">
          <span>MVP 次数</span>
          <b class="amber">{{ player.mvp_count }}</b>
        </div>
      </view>

      <!-- 能力雷达 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">能力雷达</h3>
          <div class="section-sub">火力 / 突破 / 补枪 / 开局 / 残局 / 狙击 / 道具 七维对比</div>
        </div>
      </div>
      <view class="radar-card">
        <svg v-if="radarSvg" class="radar-svg" viewBox="0 0 240 214" role="img" aria-label="选手七维能力雷达图">
          <defs>
            <linearGradient id="radarFill" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#e66836" stop-opacity="0.42" />
              <stop offset="100%" stop-color="#87a9c4" stop-opacity="0.18" />
            </linearGradient>
          </defs>
          <polygon v-for="(ring, index) in radarSvg.rings" :key="`ring-${index}`" :points="ring" fill="none" stroke="rgba(255, 255, 255, 0.09)" stroke-width="1" />
          <line
            v-for="(axis, index) in radarSvg.axes"
            :key="`axis-${index}`"
            :x1="radarSvg.cx"
            :y1="radarSvg.cy"
            :x2="axis.x"
            :y2="axis.y"
            stroke="rgba(255, 255, 255, 0.1)"
            stroke-width="1"
          />
          <polygon :points="radarSvg.polygon" fill="url(#radarFill)" stroke="#e66836" stroke-width="2" stroke-linejoin="round" />
          <circle v-for="(point, index) in radarSvg.points" :key="`pt-${index}`" :cx="point.x" :cy="point.y" r="3" fill="#171412" stroke="#e66836" stroke-width="1.8" />
          <template v-for="(label, index) in radarSvg.labels" :key="`label-${index}`">
            <text :x="label.x" :y="label.y - 4" :text-anchor="label.anchor" class="radar-label">{{ label.text }}</text>
            <text :x="label.x" :y="label.y + 8" :text-anchor="label.anchor" class="radar-value">{{ label.value }}</text>
          </template>
        </svg>
        <view v-else class="state">暂无雷达数据</view>

        <!-- 七项属性明细条 -->
        <div v-if="attributeRows.length" class="attr-list">
          <div v-for="row in attributeRows" :key="row.name" class="attr-row">
            <span class="attr-name">{{ row.name }}</span>
            <span class="attr-track"><i :style="{ width: `${Math.max(6, row.value)}%`, background: row.color }"></i></span>
            <b class="attr-value" :style="{ color: row.color }">{{ row.value }}</b>
            <span class="attr-flag" :class="{ show: row.top }">强项</span>
          </div>
        </div>
        <div class="radar-note">七维属性由 Rating、KPR、ADR、KAST、存活率与位置角色换算到 0–100 · <b>/api/stats/radar/{{ player.id }}/</b></div>
      </view>

      <!-- Rating 趋势 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">Rating 趋势</h3>
          <div class="section-sub">
            近 {{ trend?.count || 0 }} 场已结束比赛
            <template v-if="trend?.avg_rating"> · 平均 Rating {{ Number(trend.avg_rating).toFixed(2) }}</template>
            <template v-if="trend?.best_rating"> · 最高 {{ Number(trend.best_rating).toFixed(2) }}</template>
          </div>
        </div>
        <span v-if="trendPoints.length" class="trend-pill">近 {{ trendPoints.length }} 场</span>
      </div>
      <view class="trend-card">
        <template v-if="trendPoints.length >= 2">
          <RatingTrendChart :points="trendPoints" :height="172" />
          <div class="trend-axis-label">最近 {{ trendPoints.length }} 场职业比赛 Rating 走势（从左到右）</div>
        </template>
        <view v-else class="state">该选手暂无足够的已结束比赛 Rating 记录</view>
      </view>

      <!-- 转会记录 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">转会记录</h3>
          <div class="section-sub">{{ transfers.length }} 条职业经历</div>
        </div>
      </div>
      <view v-if="transfers.length" class="transfer-card">
        <div v-for="item in transfers" :key="item.id" class="transfer-row">
          <div class="transfer-date">
            <b>{{ formatDate(item.transfer_date) }}</b>
            <i></i>
          </div>
          <div class="grow">
            <div class="transfer-head">
              <span class="tag" :class="item.transfer_type === 'join' ? '' : 'amber'">{{ item.transfer_type_label || item.transfer_type }}</span>
              <span class="transfer-route">{{ item.from_team_name || '自由人' }} → {{ item.to_team_name || '未知' }}</span>
            </div>
            <div class="transfer-note">{{ item.note || '职业转会记录' }}</div>
          </div>
        </div>
      </view>
      <view v-else class="card empty-transfer">暂无转会记录</view>

      <RelatedBar title="顺着看下去" :items="related" />
    </template>
  </view>
</template>

<style scoped>
.player-page { padding-top: env(safe-area-inset-top); }
.player-page .page-head { margin-bottom: 10px; }
.rank-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 32px;
  padding: 0 10px;
  border-radius: 5px;
  font-size: 11px;
  font-weight: 700;
  color: #f0dab5;
  background: rgba(217, 173, 98, 0.13);
  border: 1px solid rgba(217, 173, 98, 0.26);
}
.rank-btn:active { transform: scale(0.95); }
.player-hero {
  position: relative;
  padding: 16px 14px;
  border-radius: 14px;
  background: linear-gradient(150deg, #3f3832 0%, #2e2924 52%, #2b2622 100%);
  border: 1px solid rgba(178, 199, 217, 0.18);
  overflow: hidden;
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.3);
}
.ph-glow { position: absolute; right: -30px; top: -50px; width: 160px; height: 160px; border-radius: 50%; background: radial-gradient(circle, rgba(165, 190, 210, 0.28), transparent 68%); pointer-events: none; }
.ph-main { position: relative; display: flex; align-items: flex-start; gap: 11px; }
.ph-avatar { width: 86px; height: 86px; flex: 0 0 auto; border-radius: 50%; padding: 2px; background: #e66836; box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35); }
.ph-avatar img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; background: radial-gradient(circle at 50% 30%, #433c35, #1a1714); }
.ph-nick { font-size: 22px; font-weight: 850; color: #ffffff; line-height: 1.15; }
.ph-real { margin-top: 2px; font-size: 10.5px; color: rgba(255, 255, 255, 0.55); }
.ph-tags { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; margin-top: 7px; }
.ph-team { display: inline-flex; align-items: center; gap: 5px; margin-top: 8px; padding: 3px 8px 3px 4px; border-radius: 5px; background: rgba(255, 255, 255, 0.1); color: #e2e9ef; font-size: 10.5px; font-weight: 600; }
.ph-rating { flex: 0 0 auto; text-align: right; padding-top: 4px; }
.ph-rating b { display: block; font-size: 27px; line-height: 1.05; font-weight: 850; color: #eea385; font-variant-numeric: tabular-nums; text-shadow: 0 2px 12px rgba(201, 65, 11, 0.3); }
.ph-rating span { display: block; margin-top: 2px; font-size: 9px; letter-spacing: 0.08em; color: rgba(255, 255, 255, 0.5); }

.stat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }
.stat-tile { display: flex; flex-direction: column; gap: 4px; padding: 11px 12px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); }
.stat-tile span { font-size: 9.5px; color: var(--muted); }
.stat-tile b { font-size: 17px; font-weight: 800; color: var(--text); font-variant-numeric: tabular-nums; line-height: 1.15; }
.stat-tile b.accent { color: var(--accent); }
.stat-tile b.amber { color: var(--amber); }

.radar-card { padding: 10px 10px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1b1816); border: 1px solid var(--line); text-align: center; }
.radar-svg { display: block; width: 100%; max-width: 300px; height: auto; margin: 0 auto; overflow: visible; }
.radar-label { fill: #9cabb7; font-size: 9px; font-family: inherit; }
.radar-value { fill: #f7ece8; font-size: 9.5px; font-weight: 700; font-family: inherit; }
.radar-note { margin-top: 8px; font-size: 9px; color: #5c7080; line-height: 1.5; }
.radar-note b { color: #7c90a0; font-weight: 600; }

.attr-list { margin-top: 8px; padding: 10px 2px 2px; border-top: 1px solid rgba(255, 255, 255, 0.06); text-align: left; }
.attr-row { display: flex; align-items: center; gap: 7px; padding: 4px 0; }
.attr-name { width: 28px; flex: 0 0 auto; font-size: 10.5px; font-weight: 650; color: var(--text-2); }
.attr-track { flex: 1; height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.attr-track i { display: block; height: 100%; border-radius: 5px; opacity: 0.88; }
.attr-value { width: 26px; flex: 0 0 auto; text-align: right; font-size: 11px; font-weight: 800; font-variant-numeric: tabular-nums; }
.attr-flag { width: 28px; flex: 0 0 auto; text-align: center; font-size: 8px; font-weight: 700; color: var(--amber); padding: 1px 0; border-radius: 4px; opacity: 0; }
.attr-flag.show { opacity: 1; background: rgba(217, 173, 98, 0.14); }

.trend-pill { flex: 0 0 auto; padding: 3px 8px; border-radius: 5px; background: rgba(201, 65, 11, 0.11); color: var(--accent); font-size: 9.5px; font-weight: 700; }
.trend-card { padding: 10px 8px 10px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1b1816); border: 1px solid var(--line); }
.trend-axis-label { margin-top: 4px; text-align: center; font-size: 9px; color: #5c7080; }

.transfer-card { padding: 4px 13px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); }
.transfer-row { display: flex; gap: 10px; padding: 11px 0; }
.transfer-row + .transfer-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.transfer-date { width: 50px; flex: 0 0 auto; position: relative; }
.transfer-date b { display: block; font-size: 11px; font-weight: 700; color: var(--text-2); font-variant-numeric: tabular-nums; }
.transfer-date i { position: absolute; right: -6px; top: 3px; bottom: -14px; width: 1px; background: rgba(255, 255, 255, 0.08); }
.transfer-row:last-child .transfer-date i { display: none; }
.transfer-head { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.transfer-route { font-size: 11.5px; font-weight: 650; color: var(--text-2); }
.transfer-note { margin-top: 4px; font-size: 10.5px; color: var(--muted); line-height: 1.5; }
.empty-transfer { text-align: center; color: var(--muted); font-size: 11px; padding: 18px; }

.player-foot { display: flex; gap: 9px; margin-top: 16px; }
.player-foot .btn { flex: 1; }
.player-hero-skeleton { height: 150px; border-radius: 14px; }
.player-card-skeleton { height: 280px; margin-top: 12px; border-radius: 14px; }
</style>
