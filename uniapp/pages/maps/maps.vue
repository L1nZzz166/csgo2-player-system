<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import VideoModal from '../../components/VideoModal.vue'
import { assetUrl, getMapUtilities } from '../../api/request'
import { syncQuery } from '../../utils/route'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const error = ref('')
const maps = ref([])
const highlightNote = ref('')
const videoNote = ref('')
const selectedSlug = ref(props.query.map || '')
const activeCalloutId = ref(props.query.spot || '')
const activeHighlightId = ref('')
const bigRef = ref(null)

// ---- 实战高光视频（B 站，页内播放）----
const videoOpen = ref(false)

// ---- 复盘动效播放状态 ----
const progress = ref(0)
const playing = ref(false)
let rafId = 0
let playStart = 0
let playFrom = 0
const reducedMotion = typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches

const sortedMaps = computed(() => maps.value.slice().sort((a, b) => Number(b.match_count) - Number(a.match_count)))
const selected = computed(() => sortedMaps.value.find((item) => item.slug === selectedSlug.value) || sortedMaps.value[0] || null)
const maxCount = computed(() => Math.max(1, ...maps.value.map((item) => Number(item.match_count) || 0)))

const callouts = computed(() => selected.value?.callouts || [])
const activeCallout = computed(() => callouts.value.find((c) => c.id === activeCalloutId.value) || callouts.value[0] || null)
const activeCalloutIndex = computed(() => callouts.value.findIndex((c) => c.id === activeCallout.value?.id))
const highlights = computed(() => activeCallout.value?.highlights || [])
const activeHighlight = computed(() => highlights.value.find((h) => h.id === activeHighlightId.value) || highlights.value[0] || null)
const videoFor = computed(() => activeHighlight.value?.video || null)
const mapHighlights = computed(() => {
  const list = []
  callouts.value.forEach((c, idx) => {
    ;(c.highlights || []).forEach((h) => {
      list.push({ ...h, calloutId: c.id, calloutName: c.name, calloutIndex: idx + 1 })
    })
  })
  return list
})

const stepCount = computed(() => activeHighlight.value?.steps?.length || 0)
const activeStep = computed(() => {
  if (!stepCount.value) return -1
  if (progress.value >= 1) return stepCount.value - 1
  return Math.min(stepCount.value - 1, Math.floor(progress.value * stepCount.value))
})
const progressPct = computed(() => Math.round(progress.value * 1000) / 10)

// ---- 坐标：点位坐标为雷达图上的归一化位置，锦集里的轨迹是相对点位的偏移 ----
function clampPos(v) {
  return Math.max(0.09, Math.min(0.91, v))
}
function absPos(dx, dy) {
  const c = activeCallout.value
  return { x: clampPos((c?.x ?? 0.5) + Number(dx || 0)), y: clampPos((c?.y ?? 0.5) + Number(dy || 0)) }
}
function pathPos(path, p) {
  if (!path?.length) return { x: 0, y: 0 }
  if (p <= path[0][0]) return { x: path[0][1], y: path[0][2] }
  for (let i = 1; i < path.length; i += 1) {
    const [t1, x1, y1] = path[i]
    const [t0, x0, y0] = path[i - 1]
    if (p <= t1) {
      const f = t1 === t0 ? 1 : (p - t0) / (t1 - t0)
      return { x: x0 + (x1 - x0) * f, y: y0 + (y1 - y0) * f }
    }
  }
  const last = path[path.length - 1]
  return { x: last[1], y: last[2] }
}

const killedTargets = computed(() => {
  const set = new Set()
  const h = activeHighlight.value
  if (!h) return set
  ;(h.events || []).forEach((ev) => {
    if (ev.type === 'kill' && progress.value >= ev.t) set.add(ev.target)
  })
  return set
})
const liveActors = computed(() => {
  const h = activeHighlight.value
  if (!h) return []
  return (h.actors || []).map((actor, idx) => {
    const pos = pathPos(actor.path || [], progress.value)
    const at = absPos(pos.x, pos.y)
    // 靠近左右边缘时改对齐方式，避免名字被裁掉
    const anchor = at.x < 0.18 ? 'start' : (at.x > 0.82 ? 'end' : 'middle')
    const labelX = anchor === 'start' ? 3 : (anchor === 'end' ? -3 : 0)
    return {
      idx,
      side: actor.side || 'enemy',
      label: actor.label || '',
      x: at.x,
      y: at.y,
      anchor,
      labelX,
      alive: !killedTargets.value.has(idx),
    }
  })
})
const liveEvents = computed(() => {
  const h = activeHighlight.value
  if (!h) return []
  const list = []
  ;(h.events || []).forEach((ev, idx) => {
    if (progress.value < ev.t) return
    const age = progress.value - ev.t
    // 闪光 / 手雷是短时爆发，烟雾 / 火 / 击杀标记保留到复盘结束
    if ((ev.type === 'flash' || ev.type === 'he') && age > 0.16) return
    const at = absPos(ev.x, ev.y)
    list.push({ key: `${h.id}-${idx}`, type: ev.type, x: at.x, y: at.y, age })
  })
  return list
})

