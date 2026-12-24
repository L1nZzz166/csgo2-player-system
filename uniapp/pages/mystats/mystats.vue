<script setup>
import { computed, inject, onMounted, reactive, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import RelatedBar from '../../components/RelatedBar.vue'
import { assetUrl, getOfficialStats, statsAvatarUrl } from '../../api/request'
import {
  clearMyBinding,
  getMyBinding,
  maskSteamId,
  parseSteamInput,
  saveMyBinding,
} from '../../utils/mystats'

const nav = inject('nav')
const toast = inject('toast')

const TABS = [
  { key: 'overview', label: '总览', icon: 'chart' },
  { key: 'trend', label: '趋势', icon: 'bolt' },
  { key: 'maps', label: '地图', icon: 'map' },
  { key: 'weapons', label: '武器', icon: 'weapon' },
]

const PLATFORMS = [
  {
    key: 'wanmei',
    badge: '完美',
    tone: 'amber',
    name: '完美平台',
    full: '完美世界竞技平台',
    state: '需客户端登录态',
    lines: [
      '天梯分、Rating Pro 与对局记录只在完美客户端 /「完美世界电竞」App 登录后可见，数据接口要带登录令牌（accessToken），没有公开的免登录查询入口。',
      '本系统不收集你的平台账号密码，也不保存任何平台令牌；如需查看请在 App 内「我的 → 战绩」查看，后续平台若开放授权接口再接入。',
    ],
    features: ['天梯分 / 段位', 'Rating Pro', '近期对局记录'],
  },
  {
    key: '5e',
    badge: '5E',
    tone: 'cyan',
    name: '5EPlay',
    full: '5E 对战平台',
    state: '无公开查询入口',
    lines: [
      '5E 旧版公开玩家主页已下线（打开返回 404），现在的个人战绩在 5E 客户端内，接口需要登录后的 Bearer 令牌。',
      '本系统不采集 5E 账号与令牌；请在 5E 客户端 / App 内查看个人数据。',
    ],
    features: ['天梯分 / ELO', 'Rating / RWS', '近期对局记录'],
  },
]

const binding = ref(getMyBinding())
const showBindForm = ref(!binding.value)
const input = ref('')
const inputError = ref('')
const submitting = ref(false)
const editing = ref(false)

const loading = ref(false)
const error = ref('')
const data = ref(null)
const tab = ref('overview')
const avatarFailed = ref(false)

const profile = computed(() => data.value?.profile || {})
const metrics = computed(() => data.value?.metrics || {})
const trend = computed(() => (Array.isArray(data.value?.trend) ? data.value.trend : []))
const maps = computed(() => (Array.isArray(data.value?.maps) ? data.value.maps : []))
const weapons = computed(() => (Array.isArray(data.value?.weapons) ? data.value.weapons : []))
const avatarSrc = computed(() => {
  if (avatarFailed.value) return ''
  const raw = profile.value.avatar || binding.value?.avatar || ''
  return raw ? statsAvatarUrl(raw) : ''
})
const initial = computed(() => {
  const name = profile.value.nickname || binding.value?.nickname || 'S'
  return String(name).trim().slice(0, 1).toUpperCase() || 'S'
})
const friendCodeLabel = computed(() => profile.value.friend_code || '—')
const boundHint = computed(() => (binding.value ? maskSteamId(binding.value.steamid) : ''))

/* ---------------- 格式化辅助 ---------------- */
function fmt(value, digits = 2) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  return digits === 0 ? String(Math.round(num)) : num.toFixed(digits)
}
function fmtInt(value) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  return Number.isFinite(num) ? String(Math.round(num)) : '—'
}
function pct(value, digits = 1) {
  return value === null || value === undefined ? '—' : `${Number(value).toFixed(digits)}%`
}
function toneForWinRate(rate) {
  if (rate === null || rate === undefined) return ''
  if (rate >= 55) return 'good'
  if (rate < 45) return 'bad'
  return 'mid'
}
function mapIconOf(row) {
  return row?.icon ? assetUrl(row.icon) : ''
}
function weaponIconOf(row) {
  return row?.icon ? assetUrl(row.icon) : ''
}

/* ---------------- 图表 ---------------- */
function buildLine(values, opts = {}) {
  const rows = (values || []).map((v) => Number(v)).filter((v) => Number.isFinite(v))
  if (rows.length < 2) return null
  const W = 340
  const H = opts.height || 132
  const PAD = { left: 32, right: 12, top: 14, bottom: 20 }
  const rawMin = Math.min(...rows)
  const rawMax = Math.max(...rows)
  const span = rawMax - rawMin
  const pad = span === 0 ? Math.max(Math.abs(rawMax) * 0.02, 0.1) : span * 0.16
  let yMin = rawMin - pad
  let yMax = rawMax + pad
  if (opts.floor != null) yMin = Math.max(opts.floor, yMin)
  if (opts.ceil != null) yMax = Math.min(opts.ceil, yMax)
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom
  const x = (i) => PAD.left + (rows.length <= 1 ? innerW / 2 : (i / (rows.length - 1)) * innerW)
  const y = (v) => PAD.top + innerH - ((v - yMin) / (yMax - yMin || 1)) * innerH
  const pts = rows.map((v, i) => ({ x: +x(i).toFixed(1), y: +y(v).toFixed(1), v }))
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' ')
  const area = `${line} L${pts[pts.length - 1].x},${PAD.top + innerH} L${pts[0].x},${PAD.top + innerH} Z`
  const ticks = [0, 1, 2].map((n) => {
    const v = yMin + ((yMax - yMin) / 2) * n
    return {
      y: +y(v).toFixed(1),
      text: opts.tick ? opts.tick(v) : String(Math.round(v * 100) / 100),
    }
  })
  return {
    W,
    H,
    PAD,
    gridBottom: PAD.top + innerH,
    pts,
    line,
    area,
    ticks,
    last: pts[pts.length - 1],
    first: rows[0],
    lastValue: rows[rows.length - 1],
    min: rawMin,
    max: rawMax,
    avg: rows.reduce((sum, v) => sum + v, 0) / rows.length,
    count: rows.length,
  }
}

const ratingChart = computed(() => buildLine(trend.value.map((row) => row.rating), { floor: 0.4, ceil: 2.2, height: 136 }))
const scoreChart = computed(() =>
  buildLine(
    trend.value.map((row) => row.score),
    { height: 136, tick: (v) => String(Math.round(v)) }
  )
)
const related = computed(() => [
  { label: '武器库', desc: '对照你击杀最多的武器，查看数值与皮肤', icon: 'weapon', to: '/pages/weapons/weapons', hot: true },
  { label: '地图点位', desc: '常用地图的烟雾 / 闪光 / 燃烧弹点位', icon: 'pin', to: '/pages/mapspots/mapspots' },
  { label: '胜负猜测', desc: '用最近状态试试两队交手胜率', icon: 'crosshair', to: '/pages/predict/predict' },
])
const trendRange = computed(() => {
  const list = trend.value
  if (!list.length) return ''
  return `${list.length} 场`
})

/* ---------------- 交互 ---------------- */
async function load() {
  const current = binding.value
  if (!current?.steamid) return
  loading.value = true
  error.value = ''
  avatarFailed.value = false
  try {
    const result = await getOfficialStats(current.steamid)
    data.value = result
    // 回写昵称 / 头像，方便“我的”页与未加载时展示
    const next = {
      ...current,
      nickname: result?.profile?.nickname || current.nickname || '',
      avatar: result?.profile?.avatar || '',
    }
    if (next.nickname !== current.nickname || next.avatar !== current.avatar) {
      binding.value = saveMyBinding(next)
    }
  } catch (e) {
    error.value = e?.message || '官匹数据加载失败，请稍后重试'
    data.value = null
  } finally {
    loading.value = false
  }
}

function openBindForm() {
  editing.value = !!binding.value
  showBindForm.value = true
  input.value = ''
  inputError.value = ''
}

function cancelBind() {
  if (!binding.value) return
  showBindForm.value = false
  editing.value = false
  inputError.value = ''
}

async function submitBind() {
  if (submitting.value) return
  const parsed = parseSteamInput(input.value)
  if (parsed.error) {
    inputError.value = parsed.error
    return
  }
  inputError.value = ''
  submitting.value = true
  const next = { steamid: parsed.steamid, nickname: '', avatar: '', boundAt: Date.now() }
  const previous = binding.value
  binding.value = saveMyBinding(next)
  showBindForm.value = false
  editing.value = false
  tab.value = 'overview'
  await load()
  submitting.value = false
  if (error.value && previous) {
    // 新账号查询失败时保留绑定，提示可切回
    toast('查询失败：' + error.value)
  } else if (!error.value) {
    toast('已绑定，战绩已更新')
  }
}

function refresh() {
  if (loading.value) return
  load()
}

function unbind() {
  clearMyBinding()
  binding.value = null
  data.value = null
  error.value = ''
  showBindForm.value = true
  editing.value = false
  input.value = ''
  inputError.value = ''
  toast('已解除绑定')
}

function onAvatarError() {
  avatarFailed.value = true
}

function openWeapon(row) {
  if (row?.slug) nav(`/pages/weapon/weapon?slug=${row.slug}`)
}
function openMap(row) {
  if (row?.slug) nav(`/pages/mapspots/mapspots?map=${row.slug}`)
}

onMounted(() => {
  binding.value = getMyBinding()
  showBindForm.value = !binding.value
  if (binding.value) load()
})
</script>