// ---- 播放控制 ----
function stop() {
  if (rafId) {
    cancelAnimationFrame(rafId)
    rafId = 0
  }
  playing.value = false
}
function tick(now) {
  if (!playing.value) return
  const h = activeHighlight.value
  if (!h) {
    stop()
    return
  }
  const dur = Number(h.duration) || 8000
  const next = playFrom + ((now - playStart) / dur) * (1 - playFrom)
  if (next >= 1) {
    progress.value = 1
    stop()
    return
  }
  progress.value = Math.max(0, next)
  rafId = requestAnimationFrame(tick)
}
function play(from) {
  const h = activeHighlight.value
  if (!h) return
  stop()
  if (typeof from === 'number') progress.value = from
  if (progress.value >= 1) progress.value = 0
  if (reducedMotion) {
    progress.value = 1
    return
  }
  playFrom = progress.value
  playStart = performance.now()
  playing.value = true
  rafId = requestAnimationFrame(tick)
}
function togglePlay() {
  if (playing.value) {
    stop()
  } else {
    if (progress.value >= 1) progress.value = 0
    play()
  }
}
function replay() {
  stop()
  progress.value = 0
  nextTick(() => play(0))
}
function seek(event) {
  const el = event.currentTarget
  const rect = el.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / Math.max(1, rect.width)))
  stop()
  progress.value = ratio
}

// ---- 选择地图 / 点位 / 锦集 ----
function syncUrl() {
  syncQuery('/pages/maps/maps', {
    map: selected.value?.slug || '',
    spot: activeCallout.value?.id || '',
  })
}
function scrollToBig() {
  nextTick(() => {
    const el = bigRef.value
    if (el && el.scrollIntoView) {
      try {
        el.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' })
      } catch (err) {
        el.scrollIntoView()
      }
    }
  })
}
function startFirstOf(callout, autoplay = false) {
  const first = (callout?.highlights || [])[0]
  activeCalloutId.value = callout?.id || ''
  activeHighlightId.value = first?.id || ''
  stop()
  progress.value = 0
  if (autoplay && first) nextTick(() => play(0))
}
function pickMap(slug) {
  if (selectedSlug.value === slug) {
    scrollToBig()
    return
  }
  selectedSlug.value = slug
  videoOpen.value = false
  startFirstOf(callouts.value[0], false)
  syncUrl()
  scrollToBig()
}
function selectCallout(id, opts = {}) {
  const c = callouts.value.find((x) => x.id === id)
  if (!c) return
  startFirstOf(c, false)
  syncUrl()
  if (opts.open) {
    openVideo((c.highlights || [])[0])
  }
  if (opts.scroll) scrollToBig()
}
// 点击点位 / 条目 / 播放按钮 → 直接打开该锦集的 B 站实战高光视频
function openVideo(h) {
  if (h) {
    const c = callouts.value.find((x) => (x.highlights || []).some((y) => y.id === h.id))
    if (c) {
      activeCalloutId.value = c.id
      activeHighlightId.value = h.id
    }
  }
  if (!activeHighlight.value?.video) return
  stop()
  progress.value = 0
  videoOpen.value = true
  syncUrl()
}
function closeVideo() {
  videoOpen.value = false
}
function selectHighlight(h) {
  if (!h) return
  const c = callouts.value.find((x) => (x.highlights || []).some((y) => y.id === h.id))
  if (!c) return
  activeCalloutId.value = c.id
  activeHighlightId.value = h.id
  stop()
  progress.value = 0
  syncUrl()
  scrollToBig()
  if (h.video) videoOpen.value = true
}

function width(count) {
  return `${Math.max(8, Math.round((Number(count) / maxCount.value) * 100))}%`
}