<template>
  <PageHeader title="我的战绩" subtitle="绑定 Steam · 查看我的 CS2 数据" />

  <view class="page inner ms-page">
    <!-- 绑定表单 -->
    <view v-if="showBindForm" class="bind-card card">
      <div class="bind-glow"></div>
      <div class="bind-head">
        <span class="bind-ic"><AppIcon name="crosshair" :size="22" /></span>
        <div class="grow">
          <h2>绑定 Steam，查看官匹战绩</h2>
          <p>输入 17 位 SteamID64、好友代码或个人资料链接，读取你近期约 100 场的 CS2 官方匹配数据。</p>
        </div>
      </div>

      <div class="bind-field">
        <input
          v-model="input"
          class="bind-input"
          placeholder="SteamID64 / 好友代码 / 资料链接"
          confirm-type="search"
          @confirm="submitBind"
          @input="inputError = ''"
        />
        <button class="bind-btn" type="button" :disabled="submitting" @click="submitBind">
          {{ submitting ? '查询中…' : editing ? '更新并查询' : '开始查询' }}
        </button>
      </div>
      <p v-if="inputError" class="bind-error">{{ inputError }}</p>
      <div v-if="editing" class="bind-cancel">
        <button type="button" class="ghost-btn" @click="cancelBind">取消</button>
        <span>当前绑定：{{ boundHint }}</span>
      </div>

      <ul class="bind-tips">
        <li><b>好友代码：</b>Steam 客户端 → 好友 → 添加好友 → 看到的一串数字（10 位以内）。</li>
        <li><b>个人资料链接：</b>形如 <code>steamcommunity.com/profiles/7656119…</code>，取后面的 17 位数字。</li>
        <li>绑定信息只保存在本机；官匹数据来自完美世界电竞公开的官匹数据中心接口，无需你的 Steam 密码。</li>
      </ul>
    </view>

    <template v-if="binding && !showBindForm">
      <!-- 玩家卡 -->
      <view class="hero-card card">
        <div class="hero-top">
          <div class="avatar-wrap">
            <img v-if="avatarSrc" class="avatar" :src="avatarSrc" alt="头像" @error="onAvatarError" />
            <span v-else class="avatar fallback">{{ initial }}</span>
          </div>
          <div class="hero-info">
            <div class="hero-name">
              <b>{{ profile.nickname || binding.nickname || '已绑定 Steam' }}</b>
              <span class="src-pill"><i></i>官匹</span>
            </div>
            <div class="hero-sub">
              <span>好友代码 {{ friendCodeLabel }}</span>
              <span v-if="profile.hours">· 游戏时长 {{ profile.hours }}h</span>
            </div>
            <div class="hero-id">{{ binding.steamid }}</div>
          </div>
          <button class="hero-change" type="button" @click="openBindForm">
            <AppIcon name="refresh" :size="13" />更换
          </button>
        </div>

        <div v-if="data" class="hero-score">
          <div class="score-block">
            <span>官匹分数（CS Rating）</span>
            <b>{{ data.score.rank != null ? fmtInt(data.score.rank) : '未定级' }}</b>
          </div>
          <div class="score-divider"></div>
          <div class="score-block">
            <span>生涯累计胜场</span>
            <b>{{ data.score.career_wins != null ? fmtInt(data.score.career_wins) : '—' }}</b>
          </div>
          <div class="score-divider"></div>
          <div class="score-block">
            <span>近期场次</span>
            <b>{{ metrics.matches || '—' }}</b>
          </div>
        </div>
      </view>

      <!-- 加载 / 错误 -->
      <view v-if="loading" class="state-card card">
        <span class="spinner"></span>
        <p>正在读取官匹数据…</p>
        <small>首次查询需要几秒，结果会缓存 10 分钟</small>
      </view>
      <view v-else-if="error" class="state-card card error-card">
        <span class="state-ic"><AppIcon name="bolt" :size="20" /></span>
        <p>{{ error }}</p>
        <small>可以稍后重试；如果一直失败，请检查绑定号码是否为 17 位 SteamID64。</small>
        <button class="retry-btn" type="button" @click="refresh"><AppIcon name="refresh" :size="13" />重新查询</button>
      </view>

      <template v-else-if="data">
        <!-- 空数据 -->
        <view v-if="!data.has_data" class="state-card card">
          <span class="state-ic"><AppIcon name="info" :size="20" /></span>
          <p>这个账号近期没有官匹数据</p>
          <small>可能最近没打过官方匹配，或在游戏里关闭了「战绩展示」。</small>
        </view>

        <template v-else>
          <!-- 分段标签 -->
          <div class="seg">
            <button
              v-for="item in TABS"
              :key="item.key"
              type="button"
              class="seg-btn"
              :class="{ on: tab === item.key }"
              @click="tab = item.key"
            >
              <AppIcon :name="item.icon" :size="14" />{{ item.label }}
            </button>
          </div>

          <!-- 总览 -->
          <template v-if="tab === 'overview'">
            <div class="kpi-grid">
              <view class="kpi-card card">
                <span>Rating</span>
                <b class="cyan">{{ fmt(metrics.rating, 2) }}</b>
                <small>近期场均表现</small>
              </view>
              <view class="kpi-card card">
                <span>K / D</span>
                <b>{{ fmt(metrics.kd, 2) }}</b>
                <small>{{ fmtInt(metrics.kills) }} 杀 / {{ fmtInt(metrics.deaths) }} 死</small>
              </view>
              <view class="kpi-card card">
                <span>ADR</span>
                <b>{{ fmt(metrics.adr, 1) }}</b>
                <small>每回合平均伤害</small>
              </view>
              <view class="kpi-card card">
                <span>KAST</span>
                <b>{{ pct(metrics.kast) }}</b>
                <small>回合有贡献占比</small>
              </view>
              <view class="kpi-card card">
                <span>RWS</span>
                <b>{{ fmt(metrics.rws, 2) }}</b>
                <small>回合胜利贡献</small>
              </view>
              <view class="kpi-card card">
                <span>胜率</span>
                <b :class="toneForWinRate(metrics.win_rate)">{{ pct(metrics.win_rate) }}</b>
                <small>{{ fmtInt(metrics.wins) }} 胜 {{ fmtInt(metrics.losses) }} 负</small>
              </view>
            </div>

            <view class="card panel">
              <div class="panel-head">
                <h3>击杀与多杀</h3>
                <span class="panel-sub">近 {{ metrics.matches }} 场</span>
              </div>
              <div class="kill-row">
                <div><b>{{ fmtInt(metrics.kills) }}</b><span>击杀</span></div>
                <i></i>
                <div><b>{{ fmtInt(metrics.deaths) }}</b><span>死亡</span></div>
                <i></i>
                <div><b>{{ fmtInt(metrics.assists) }}</b><span>助攻</span></div>
              </div>
              <div class="multi-row">
                <span class="multi-chip"><b>{{ fmtInt(metrics.multi?.k3) }}</b>三杀</span>
                <span class="multi-chip"><b>{{ fmtInt(metrics.multi?.k4) }}</b>四杀</span>
                <span class="multi-chip"><b>{{ fmtInt(metrics.multi?.k5) }}</b>五杀</span>
              </div>
            </view>

            <view class="card panel">
              <div class="panel-head">
                <h3>打法特征</h3>
                <span class="panel-sub">按接口比率换算</span>
              </div>
              <div class="trait-row">
                <div class="trait-label"><span>爆头率</span><b>{{ pct(metrics.hs_rate) }}</b></div>
                <div class="trait-bar"><i :style="{ width: Math.min(100, Number(metrics.hs_rate) || 0) + '%' }"></i></div>
              </div>
              <div class="trait-row">
                <div class="trait-label"><span>首杀率</span><b>{{ pct(metrics.entry_rate) }}</b></div>
                <div class="trait-bar"><i class="amber" :style="{ width: Math.min(100, Number(metrics.entry_rate) || 0) + '%' }"></i></div>
              </div>
              <div class="trait-row">
                <div class="trait-label"><span>AWP 击杀占比</span><b>{{ pct(metrics.awp_rate) }}</b></div>
                <div class="trait-bar"><i class="blue" :style="{ width: Math.min(100, Number(metrics.awp_rate) || 0) + '%' }"></i></div>
              </div>
              <div class="trait-row">
                <div class="trait-label"><span>闪光成功率</span><b>{{ pct(metrics.flash_rate) }}</b></div>
                <div class="trait-bar"><i class="purple" :style="{ width: Math.min(100, Number(metrics.flash_rate) || 0) + '%' }"></i></div>
              </div>
            </view>
          </template>

          <!-- 趋势 -->
          <template v-else-if="tab === 'trend'">
            <view class="card panel chart-card">
              <div class="panel-head">
                <h3>近 {{ trendRange }} Rating 走势</h3>
                <span class="panel-sub">官匹接口近 30 场评分</span>
              </div>
              <template v-if="ratingChart">
                <svg class="line-chart" :viewBox="`0 0 ${ratingChart.W} ${ratingChart.H}`" role="img" aria-label="Rating 走势">
                  <defs>
                    <linearGradient id="msRatingFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stop-color="#c9410b" stop-opacity="0.32" />
                      <stop offset="100%" stop-color="#c9410b" stop-opacity="0" />
                    </linearGradient>
                  </defs>
                  <g class="grid">
                    <line
                      v-for="tick in ratingChart.ticks"
                      :key="'r' + tick.y"
                      :x1="ratingChart.PAD.left"
                      :x2="ratingChart.W - ratingChart.PAD.right"
                      :y1="tick.y"
                      :y2="tick.y"
                    />
                  </g>
                  <g class="axis">
                    <text
                      v-for="tick in ratingChart.ticks"
                      :key="'rt' + tick.y"
                      :x="ratingChart.PAD.left - 6"
                      :y="tick.y + 3"
                      text-anchor="end"
                    >{{ tick.text }}</text>
                    <text :x="ratingChart.PAD.left" :y="ratingChart.H - 5" text-anchor="start">较早</text>
                    <text :x="ratingChart.W - ratingChart.PAD.right" :y="ratingChart.H - 5" text-anchor="end">最近</text>
                  </g>
                  <path :d="ratingChart.area" fill="url(#msRatingFill)" />
                  <path :d="ratingChart.line" fill="none" stroke="#d75e2e" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
                  <circle :cx="ratingChart.last.x" :cy="ratingChart.last.y" r="4.5" fill="#100e0d" stroke="#d75e2e" stroke-width="2.2" />
                </svg>
                <div class="chart-foot">
                  <span>最近 <b class="cyan">{{ fmt(ratingChart.lastValue, 2) }}</b></span>
                  <span>均值 <b>{{ fmt(ratingChart.avg, 2) }}</b></span>
                  <span>最高 <b class="good">{{ fmt(ratingChart.max, 2) }}</b></span>
                  <span>最低 <b class="bad">{{ fmt(ratingChart.min, 2) }}</b></span>
                </div>
              </template>
              <div v-else class="mini-empty">近 30 场数据不足，暂无走势</div>
            </view>

            <view class="card panel chart-card">
              <div class="panel-head">
                <h3>官匹分数走势</h3>
                <span class="panel-sub">综合分（按场次先后）</span>
              </div>
              <template v-if="scoreChart">
                <svg class="line-chart" :viewBox="`0 0 ${scoreChart.W} ${scoreChart.H}`" role="img" aria-label="官匹分数走势">
                  <defs>
                    <linearGradient id="msScoreFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stop-color="#80a3c0" stop-opacity="0.3" />
                      <stop offset="100%" stop-color="#80a3c0" stop-opacity="0" />
                    </linearGradient>
                  </defs>
                  <g class="grid">
                    <line
                      v-for="tick in scoreChart.ticks"
                      :key="'s' + tick.y"
                      :x1="scoreChart.PAD.left"
                      :x2="scoreChart.W - scoreChart.PAD.right"
                      :y1="tick.y"
                      :y2="tick.y"
                    />
                  </g>
                  <g class="axis">
                    <text
                      v-for="tick in scoreChart.ticks"
                      :key="'st' + tick.y"
                      :x="scoreChart.PAD.left - 6"
                      :y="tick.y + 3"
                      text-anchor="end"
                    >{{ tick.text }}</text>
                    <text :x="scoreChart.PAD.left" :y="scoreChart.H - 5" text-anchor="start">较早</text>
                    <text :x="scoreChart.W - scoreChart.PAD.right" :y="scoreChart.H - 5" text-anchor="end">最近</text>
                  </g>
                  <path :d="scoreChart.area" fill="url(#msScoreFill)" />
                  <path :d="scoreChart.line" fill="none" stroke="#92b0c9" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
                  <circle :cx="scoreChart.last.x" :cy="scoreChart.last.y" r="4.5" fill="#100e0d" stroke="#92b0c9" stroke-width="2.2" />
                </svg>
                <div class="chart-foot">
                  <span>最近 <b class="blue">{{ fmtInt(scoreChart.lastValue) }}</b></span>
                  <span>均值 <b>{{ fmtInt(scoreChart.avg) }}</b></span>
                  <span>最高 <b class="good">{{ fmtInt(scoreChart.max) }}</b></span>
                  <span>最低 <b class="bad">{{ fmtInt(scoreChart.min) }}</b></span>
                </div>
              </template>
              <div v-else class="mini-empty">数据不足，暂无走势</div>
              <p class="chart-note">接口返回的日期序列与评分序列条数不一致，这里只按场次先后连线，不标具体日期。</p>
            </view>
          </template>

          <!-- 地图 -->
          <template v-else-if="tab === 'maps'">
            <view class="list-summary">
              <span>常用地图 <b>{{ maps.length }}</b> 张</span>
              <span v-if="maps.length">最常打 <b>{{ maps[0].name }}</b>（{{ maps[0].matches }} 场）</span>
            </view>
            <view v-if="!maps.length" class="state-card card">
              <span class="state-ic"><AppIcon name="map" :size="20" /></span>
              <p>暂无地图统计</p>
            </view>
            <view v-for="m in maps" :key="m.code" class="map-row card" :class="{ clickable: m.slug }" @click="openMap(m)">
              <div class="map-ic-wrap">
                <img v-if="mapIconOf(m)" class="map-ic" :src="mapIconOf(m)" :alt="m.name" />
                <span v-else class="map-ic fallback">{{ m.name.slice(0, 2) }}</span>
              </div>
              <div class="map-body">
                <div class="row-top">
                  <b class="row-name">{{ m.name }}</b>
                  <span v-if="!m.slug" class="legacy-tag">非现役</span>
                  <span class="row-sub">{{ m.matches }} 场 · {{ m.wins }} 胜 {{ m.losses }} 负</span>
                  <b class="wr" :class="toneForWinRate(m.win_rate)">{{ pct(m.win_rate, 0) }}</b>
                </div>
                <div class="wr-bar"><i :class="toneForWinRate(m.win_rate)" :style="{ width: (Number(m.win_rate) || 0) + '%' }"></i></div>
                <div class="map-meta">
                  <span>Rating <b>{{ fmt(m.rating, 2) }}</b></span>
                  <span>ADR <b>{{ fmt(m.adr, 1) }}</b></span>
                  <span>爆头率 <b>{{ m.hs_rate != null ? m.hs_rate + '%' : '—' }}</b></span>
                  <span>MVP <b>{{ fmtInt(m.mvp) }}</b></span>
                </div>
              </div>
              <AppIcon v-if="m.slug" name="chevron-right" :size="14" class="row-go" />
            </view>
          </template>

          <!-- 武器 -->
          <template v-else-if="tab === 'weapons'">
            <view class="list-summary">
              <span>击杀最多的武器 <b>Top {{ weapons.length }}</b></span>
              <span v-if="weapons.length">占比最高 <b>{{ weapons[0].name }}</b></span>
            </view>
            <view v-if="!weapons.length" class="state-card card">
              <span class="state-ic"><AppIcon name="weapon" :size="20" /></span>
              <p>暂无武器统计</p>
            </view>
            <view v-for="(w, idx) in weapons" :key="w.name" class="weapon-row card" :class="{ clickable: w.slug }" @click="openWeapon(w)">
              <span class="weapon-rank">{{ idx + 1 }}</span>
              <div class="weapon-ic-wrap">
                <img v-if="weaponIconOf(w)" class="weapon-ic" :src="weaponIconOf(w)" :alt="w.name" />
                <span v-else class="weapon-ic fallback">{{ w.name.slice(0, 2) }}</span>
              </div>
              <div class="weapon-body">
                <div class="row-top">
                  <b class="row-name">{{ w.name }}</b>
                  <span class="row-sub">{{ fmtInt(w.matches) }} 场使用</span>
                  <b class="kills">{{ fmtInt(w.kills) }}<small> 杀</small></b>
                </div>
                <div class="kill-bar"><i :style="{ width: Math.max(4, Math.round((Number(w.kills) / Number(weapons[0].kills || 1)) * 100)) + '%' }"></i></div>
                <div class="map-meta">
                  <span>爆头率 <b>{{ w.hs_rate != null ? w.hs_rate + '%' : '—' }}</b></span>
                  <span>爆头 <b>{{ fmtInt(w.headshots) }}</b></span>
                </div>
              </div>
              <AppIcon v-if="w.slug" name="chevron-right" :size="14" class="row-go" />
            </view>
          </template>

          <view class="foot-actions">
            <button class="ghost-btn" type="button" @click="refresh"><AppIcon name="refresh" :size="13" />刷新数据</button>
            <button class="ghost-btn" type="button" @click="openBindForm"><AppIcon name="edit" :size="13" />更换账号</button>
            <button class="ghost-btn danger" type="button" @click="unbind"><AppIcon name="trash" :size="13" />解除绑定</button>
          </view>

          <RelatedBar title="继续逛" :items="related" />
        </template>
      </template>
    </template>

    <!-- 其他平台接入状态 -->
    <div class="section-head">
      <h3 class="section-title">完美平台 · 5EPlay 接入状态</h3>
    </div>
    <view v-for="p in PLATFORMS" :key="p.key" class="plat-card card">
      <div class="plat-head">
        <span class="plat-badge" :class="p.tone">{{ p.badge }}</span>
        <div class="grow">
          <b>{{ p.name }}</b>
          <small>{{ p.full }}</small>
        </div>
        <span class="plat-state">{{ p.state }}</span>
      </div>
      <p v-for="(line, i) in p.lines" :key="i" class="plat-line">{{ line }}</p>
      <div class="plat-feats">
        <span v-for="f in p.features" :key="f"><AppIcon name="info" :size="11" />{{ f }}<em>待授权</em></span>
      </div>
    </view>

    <p class="page-note">
      官匹数据来源：{{ data?.source || '完美世界电竞 · 官匹数据中心（api.wmpvp.com）' }}。
      {{ data?.source_note || '内容为 CS2 官方匹配近期约 100 场统计，不含完美平台 / 5EPlay 对局；数据不带日期标签，刷新时间见页面顶部。' }}
      <template v-if="data?.checked_at">本次查询：{{ data.checked_at }}。</template>
    </p>
  </view>
</template>

<style scoped>
.ms-page { display: flex; flex-direction: column; gap: 12px; }

/* 绑定卡 */
.bind-card { position: relative; overflow: hidden; padding: 16px 14px 14px; display: flex; flex-direction: column; gap: 12px; }
.bind-glow { position: absolute; right: -40px; top: -50px; width: 150px; height: 150px; background: radial-gradient(circle, rgba(201, 65, 11, 0.28), transparent 70%); pointer-events: none; }
.bind-head { display: flex; gap: 11px; align-items: flex-start; position: relative; }
.bind-ic { width: 42px; height: 42px; border-radius: 13px; display: flex; align-items: center; justify-content: center; color: #110f0e; background: #e97141; box-shadow: none; flex-shrink: 0; }
.bind-head h2 { margin: 0; font-size: 15px; font-weight: 750; }
.bind-head p { margin: 4px 0 0; font-size: 11px; line-height: 1.55; color: var(--muted); }
.bind-field { display: flex; gap: 8px; position: relative; }
.bind-input { flex: 1; min-width: 0; height: 42px; border-radius: 12px; border: 1px solid var(--line-strong); background: var(--panel-2); color: var(--text); padding: 0 12px; font-size: 12.5px; outline: none; }
.bind-input:focus { border-color: rgba(201, 65, 11, 0.55); box-shadow: none; }
.bind-input::placeholder { color: #5e7181; }
.bind-btn { flex-shrink: 0; height: 42px; padding: 0 14px; border: 0; border-radius: 12px; background: #dd6637; color: #141210; font-size: 12.5px; font-weight: 750; }
.bind-btn:disabled { opacity: 0.6; }
.bind-error { margin: -4px 0 0; font-size: 11px; line-height: 1.5; color: #f39f96; }
.bind-cancel { display: flex; align-items: center; gap: 10px; font-size: 11px; color: var(--muted); }
.bind-tips { margin: 0; padding: 10px 10px 10px 26px; list-style: disc; display: flex; flex-direction: column; gap: 5px; font-size: 10.5px; line-height: 1.55; color: var(--muted); background: rgba(255, 255, 255, 0.025); border: 1px dashed var(--line); border-radius: 12px; }
.bind-tips b { color: var(--text-2); font-weight: 650; }
.bind-tips code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10px; color: var(--accent); }

/* 玩家卡 */
.hero-card { padding: 14px; display: flex; flex-direction: column; gap: 13px; background: linear-gradient(155deg, rgba(201, 65, 11, 0.1), var(--panel) 46%); }
.hero-top { display: flex; align-items: center; gap: 11px; }
.avatar-wrap { width: 56px; height: 56px; border-radius: 50%; padding: 2px; background: linear-gradient(140deg, #e97141, rgba(128, 163, 192, 0.5)); flex-shrink: 0; }
.avatar { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; display: block; background: #2c2824; }
.avatar.fallback { display: flex; align-items: center; justify-content: center; font-size: 22px; font-weight: 800; color: #141210; background: #e97141; }
.hero-info { flex: 1; min-width: 0; }
.hero-name { display: flex; align-items: center; gap: 7px; }
.hero-name b { font-size: 16px; font-weight: 780; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 150px; }
.src-pill { display: inline-flex; align-items: center; gap: 4px; font-size: 9.5px; font-weight: 700; padding: 2px 7px; border-radius: 5px; color: var(--accent); background: var(--accent-soft); border: 1px solid rgba(201, 65, 11, 0.28); flex-shrink: 0; }
.src-pill i { width: 5px; height: 5px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 6px var(--accent); }
.hero-sub { margin-top: 3px; font-size: 10.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hero-id { margin-top: 2px; font-size: 10px; color: #5c6f7f; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; letter-spacing: 0.02em; }
.hero-change { flex-shrink: 0; display: inline-flex; align-items: center; gap: 3px; height: 28px; padding: 0 9px; border-radius: 9px; border: 1px solid var(--line-strong); background: rgba(255, 255, 255, 0.04); color: var(--text-2); font-size: 10.5px; font-weight: 600; }
.hero-score { display: flex; align-items: stretch; padding: 10px 4px 2px; border-top: 1px solid var(--line); }
.score-block { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 3px; min-width: 0; }
.score-block span { font-size: 10px; color: var(--muted); }
.score-block b { font-size: 17px; font-weight: 800; letter-spacing: 0.01em; }
.score-divider { width: 1px; background: var(--line); margin: 2px 0; }

/* 状态卡 */
.state-card { padding: 26px 16px; display: flex; flex-direction: column; align-items: center; gap: 7px; text-align: center; }
.state-card p { margin: 0; font-size: 13px; font-weight: 650; color: var(--text); line-height: 1.5; }
.state-card small { font-size: 10.5px; color: var(--muted); line-height: 1.55; }
.state-ic { width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center; justify-content: center; background: var(--panel-2); color: var(--accent); margin-bottom: 3px; }
.error-card .state-ic { color: var(--amber); }
.spinner { width: 26px; height: 26px; border-radius: 50%; border: 2.5px solid rgba(201, 65, 11, 0.2); border-top-color: var(--accent); animation: ms-spin 0.8s linear infinite; }
@keyframes ms-spin { to { transform: rotate(360deg); } }
.retry-btn { margin-top: 6px; display: inline-flex; align-items: center; gap: 5px; height: 32px; padding: 0 14px; border-radius: 10px; border: 0; background: var(--accent); color: #141210; font-size: 11.5px; font-weight: 700; }

/* 分段 */
.seg { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; padding: 4px; background: var(--panel); border: 1px solid var(--line); border-radius: 14px; }
.seg-btn { display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 32px; border: 0; border-radius: 10px; background: transparent; color: var(--muted); font-size: 12px; font-weight: 650; }
.seg-btn.on { background: linear-gradient(135deg, rgba(201, 65, 11, 0.22), rgba(201, 65, 11, 0.08)); color: #efa385; box-shadow: none; }

/* KPI */
.kpi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.kpi-card { padding: 11px 9px 10px !important; display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.kpi-card span { font-size: 10px; color: var(--muted); font-weight: 600; letter-spacing: 0.02em; }
.kpi-card b { font-size: 19px; font-weight: 800; letter-spacing: 0.01em; line-height: 1.15; }
.kpi-card small { font-size: 9px; color: #677c8e; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cyan { color: #e77548; }
.blue { color: #9db8ce; }
.good { color: var(--green); }
.bad { color: var(--red); }
.mid { color: var(--amber); }

/* 面板 */
.panel { padding: 13px 13px 14px; display: flex; flex-direction: column; gap: 11px; }
.panel-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.panel-head h3 { margin: 0; font-size: 13.5px; font-weight: 750; }
.panel-sub { font-size: 10px; color: var(--muted); white-space: nowrap; }
.kill-row { display: flex; align-items: center; padding: 4px 0 2px; }
.kill-row div { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px; }
.kill-row b { font-size: 19px; font-weight: 800; }
.kill-row span { font-size: 10px; color: var(--muted); }
.kill-row i { width: 1px; height: 26px; background: var(--line); }
.multi-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 7px; }
.multi-chip { display: flex; align-items: baseline; justify-content: center; gap: 4px; height: 34px; line-height: 34px; border-radius: 10px; background: var(--panel-2); border: 1px solid var(--line); font-size: 10.5px; color: var(--muted); }
.multi-chip b { font-size: 14px; font-weight: 800; color: var(--amber); }

.trait-row { display: flex; flex-direction: column; gap: 5px; }
.trait-label { display: flex; justify-content: space-between; align-items: baseline; font-size: 11px; color: var(--muted); }
.trait-label b { font-size: 12px; font-weight: 750; color: var(--text); }
.trait-bar { height: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.06); overflow: hidden; }
.trait-bar i { display: block; height: 100%; border-radius: 5px; background: #bf4e22; min-width: 3px; }
.trait-bar i.amber { background: #bf8e3a; }
.trait-bar i.blue { background: #5f8cb0; }
.trait-bar i.purple { background: #7da1bf; }

/* 趋势图 */
.chart-card { gap: 8px; }
.line-chart { width: 100%; height: auto; display: block; }
.grid line { stroke: rgba(255, 255, 255, 0.06); stroke-width: 1; }
.axis text { fill: #698092; font-size: 9px; font-weight: 550; }
.chart-foot { display: flex; justify-content: space-between; gap: 6px; padding-top: 6px; border-top: 1px solid var(--line); font-size: 10.5px; color: var(--muted); }
.chart-foot b { font-weight: 750; color: var(--text); margin-left: 2px; }
.chart-note { margin: 2px 0 0; font-size: 9.5px; line-height: 1.5; color: #627788; }
.mini-empty { padding: 24px 0; text-align: center; font-size: 11px; color: var(--muted); }

/* 地图 / 武器 列表 */
.list-summary { display: flex; justify-content: space-between; gap: 8px; padding: 0 2px; font-size: 10.5px; color: var(--muted); }
.list-summary b { color: var(--text); font-weight: 700; }
.map-row { display: flex; gap: 10px; padding: 10px 11px; align-items: center; }
.map-ic-wrap { width: 42px; height: 42px; flex-shrink: 0; border-radius: 11px; overflow: hidden; background: var(--panel-2); }
.map-ic { width: 100%; height: 100%; object-fit: cover; display: block; }
.map-ic.fallback { display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 700; color: var(--muted); text-align: center; line-height: 1.2; padding: 2px; }
.map-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.row-top { display: flex; align-items: baseline; gap: 5px; min-width: 0; }
.row-name { font-size: 12.5px; font-weight: 750; white-space: nowrap; }
.legacy-tag { font-size: 8.5px; padding: 1px 4px; border-radius: 5px; color: #94a4b2; background: rgba(255, 255, 255, 0.06); flex-shrink: 0; }
.row-sub { font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex: 1; }
.wr { font-size: 12.5px; font-weight: 800; margin-left: auto; flex-shrink: 0; }
.wr-bar { height: 4px; border-radius: 5px; background: rgba(255, 255, 255, 0.06); overflow: hidden; }
.wr-bar i { display: block; height: 100%; border-radius: 5px; background: var(--green); min-width: 2px; }
.wr-bar i.mid { background: var(--amber); }
.wr-bar i.bad { background: var(--red); }
.map-meta { display: flex; gap: 9px; font-size: 9.5px; color: #698092; flex-wrap: wrap; }
.map-meta b { color: var(--text-2); font-weight: 700; margin-left: 1px; }

.weapon-row { display: flex; gap: 9px; padding: 9px 11px; align-items: center; }
.weapon-rank { width: 16px; flex-shrink: 0; text-align: center; font-size: 11px; font-weight: 800; color: #5e7181; }
.weapon-ic-wrap { width: 48px; height: 36px; flex-shrink: 0; border-radius: 9px; background: var(--panel-2); overflow: hidden; }
.weapon-ic { width: 100%; height: 100%; object-fit: contain; display: block; padding: 2px; }
.weapon-ic.fallback { display: flex; align-items: center; justify-content: center; font-size: 10px; color: var(--muted); font-weight: 650; }
.weapon-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.weapon-body .kills { margin-left: auto; flex-shrink: 0; font-size: 14px; font-weight: 800; color: var(--text); }
.weapon-body .kills small { font-size: 9px; font-weight: 550; color: var(--muted); }
.kill-bar { height: 4px; border-radius: 5px; background: rgba(255, 255, 255, 0.06); overflow: hidden; }
.kill-bar i { display: block; height: 100%; border-radius: 5px; background: #c99d51; }

/* 底部操作 */
.foot-actions { display: flex; gap: 7px; padding-top: 2px; }
.ghost-btn { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 34px; padding: 0 8px; border-radius: 11px; border: 1px solid var(--line-strong); background: rgba(255, 255, 255, 0.03); color: var(--text-2); font-size: 11px; font-weight: 600; white-space: nowrap; }
.ghost-btn.danger { color: #f39f96; border-color: rgba(239, 121, 108, 0.3); }

/* 其他平台 */
.section-head { display: flex; align-items: center; justify-content: space-between; margin-top: 4px; }
.section-title { margin: 0; font-size: 13px; font-weight: 750; letter-spacing: 0.01em; }
.plat-card { padding: 13px; display: flex; flex-direction: column; gap: 8px; }
.plat-head { display: flex; align-items: center; gap: 9px; }
.plat-badge { width: 34px; height: 34px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 10.5px; font-weight: 800; flex-shrink: 0; }
.plat-badge.amber { color: #33250c; background: #e6c284; }
.plat-badge.cyan { color: #141210; background: #ed8d67; }
.plat-head b { display: block; font-size: 13px; font-weight: 750; }
.plat-head small { display: block; margin-top: 1px; font-size: 9.5px; color: var(--muted); }
.plat-state { margin-left: auto; flex-shrink: 0; font-size: 9.5px; font-weight: 650; padding: 3px 8px; border-radius: 5px; color: #aab7c1; background: rgba(255, 255, 255, 0.05); border: 1px solid var(--line); white-space: nowrap; }
.plat-line { margin: 0; font-size: 10.5px; line-height: 1.6; color: var(--muted); }
.plat-feats { display: flex; flex-wrap: wrap; gap: 6px; }
.plat-feats span { display: inline-flex; align-items: center; gap: 3px; padding: 3px 7px; border-radius: 8px; background: rgba(255, 255, 255, 0.03); border: 1px dashed var(--line); font-size: 9.5px; color: #90a1ae; }
.plat-feats em { font-style: normal; margin-left: 2px; font-size: 8.5px; color: #677c8e; }

.page-note { margin: 2px 2px 0; font-size: 9.5px; line-height: 1.6; color: #5e7181; }
.map-row.clickable, .weapon-row.clickable { cursor: pointer; transition: border-color 0.16s, transform 0.14s; }
.map-row.clickable:active, .weapon-row.clickable:active { transform: translateY(1px); border-color: var(--line-strong); }
.row-go { flex-shrink: 0; color: var(--faint); }
</style>