// ---- 加载 ----
async function load() {
  loading.value = true
  error.value = ''
  stop()
  try {
    const data = await getMapUtilities()
    maps.value = data?.items || []
    highlightNote.value = data?.highlight_note || ''
    videoNote.value = data?.video_note || ''
    const wantMap = props.query.map
    selectedSlug.value = maps.value.some((m) => m.slug === wantMap)
      ? wantMap
      : (sortedMaps.value[0]?.slug || maps.value[0]?.slug || '')
    const wantSpot = callouts.value.find((c) => c.id === props.query.spot)
    startFirstOf(wantSpot || callouts.value[0], false)
    syncUrl()
    if (wantSpot) {
      scrollToBig()
      // 从点位道具页带 play=1 跳来：直接播放该点位锦集的实战高光视频
      if (props.query.play === '1') {
        nextTick(() => openVideo((wantSpot.highlights || [])[0]))
      }
    }
  } catch (err) {
    error.value = err?.message || '地图数据加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
onUnmounted(stop)
</script>

<template>
  <view class="page inner maps-page">
    <PageHeader title="地图图池" subtitle="8 张现役地图 · 点位标注与选手实战高光视频">
      <template #right>
        <button
          class="btn small ghost map-util-btn"
          type="button"
          @click="nav('/pages/mapspots/mapspots' + (selectedSlug ? `?map=${selectedSlug}` : ''))"
        >
          <AppIcon name="pin" :size="13" /> 点位道具
        </button>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton section-skeleton"></view>
      <view class="map-grid">
        <view v-for="n in 8" :key="n" class="skeleton map-tile-skeleton"></view>
      </view>
      <view class="skeleton map-hero-skeleton"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else-if="selected">
      <!-- ① 全部地图（网格在上） -->
      <view class="section-head first">
        <view>
          <h3 class="section-title">全部地图</h3>
          <div class="section-sub">点击卡片切换下方大图 · 按出场次数排序</div>
        </view>
        <span class="section-count">{{ sortedMaps.length }} 张</span>
      </view>
      <view class="map-grid">
        <button
          v-for="item in sortedMaps"
          :key="item.slug"
          class="map-tile"
          :class="{ on: item.slug === selected.slug }"
          type="button"
          :aria-pressed="item.slug === selected.slug"
          @click="pickMap(item.slug)"
        >
          <span class="mt-ic"><img :src="assetUrl(item.icon)" :alt="item.label" loading="lazy" /></span>
          <span class="mt-body">
            <span class="mt-name"><b>{{ item.label }}</b><em>{{ item.name_cn }}</em></span>
            <small>{{ item.match_count }} 场 · {{ item.highlight_count }} 条锦集</small>
            <span class="mt-bar">
              <i :style="{ width: width(item.match_count), background: item.accent || 'var(--accent)' }"></i>
            </span>
          </span>
        </button>
      </view>

      <!-- ② 大体图（雷达 + 点位标注 + 复盘动效） -->
      <view ref="bigRef" class="big-map" :style="{ '--m-accent': selected.accent || '#ff5a1f' }">
        <view class="bm-head">
          <img class="bm-icon" :src="assetUrl(selected.icon)" :alt="selected.label" />
          <view class="bm-title-wrap">
            <div class="bm-title">{{ selected.label }} <span>{{ selected.name_cn }}</span></div>
            <div class="bm-sub">{{ selected.note }}</div>
          </view>
          <view class="bm-stats">
            <div class="bm-stat"><b>{{ selected.match_count }}</b><small>出场</small></div>
            <i></i>
            <div class="bm-stat"><b>{{ selected.callout_count }}</b><small>点位</small></div>
          </view>
        </view>

        <view class="radar-stage">
          <img class="radar-img" :src="assetUrl(selected.radar)" :alt="`${selected.label} 地图雷达`" />

          <!-- 点位标注：每个点位都可点，点一下即播放该处的实战高光视频 -->
          <button
            v-for="(c, idx) in callouts"
            :key="c.id"
            class="spot"
            :class="{ on: c.id === activeCallout?.id }"
            :style="{ left: `${c.x * 100}%`, top: `${c.y * 100}%` }"
            type="button"
            :aria-label="`${c.name}：${(c.highlights || []).length} 条选手操作锦集，点击播放实战高光视频`"
            :aria-pressed="c.id === activeCallout?.id"
            @click="selectCallout(c.id, { open: true })"
          >
            <span class="spot-dot">{{ idx + 1 }}</span>
            <span v-if="(c.highlights || []).length" class="spot-badge" aria-hidden="true">▶</span>
          </button>

          <!-- 复盘动效：选手 / 队友 / 对手圆点 + 道具与击杀标记 -->
          <svg
            v-if="activeHighlight"
            class="replay-layer"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <g v-for="ev in liveEvents" :key="ev.key">
              <template v-if="ev.type === 'smoke'">
                <circle :cx="ev.x * 100" :cy="ev.y * 100" r="7.4" class="fx fx-smoke" />
                <circle :cx="ev.x * 100" :cy="ev.y * 100" r="3.6" class="fx fx-smoke-core" />
              </template>
              <template v-else-if="ev.type === 'molotov'">
                <circle :cx="ev.x * 100" :cy="ev.y * 100" r="6" class="fx fx-fire" />
                <circle :cx="ev.x * 100" :cy="ev.y * 100" r="2.2" class="fx fx-fire-core" />
              </template>
              <circle v-else-if="ev.type === 'flash'" :cx="ev.x * 100" :cy="ev.y * 100" r="8" class="fx fx-flash" />
              <circle v-else-if="ev.type === 'he'" :cx="ev.x * 100" :cy="ev.y * 100" r="5.4" class="fx fx-he" />
              <g v-else-if="ev.type === 'kill'" :transform="`translate(${ev.x * 100}, ${ev.y * 100})`" class="fx fx-kill">
                <circle r="3.5" />
                <path d="M-2.1 -2.1 L2.1 2.1 M2.1 -2.1 L-2.1 2.1" />
              </g>
            </g>

            <template v-for="a in liveActors" :key="a.idx">
              <g
                v-if="a.alive"
                :transform="`translate(${a.x * 100}, ${a.y * 100})`"
                class="actor"
                :class="a.side"
              >
                <circle v-if="a.side === 'star'" r="6" class="actor-halo" />
                <circle r="2.5" class="actor-dot" />
                <text :x="a.labelX" y="-4.2" :text-anchor="a.anchor" class="actor-label">{{ a.label }}</text>
              </g>
            </template>
          </svg>

          <span class="radar-hint"><AppIcon name="pin" :size="10" /> 点击编号点位，播放该处实战高光</span>
        </view>

        <!-- 复盘播放条 -->
        <view v-if="activeHighlight" class="replay-panel">
          <view class="rp-head">
            <button class="rp-main" type="button" :aria-label="playing ? '暂停复盘' : '播放复盘'" @click="togglePlay">
              <span v-if="playing" class="pause-ic" aria-hidden="true"><i></i><i></i></span>
              <AppIcon v-else name="play" :size="11" />
              {{ playing ? '暂停' : (progress >= 1 ? '重播' : '播放复盘') }}
            </button>
            <view class="rp-caption">
              <span class="rp-step">{{ activeStep + 1 }}/{{ stepCount }}</span>
              <b>{{ activeHighlight.steps[activeStep] }}</b>
            </view>
          </view>
          <view
            class="rp-track"
            role="slider"
            aria-label="复盘进度"
            :aria-valuemin="0"
            :aria-valuemax="100"
            :aria-valuenow="progressPct"
            @click="seek"
          >
            <i class="rp-fill" :style="{ width: `${progressPct}%` }"></i>
            <i class="rp-knob" :style="{ left: `${progressPct}%` }"></i>
          </view>
          <view class="rp-foot">
            <span><AppIcon name="info" :size="10" /> 战术复盘动效 · 非赛事录像</span>
            <view class="rp-links">
              <button class="rp-link rp-video" type="button" @click="openVideo(activeHighlight)">
                <AppIcon name="play" :size="9" /> 看实战视频
              </button>
              <button class="rp-link" type="button" @click="nav(`/pages/mapspots/mapspots?map=${selected.slug}`)">
                点位道具 <AppIcon name="arrow-right" :size="10" />
              </button>
            </view>
          </view>
        </view>

        <!-- 点位切换 -->
        <view class="callout-tabs" role="tablist" aria-label="地图点位">
          <button
            v-for="(c, idx) in callouts"
            :key="c.id"
            class="callout-tab"
            :class="{ on: c.id === activeCallout?.id }"
            type="button"
            role="tab"
            :aria-selected="c.id === activeCallout?.id"
            @click="selectCallout(c.id)"
          >
            <i>{{ idx + 1 }}</i>{{ c.name }}
          </button>
        </view>
      </view>

      <!-- ③ 当前锦集详情 -->
      <view v-if="activeHighlight" class="hl-card">
        <view class="hl-head">
          <TeamLogo :name="activeHighlight.team" :size="36" />
          <view class="hl-who">
            <div class="hl-player">{{ activeHighlight.player }} <span>{{ activeHighlight.role }}</span></div>
            <div class="hl-team">{{ activeHighlight.team }} · {{ activeHighlight.tag }} · {{ activeHighlight.weapon }}</div>
          </view>
          <span class="hl-loc">{{ activeCalloutIndex + 1 }}. {{ activeCallout?.name }}</span>
        </view>

        <div class="hl-title">{{ activeHighlight.title }}</div>
        <p class="hl-situation">{{ activeHighlight.situation }}</p>

        <!-- 主操作：页内直接播放 B 站真实实战高光视频 -->
        <button
          v-if="activeHighlight.video"
          class="hl-play"
          type="button"
          :aria-label="`播放 ${activeHighlight.player} 的实战高光视频：${activeHighlight.video.title}`"
          @click="openVideo(activeHighlight)"
        >
          <span class="hl-play-ic"><AppIcon name="play" :size="13" /></span>
          <span class="hl-play-body">
            <b>播放实战高光视频</b>
            <small>B站 · {{ activeHighlight.video.author }} · {{ activeHighlight.video.duration_text }} · {{ activeHighlight.video.title }}</small>
          </span>
          <AppIcon name="arrow-right" :size="13" />
        </button>

        <view class="hl-steps">
          <view
            v-for="(step, i) in activeHighlight.steps"
            :key="i"
            class="hl-step"
            :class="{ on: i === activeStep }"
          >
            <i>{{ i + 1 }}</i><span>{{ step }}</span>
          </view>
        </view>

        <view class="hl-foot">
          <span>{{ activeCallout?.name }} · 文字复盘 + 实战视频</span>
          <button class="hl-again" type="button" @click="replay"><AppIcon name="refresh" :size="11" /> 重播复盘动效</button>
        </view>
      </view>

      <!-- ④ 本图全部锦集 -->
      <view class="section-head">
        <view>
          <h3 class="section-title">本图选手操作锦集</h3>
          <div class="section-sub">{{ selected.label }} · {{ callouts.length }} 个点位 · 点击条目直接播放 B 站实战高光</div>
        </view>
        <span class="section-count">{{ mapHighlights.length }} 条</span>
      </view>
      <view class="hl-list">
        <button
          v-for="h in mapHighlights"
          :key="h.id"
          class="hl-row"
          :class="{ on: h.id === activeHighlight?.id }"
          type="button"
          @click="selectHighlight(h)"
        >
          <i class="hl-num">{{ h.calloutIndex }}</i>
          <span class="hl-row-body">
            <b>{{ h.player }}<em>{{ h.title }}</em></b>
            <small>{{ h.calloutName }} · {{ h.tag }} · {{ h.team }} · B站视频 {{ h.video?.duration_text || '' }}</small>
          </span>
          <AppIcon name="play" :size="12" />
        </button>
      </view>

      <div class="maps-foot">
        {{ videoNote || highlightNote || '锦集挂载 B 站真实实战高光视频（第三方 UP 主投稿剪辑，非本段复盘对应录像）；文字 / 动效复盘为示意推演，地图图标与雷达图来自 CS2 官方风格素材，仅用于课程项目演示。' }}
      </div>

      <!-- 实战高光视频弹层：点击点位 / 条目后页内直接播放 B 站视频 -->
      <VideoModal
        v-if="videoOpen && videoFor"
        :video="videoFor"
        :who="`${activeHighlight?.player || ''} · ${activeCallout?.name || ''}`"
        tag="B站实战高光"
        note="第三方实战剪辑，非本段复盘对应录像"
        :show-replay="true"
        @close="closeVideo"
        @replay="closeVideo(); replay()"
      />
    </template>
  </view>
</template>

<style scoped>
.maps-page { padding-top: env(safe-area-inset-top); }
.maps-page .page-head { margin-bottom: 4px; }
.map-util-btn { display: inline-flex; align-items: center; gap: 4px; color: var(--accent); background: var(--accent-soft); border: 1px solid rgba(255, 90, 31, 0.28); }

.section-head.first { margin-top: 10px; }
.section-count {
  flex: 0 0 auto;
  padding: 3px 7px;
  border-radius: 4px;
  border: 1px solid var(--line-strong);
  font-family: var(--font-num);
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--text-2);
}

/* ---------- 全部地图（网格，在上） ---------- */
.map-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.map-tile {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 9px 9px 9px 8px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
  text-align: left;
  transition: transform 0.14s ease, border-color 0.15s ease, background 0.15s ease;
}
.map-tile:active { transform: translateY(1px); }
.map-tile.on {
  border-color: color-mix(in srgb, var(--accent) 62%, transparent);
  background: linear-gradient(120deg, color-mix(in srgb, var(--accent) 13%, var(--panel)), var(--panel) 78%);
}
.mt-ic {
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  background: var(--panel-2);
  border: 1px solid var(--line);
}
.mt-ic img { width: 30px; height: 30px; object-fit: contain; display: block; }
.mt-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.mt-name { display: flex; align-items: baseline; gap: 5px; min-width: 0; }
.mt-name b { font-size: 13px; font-weight: 800; letter-spacing: 0.01em; color: var(--text); white-space: nowrap; }
.mt-name em {
  font-style: normal;
  font-size: 9px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.mt-body small {
  font-family: var(--font-num);
  font-size: 8.5px;
  letter-spacing: 0.02em;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.mt-bar { display: block; height: 2px; margin-top: 5px; border-radius: 2px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.mt-bar i { display: block; height: 100%; border-radius: 2px; opacity: 0.9; }

/* ---------- 大体图（在下） ---------- */
.big-map {
  margin-top: 16px;
  padding: 13px 12px 12px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
  border-top: 2px solid var(--m-accent, var(--accent));
  scroll-margin-top: 8px;
}
.bm-head { display: flex; align-items: center; gap: 10px; }
.bm-icon {
  width: 42px;
  height: 42px;
  flex: 0 0 auto;
  object-fit: contain;
  padding: 4px;
  border-radius: 9px;
  background: var(--panel-2);
  border: 1px solid var(--line);
}
.bm-title-wrap { flex: 1; min-width: 0; }
.bm-title { font-size: 18px; font-weight: 850; letter-spacing: 0.01em; color: var(--text); line-height: 1.2; }
.bm-title span { margin-left: 5px; font-size: 11px; font-weight: 500; color: var(--muted); letter-spacing: 0.02em; }
.bm-sub { margin-top: 3px; font-size: 10px; line-height: 1.5; color: var(--muted); }
.bm-stats { flex: 0 0 auto; display: flex; align-items: center; gap: 8px; }
.bm-stats > i { width: 1px; height: 22px; background: var(--line); }
.bm-stat { text-align: center; }
.bm-stat b { display: block; font-family: var(--font-num); font-size: 16px; font-weight: 800; line-height: 1.05; color: var(--m-accent, var(--accent)); }
.bm-stat small { display: block; margin-top: 2px; font-size: 8px; color: var(--faint); }

/* 雷达舞台 */
.radar-stage {
  position: relative;
  margin-top: 11px;
  border-radius: 10px;
  background: #0b0b0c;
  border: 1px solid var(--line);
  overflow: hidden;
}
.radar-img { display: block; width: 100%; aspect-ratio: 1 / 1; object-fit: contain; }
.replay-layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 3;
  pointer-events: none;
  overflow: visible;
}
.radar-hint {
  position: absolute;
  left: 8px;
  bottom: 8px;
  z-index: 4;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px 6px;
  border-radius: 4px;
  font-size: 8px;
  letter-spacing: 0.02em;
  color: rgba(242, 237, 227, 0.72);
  background: rgba(10, 10, 11, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.09);
  pointer-events: none;
}

/* 点位标注 */
.spot {
  position: absolute;
  z-index: 2;
  width: 24px;
  height: 24px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  transition: transform 0.14s ease;
}
.spot:active { transform: translate(-50%, -50%) scale(0.94); }
.spot-dot {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: rgba(12, 12, 13, 0.82);
  border: 1.5px solid rgba(242, 237, 227, 0.72);
  color: var(--text);
  font-family: var(--font-num);
  font-size: 10px;
  font-weight: 800;
  line-height: 1;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55);
}
.spot.on { z-index: 1; }
.spot.on .spot-dot {
  width: 36px;
  height: 36px;
  margin: -6px;
  background: rgba(255, 90, 31, 0.1);
  border: 1.5px dashed rgba(255, 90, 31, 0.9);
  color: transparent;
  font-size: 0;
  box-shadow: none;
}
.spot.on .spot-badge { display: none; }
.spot-badge {
  position: absolute;
  top: -3px;
  right: -4px;
  width: 11px;
  height: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--amber);
  color: #1c1204;
  font-size: 5px;
  line-height: 1;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.5);
  pointer-events: none;
}

/* 复盘动效元素 */
.fx { transform-box: fill-box; transform-origin: center; }
.fx-smoke { fill: rgba(208, 208, 208, 0.34); stroke: rgba(255, 255, 255, 0.28); stroke-width: 0.35; animation: smokeIn 0.55s ease-out both; }
.fx-smoke-core { fill: rgba(236, 236, 236, 0.22); animation: smokeIn 0.55s ease-out both; }
.fx-fire { fill: rgba(255, 110, 40, 0.24); stroke: #ff7a2f; stroke-width: 0.6; animation: flame 0.9s ease-in-out infinite alternate; }
.fx-fire-core { fill: rgba(255, 150, 66, 0.6); animation: flame 0.7s ease-in-out infinite alternate-reverse; }
.fx-flash { fill: #fffbe8; animation: flashPop 0.5s ease-out both; }
.fx-he { fill: rgba(255, 176, 102, 0.14); stroke: #ffb066; stroke-width: 0.7; animation: flashPop 0.5s ease-out both; }
.fx-kill circle { fill: rgba(229, 72, 77, 0.26); stroke: #ff6b70; stroke-width: 0.5; }
.fx-kill path { fill: none; stroke: #ff6b70; stroke-width: 1.1; stroke-linecap: round; animation: killPop 0.32s cubic-bezier(0.2, 0.9, 0.25, 1.2) both; }

.actor-dot { stroke: #0b0b0c; stroke-width: 0.7; }
.actor.star .actor-dot { fill: var(--accent); stroke: #fff3ea; }
.actor.mate .actor-dot { fill: var(--amber); }
.actor.enemy .actor-dot { fill: var(--accent-2); }
.actor-halo {
  fill: none;
  stroke: var(--accent);
  stroke-width: 0.5;
  transform-box: fill-box;
  transform-origin: center;
  animation: halo 1.6s ease-out infinite;
}
.actor-label {
  font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  font-size: 2.9px;
  font-weight: 800;
  fill: #fffaf2;
  paint-order: stroke;
  stroke: rgba(8, 8, 9, 0.86);
  stroke-width: 0.9px;
  stroke-linejoin: round;
  letter-spacing: 0.02em;
}
.actor.enemy .actor-label { font-size: 2.5px; fill: #dbe6f0; font-weight: 700; }
.actor.mate .actor-label { font-size: 2.5px; fill: #f1d9a9; font-weight: 700; }

@keyframes smokeIn {
  from { transform: scale(0.25); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
@keyframes flame {
  from { transform: scale(0.9); opacity: 0.75; }
  to { transform: scale(1.08); opacity: 1; }
}
@keyframes flashPop {
  0% { transform: scale(0.15); opacity: 1; }
  60% { opacity: 0.85; }
  100% { transform: scale(1.35); opacity: 0; }
}
@keyframes killPop {
  from { transform: scale(0.2); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
@keyframes halo {
  0% { transform: scale(0.72); opacity: 0.85; }
  70% { transform: scale(1.55); opacity: 0; }
  100% { transform: scale(1.55); opacity: 0; }
}

/* 复盘播放条 */
.replay-panel {
  margin-top: 9px;
  padding: 9px 10px 7px;
  border-radius: 10px;
  background: var(--panel-2);
  border: 1px solid var(--line);
}
.rp-head { display: flex; align-items: center; gap: 9px; }
.rp-main {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  padding: 0 10px;
  border-radius: 6px;
  background: var(--accent);
  color: var(--accent-ink);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.02em;
  white-space: nowrap;
  transition: transform 0.12s ease;
}
.rp-main:active { transform: translateY(1px); }
.pause-ic { display: inline-flex; gap: 2px; align-items: center; }
.pause-ic i { display: block; width: 2px; height: 9px; border-radius: 1px; background: currentColor; }
.rp-caption { flex: 1; min-width: 0; display: flex; align-items: flex-start; gap: 5px; font-size: 10px; line-height: 1.45; color: var(--text-2); }
.rp-step {
  flex: 0 0 auto;
  margin-top: 1px;
  padding: 0 4px;
  border-radius: 3px;
  border: 1px solid rgba(219, 162, 63, 0.35);
  font-family: var(--font-num);
  font-size: 8.5px;
  font-weight: 800;
  line-height: 1.5;
  color: var(--amber);
}
.rp-caption b { font-weight: 600; color: var(--text); }
.rp-track { position: relative; height: 14px; margin-top: 6px; cursor: pointer; touch-action: none; }
.rp-track::before { content: ""; position: absolute; left: 0; right: 0; top: 6px; height: 2px; border-radius: 2px; background: rgba(255, 255, 255, 0.1); }
.rp-fill { position: absolute; left: 0; top: 6px; height: 2px; border-radius: 2px; background: var(--accent); }
.rp-knob {
  position: absolute;
  top: 3.5px;
  width: 7px;
  height: 7px;
  margin-left: -3.5px;
  border-radius: 50%;
  background: var(--text);
  box-shadow: 0 0 0 2px rgba(255, 90, 31, 0.35);
}
.rp-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 1px; font-size: 8px; color: var(--faint); }
.rp-foot > span { display: inline-flex; align-items: center; gap: 3px; }
.rp-link { display: inline-flex; align-items: center; gap: 2px; padding: 2px 0; font-size: 9px; font-weight: 650; color: var(--accent); white-space: nowrap; }

/* 点位切换条 */
.callout-tabs { display: flex; gap: 6px; overflow-x: auto; margin-top: 10px; padding-bottom: 1px; }
.callout-tab {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px 4px 4px;
  border-radius: 5px;
  border: 1px solid var(--line);
  font-size: 9.5px;
  font-weight: 650;
  color: var(--muted);
  background: transparent;
  white-space: nowrap;
  transition: color 0.15s, border-color 0.15s, background 0.15s;
}
.callout-tab i {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 3px;
  font-style: normal;
  font-family: var(--font-num);
  font-size: 8px;
  font-weight: 800;
  color: var(--text-2);
  border: 1px solid var(--line-strong);
}
.callout-tab.on { color: var(--accent); border-color: rgba(255, 90, 31, 0.38); background: var(--accent-soft); }
.callout-tab.on i { color: var(--accent-ink); background: var(--accent); border-color: var(--accent); }

/* 锦集详情卡 */
.hl-card {
  margin-top: 10px;
  padding: 12px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
}
.hl-head { display: flex; align-items: center; gap: 9px; }
.hl-who { flex: 1; min-width: 0; }
.hl-player { font-size: 15px; font-weight: 850; letter-spacing: 0.01em; color: var(--text); line-height: 1.2; }
.hl-player span { margin-left: 5px; font-size: 9px; font-weight: 650; letter-spacing: 0.04em; color: var(--amber); }
.hl-team { margin-top: 2px; font-size: 9px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hl-loc {
  flex: 0 0 auto;
  padding: 3px 6px;
  border-radius: 4px;
  border: 1px solid var(--line-strong);
  font-size: 8.5px;
  color: var(--text-2);
  white-space: nowrap;
}
.hl-title { margin-top: 9px; font-size: 14.5px; font-weight: 800; letter-spacing: 0.01em; line-height: 1.35; color: var(--text); }
.hl-situation { margin: 5px 0 0; font-size: 10.5px; line-height: 1.65; color: var(--muted); }
.hl-steps { margin-top: 9px; border-top: 1px solid var(--line); }
.hl-step {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 6px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.045);
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--muted);
  transition: color 0.15s ease;
}
.hl-step i {
  flex: 0 0 auto;
  width: 15px;
  height: 15px;
  margin-top: 1px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 3px;
  border: 1px solid var(--line-strong);
  font-style: normal;
  font-family: var(--font-num);
  font-size: 8.5px;
  font-weight: 800;
  color: var(--faint);
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}
.hl-step.on { color: var(--text); }
.hl-step.on i { color: var(--accent-ink); background: var(--accent); border-color: var(--accent); }
.hl-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px; font-size: 8.5px; color: var(--faint); }
.hl-again { display: inline-flex; align-items: center; gap: 3px; font-size: 9.5px; font-weight: 700; color: var(--accent); white-space: nowrap; }

/* 本图锦集列表 */
.hl-list { display: flex; flex-direction: column; border-top: 1px solid var(--line); }
.hl-row {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 10px 4px 10px 2px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  transition: background 0.14s ease;
}
.hl-row:active { background: rgba(255, 255, 255, 0.03); }
.hl-row.on { background: linear-gradient(90deg, rgba(255, 90, 31, 0.1), transparent 72%); }
.hl-num {
  flex: 0 0 auto;
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  border: 1px solid var(--line-strong);
  font-style: normal;
  font-family: var(--font-num);
  font-size: 9.5px;
  font-weight: 800;
  color: var(--text-2);
}
.hl-row.on .hl-num { color: var(--accent-ink); background: var(--accent); border-color: var(--accent); }
.hl-row-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.hl-row-body b { font-size: 11.5px; font-weight: 750; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hl-row-body em { margin-left: 4px; font-style: normal; font-weight: 500; color: var(--text-2); }
.hl-row-body small { font-size: 9px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hl-row > .app-icon { flex: 0 0 auto; color: var(--faint); }
.hl-row.on > .app-icon { color: var(--accent); }

.maps-foot { padding: 16px 4px 4px; text-align: center; font-size: 9px; line-height: 1.65; color: var(--faint); }

.rp-links { display: inline-flex; align-items: center; gap: 10px; }
.rp-video { color: var(--accent); }

/* 实战高光播放入口（详情卡） */
.hl-play {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 90, 31, 0.42);
  background: linear-gradient(90deg, rgba(255, 90, 31, 0.18), rgba(255, 90, 31, 0.05));
  color: var(--text);
  text-align: left;
  transition: transform 0.12s ease, border-color 0.15s ease;
}
.hl-play:active { transform: translateY(1px); border-color: var(--accent); }
.hl-play-ic {
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  background: var(--accent);
  color: var(--accent-ink);
}
.hl-play-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.hl-play-body b { font-size: 12px; font-weight: 800; letter-spacing: 0.02em; color: var(--text); }
.hl-play-body small {
  font-size: 8.5px;
  line-height: 1.45;
  color: var(--muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.hl-play > .app-icon { flex: 0 0 auto; color: var(--accent); }

/* 骨架屏 */
.section-skeleton { width: 180px; height: 20px; margin: 14px 2px 10px; border-radius: 5px; }
.map-tile-skeleton { height: 58px; border-radius: var(--radius); }
.map-hero-skeleton { height: 430px; margin-top: 16px; border-radius: var(--radius); }
</style>
