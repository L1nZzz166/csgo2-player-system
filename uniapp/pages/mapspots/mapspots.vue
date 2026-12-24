<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import VideoModal from '../../components/VideoModal.vue'
import { assetUrl, getMapUtilities } from '../../api/request'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const error = ref('')
const maps = ref([])
const selectedSlug = ref(props.query.map || '')
const activeId = ref('')
const tutorialNote = ref('')
const tutorialOpen = ref(null)

const TYPE_ORDER = ['smoke', 'flash', 'molotov', 'he']
const TYPE_META = {
  smoke: { label: '烟雾弹', short: '烟', color: '#f6a483', bg: 'rgba(238, 115, 66, 0.14)', border: 'rgba(238, 115, 66, 0.3)' },
  flash: { label: '闪光弹', short: '闪', color: '#dfb265', bg: 'rgba(214, 157, 57, 0.13)', border: 'rgba(214, 157, 57, 0.3)' },
  molotov: { label: '燃烧弹', short: '火', color: '#ddad5a', bg: 'rgba(231, 118, 40, 0.14)', border: 'rgba(231, 118, 40, 0.3)' },
  he: { label: '高爆手雷', short: '雷', color: '#a3d2b7', bg: 'rgba(112, 184, 142, 0.13)', border: 'rgba(112, 184, 142, 0.3)' },
}

const current = computed(() => maps.value.find((m) => m.slug === selectedSlug.value) || maps.value[0] || null)
const activeCallout = computed(() => {
  const list = current.value?.callouts || []
  return list.find((c) => c.id === activeId.value) || null
})
const activeIndex = computed(() => {
  const list = current.value?.callouts || []
  return list.findIndex((c) => c.id === activeId.value)
})
const groupedUtilities = computed(() => {
  const list = activeCallout.value?.utilities || []
  return TYPE_ORDER.map((type) => ({
    type,
    meta: TYPE_META[type],
    items: list.filter((u) => u.type === type),
  })).filter((group) => group.items.length)
})

function typeMeta(type) {
  return TYPE_META[type] || { label: type, short: '?', color: '#cfd7dd', bg: 'rgba(255, 255, 255, 0.08)', border: 'rgba(255, 255, 255, 0.15)' }
}

function sideLabel(side) {
  return side === 'T' ? 'T 方' : 'CT 方'
}

function selectMap(slug) {
  if (selectedSlug.value === slug) return
  selectedSlug.value = slug
  const first = current.value?.callouts?.[0]
  activeId.value = first?.id || ''
}

function selectCallout(id) {
  activeId.value = id
}

function openHighlight() {
  const c = activeCallout.value
  if (!c || !selectedSlug.value) return
  nav(`/pages/maps/maps?map=${selectedSlug.value}&spot=${c.id}&play=1`)
}

function pinLabelClass(callout) {
  if (callout.x > 0.72) return 'align-right'
  if (callout.x < 0.28) return 'align-left'
  return ''
}

// ---- 点位道具教学视频（B 站，页内播放）----
const TYPE_BADGE = { smoke: '烟', flash: '闪', molotov: '火', he: '雷', all: '综' }
const tutorials = computed(() => activeCallout.value?.tutorials || [])
function tutorialBadge(t) {
  return TYPE_BADGE[t?.type] || '教'
}
function tutorialTypeLabel(type) {
  if (type === 'all') return '综合道具'
  return (TYPE_META[type] && TYPE_META[type].label) || '道具'
}
function tutorialFor(type) {
  const list = tutorials.value
  return list.find((t) => t.type === type) || list.find((t) => t.type === 'all') || null
}
function openTutorial(t) {
  if (t) tutorialOpen.value = t
}
function closeTutorial() {
  tutorialOpen.value = null
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await getMapUtilities()
    maps.value = data?.items || []
    tutorialNote.value = data?.tutorial_note || ''
    if (!maps.value.some((m) => m.slug === selectedSlug.value)) {
      selectedSlug.value = maps.value[0]?.slug || ''
    }
    activeId.value = current.value?.callouts?.[0]?.id || ''
  } catch (err) {
    error.value = err?.message || '地图点位加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <view class="page inner spots-page">
    <PageHeader title="地图点位" subtitle="8 张现役比赛地图 · 点位道具与 B 站教学视频" />

    <template v-if="loading">
      <view class="skeleton map-row-skeleton"></view>
      <view class="skeleton radar-skeleton"></view>
      <view class="skeleton list-skeleton"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <div style="margin-top: 6px">{{ error }}</div>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else>
      <!-- 全部比赛地图 -->
      <div class="section-head first">
        <div>
          <h3 class="section-title">全部比赛地图</h3>
          <div class="section-sub">共 {{ maps.length }} 张 · 点击切换地图</div>
        </div>
      </div>
      <div class="map-row">
        <button
          v-for="m in maps"
          :key="m.slug"
          class="map-chip"
          :class="{ on: m.slug === selectedSlug }"
          :style="{ '--m-accent': m.accent || '#c9410b' }"
          type="button"
          @click="selectMap(m.slug)"
        >
          <img :src="assetUrl(m.icon)" :alt="m.label" loading="lazy" />
          <b>{{ m.label }}</b>
          <small>{{ m.callout_count }} 点位</small>
        </button>
      </div>

      <template v-if="current">
        <!-- 当前地图雷达 -->
        <view class="radar-card" :style="{ '--m-accent': current.accent || '#c9410b' }">
          <div class="rc-head">
            <img class="rc-icon" :src="assetUrl(current.icon)" :alt="current.label" />
            <div class="grow">
              <div class="rc-title">{{ current.label }} <span>{{ current.name_cn }}</span></div>
              <div class="rc-sub">{{ current.note }}</div>
            </div>
            <div class="rc-count">
              <b>{{ current.callout_count }}</b>
              <small>点位 · {{ current.utility_count }} 道具</small>
            </div>
          </div>

          <div class="radar-stage">
            <img class="radar-img" :src="assetUrl(current.radar)" :alt="`${current.label} 地图雷达`" />
            <button
              v-for="(c, idx) in current.callouts"
              :key="c.id"
              class="spot"
              :class="[{ on: activeId === c.id }, pinLabelClass(c)]"
              :style="{ left: `${c.x * 100}%`, top: `${c.y * 100}%` }"
              type="button"
              :aria-label="`查看 ${c.name} 道具`"
              @click="selectCallout(c.id)"
            >
              <span class="spot-dot">{{ idx + 1 }}</span>
              <span v-if="activeId === c.id" class="spot-tag">{{ c.name }}</span>
            </button>
            <span class="radar-hint"><AppIcon name="pin" :size="11" /> 点击红点查看点位道具与教学视频</span>
          </div>

          <!-- 点位列表 -->
          <div class="callout-tabs">
            <button
              v-for="(c, idx) in current.callouts"
              :key="c.id"
              class="callout-tab"
              :class="{ on: activeId === c.id }"
              type="button"
              @click="selectCallout(c.id)"
            >
              <i>{{ idx + 1 }}</i>{{ c.name }}
            </button>
          </div>
        </view>

        <!-- 点位道具 -->
        <template v-if="activeCallout">
          <view class="point-card">
            <div class="pc-head">
              <span class="pc-index">{{ activeIndex + 1 }}</span>
              <div class="grow">
                <div class="pc-title">{{ activeCallout.name }} <small>{{ activeCallout.en }}</small></div>
                <div class="pc-summary">{{ activeCallout.summary }}</div>
              </div>
              <span class="pc-total">{{ activeCallout.utilities.length }} 种道具</span>
            </div>

            <div class="legend">
              <span v-for="t in TYPE_ORDER" :key="t" class="legend-item">
                <i :style="{ background: TYPE_META[t].color }"></i>{{ TYPE_META[t].label }}
              </span>
            </div>

            <div v-for="group in groupedUtilities" :key="group.type" class="util-group">
              <div class="ug-head">
                <span class="ug-badge" :style="{ color: group.meta.color, background: group.meta.bg, borderColor: group.meta.border }">
                  {{ group.meta.short }} · {{ group.meta.label }}
                </span>
                <small>{{ group.items.length }} 个</small>
              </div>
              <div
                v-for="(u, i) in group.items"
                :key="`${group.type}-${i}`"
                class="util-item"
                :style="{ '--u-color': group.meta.color, '--u-border': group.meta.border }"
              >
                <div class="ui-top">
                  <b>{{ u.name }}</b>
                  <span class="ui-tags">
                    <span class="ui-side" :class="u.side === 'T' ? 't' : 'ct'">{{ sideLabel(u.side) }}</span>
                    <button
                      v-if="tutorialFor(u.type)"
                      class="ui-video"
                      type="button"
                      :aria-label="`播放「${tutorialFor(u.type).label || tutorialFor(u.type).title}」教学视频`"
                      @click="openTutorial(tutorialFor(u.type))"
                    >
                      <AppIcon name="play" :size="9" /> 看教学
                    </button>
                  </span>
                </div>
                <p>{{ u.desc }}</p>
              </div>
            </div>

            <!-- 点位道具教学视频（B 站，点开即播） -->
            <view v-if="tutorials.length" class="pc-tutorials">
              <view class="pt-head">
                <b><AppIcon name="play" :size="11" /> 道具教学视频</b>
                <span>{{ tutorials.length }} 条 · 哔哩哔哩</span>
              </view>
              <button
                v-for="t in tutorials"
                :key="t.bvid"
                class="pt-row"
                type="button"
                :aria-label="`播放道具教学视频：${t.label || t.title}`"
                @click="openTutorial(t)"
              >
                <i class="pt-type" :class="t.type">{{ tutorialBadge(t) }}</i>
                <span class="pt-body">
                  <b>{{ t.label || t.title }}</b>
                  <small>UP 主 {{ t.author }} · {{ t.duration_text }} · {{ t.title }}</small>
                </span>
                <AppIcon name="play" :size="12" />
              </button>
              <div class="pt-note">{{ tutorialNote || '教学视频为 B 站 UP 主公开投稿，仅供学习参考，与本站文字说明相互独立。' }}</div>
            </view>

            <button class="pc-highlight-link" type="button" @click="openHighlight">
              <AppIcon name="play" :size="11" /> 看「{{ activeCallout.name }}」的选手操作锦集
              <AppIcon name="arrow-right" :size="11" />
            </button>

            <div class="pc-foot">
              <AppIcon name="info" :size="12" />
              <span>点位坐标为雷达俯视图归一化位置，道具为 CS2 社区常用打法整理，仅作战术科普。</span>
            </div>
          </view>
        </template>

        <view class="spots-links">
          <button class="link-card" type="button" @click="nav('/pages/maps/maps')">
            <span class="link-ic"><AppIcon name="map" :size="18" /></span>
            <div class="grow"><b>查看地图图池</b><small>出场次数、占比与地图介绍</small></div>
            <AppIcon name="chevron-right" :size="15" />
          </button>
          <button class="link-card" type="button" @click="nav('/pages/predict/predict')">
            <span class="link-ic amber"><AppIcon name="crosshair" :size="18" /></span>
            <div class="grow"><b>去胜负猜测</b><small>预测两队交手胜率与比分</small></div>
            <AppIcon name="chevron-right" :size="15" />
          </button>
        </view>
      </template>
    </template>

    <!-- 道具教学视频弹层：点击点位教学条目 / 道具行「看教学」后页内播放 B 站视频 -->
    <VideoModal
      v-if="tutorialOpen"
      :video="tutorialOpen"
      :who="`${current?.label || ''} · ${activeCallout?.name || ''} · ${tutorialTypeLabel(tutorialOpen.type)}`"
      tag="B站道具教学"
      note="第三方 UP 主道具教学，仅供学习参考"
      @close="closeTutorial"
    />
  </view>
</template>

<style scoped>
.spots-page { padding-top: env(safe-area-inset-top); }
.spots-page .page-head { margin-bottom: 10px; }
.map-row-skeleton { height: 92px; border-radius: 14px; }
.radar-skeleton { height: 380px; margin-top: 14px; border-radius: 14px; }
.list-skeleton { height: 200px; margin-top: 14px; border-radius: 14px; }

.section-head.first { margin-top: 6px; }
.map-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; padding: 2px 0 6px; }
.map-chip {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 9px 4px 8px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  transition: transform 0.15s, border-color 0.15s, background 0.15s;
}
.map-chip:active { transform: scale(0.96); }
.map-chip img { width: 38px; height: 38px; object-fit: contain; margin-bottom: 2px; filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.4)); }
.map-chip b { font-size: 10.5px; font-weight: 700; color: var(--text-2); white-space: nowrap; }
.map-chip small { font-size: 8px; color: var(--muted); white-space: nowrap; }
.map-chip.on { border-color: color-mix(in srgb, var(--m-accent) 70%, transparent); background: linear-gradient(165deg, color-mix(in srgb, var(--m-accent) 16%, #292521), #1d1a17); box-shadow: 0 8px 18px rgba(0, 0, 0, 0.26); }
.map-chip.on b { color: #ffffff; }

/* 雷达卡 */
.radar-card {
  margin-top: 14px;
  padding: 13px 12px 12px;
  border-radius: 14px;
  background:
    radial-gradient(ellipse at 82% 0%, color-mix(in srgb, var(--m-accent) 20%, transparent), transparent 56%),
    linear-gradient(160deg, #292521, #1b1816);
  border: 1px solid var(--line);
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.28);
}
.rc-head { display: flex; align-items: center; gap: 10px; }
.rc-icon { width: 44px; height: 44px; flex: 0 0 auto; object-fit: contain; padding: 4px; border-radius: 12px; background: #161311; border: 1px solid rgba(255, 255, 255, 0.08); }
.rc-title { font-size: 17px; font-weight: 800; color: #ffffff; }
.rc-title span { margin-left: 4px; font-size: 11px; font-weight: 500; color: var(--muted); }
.rc-sub { margin-top: 2px; font-size: 9.5px; line-height: 1.5; color: #9cabb8; }
.rc-count { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.rc-count b { font-size: 18px; font-weight: 850; line-height: 1; color: var(--m-accent); font-variant-numeric: tabular-nums; }
.rc-count small { font-size: 8px; color: var(--muted); white-space: nowrap; }

.radar-stage {
  position: relative;
  margin-top: 12px;
  padding: 10px;
  border-radius: 14px;
  background: radial-gradient(circle at 50% 45%, color-mix(in srgb, var(--m-accent) 16%, transparent), transparent 62%), #12100f;
  border: 1px solid rgba(255, 255, 255, 0.06);
}
.radar-img { display: block; width: 100%; height: auto; aspect-ratio: 1 / 1; object-fit: contain; filter: drop-shadow(0 10px 22px rgba(0, 0, 0, 0.5)); }
.radar-hint { position: absolute; left: 12px; bottom: 10px; display: inline-flex; align-items: center; gap: 4px; padding: 3px 7px; border-radius: 5px; font-size: 8px; color: rgba(255, 255, 255, 0.5); background: rgba(15, 13, 11, 0.72); border: 1px solid rgba(255, 255, 255, 0.07); }

.spot {
  position: absolute;
  z-index: 2;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
}
.spot-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-size: 10px;
  font-weight: 800;
  color: #ffffff;
  background: #f2948a;
  border: 1.5px solid rgba(255, 255, 255, 0.85);
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.55), 0 0 0 0 rgba(239, 121, 108, 0.5);
  animation: spotPulse 2.4s infinite;
}
.spot.on .spot-dot {
  width: 28px;
  height: 28px;
  font-size: 11px;
  background: #e66836;
  border-color: #ffffff;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.6);
  animation: none;
}
.spot-tag {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 5px);
  transform: translateX(-50%);
  padding: 3px 7px;
  border-radius: 8px;
  font-size: 9px;
  font-weight: 700;
  color: #141210;
  background: #e66836;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.45);
  white-space: nowrap;
  pointer-events: none;
}
.spot.align-right .spot-tag { left: auto; right: -4px; transform: none; }
.spot.align-left .spot-tag { left: -4px; transform: none; }
@keyframes spotPulse {
  0% { box-shadow: 0 3px 10px rgba(0, 0, 0, 0.55), 0 0 0 0 rgba(239, 121, 108, 0.55); }
  70% { box-shadow: 0 3px 10px rgba(0, 0, 0, 0.55), 0 0 0 8px rgba(239, 121, 108, 0); }
  100% { box-shadow: 0 3px 10px rgba(0, 0, 0, 0.55), 0 0 0 0 rgba(239, 121, 108, 0); }
}

.callout-tabs { display: flex; gap: 6px; overflow-x: auto; margin-top: 11px; padding-bottom: 2px; }
.callout-tab {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px 5px 5px;
  border-radius: 5px;
  font-size: 9.5px;
  font-weight: 650;
  color: var(--muted);
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid transparent;
  white-space: nowrap;
}
.callout-tab i { display: inline-flex; align-items: center; justify-content: center; width: 16px; height: 16px; border-radius: 50%; font-style: normal; font-size: 8px; font-weight: 800; color: #f5afa7; background: rgba(239, 121, 108, 0.16); }
.callout-tab.on { color: var(--accent); background: rgba(201, 65, 11, 0.12); border-color: rgba(201, 65, 11, 0.32); }
.callout-tab.on i { color: #141210; background: var(--accent); }

/* 点位道具卡 */
.point-card { margin-top: 14px; padding: 14px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.pc-head { display: flex; align-items: flex-start; gap: 9px; }
.pc-index { width: 26px; height: 26px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 9px; font-size: 12px; font-weight: 850; color: #141210; background: #e66836; }
.pc-title { font-size: 15px; font-weight: 800; color: #ffffff; }
.pc-title small { margin-left: 4px; font-size: 9px; font-weight: 500; color: var(--muted); letter-spacing: 0.02em; }
.pc-summary { margin-top: 3px; font-size: 10.5px; line-height: 1.55; color: #acb9c3; }
.pc-total { flex: 0 0 auto; padding: 3px 8px; border-radius: 5px; font-size: 8.5px; color: var(--accent); background: rgba(201, 65, 11, 0.1); white-space: nowrap; }

.legend { display: flex; flex-wrap: wrap; gap: 5px 10px; margin-top: 11px; padding: 8px 10px; border-radius: 11px; background: rgba(255, 255, 255, 0.03); }
.legend-item { display: inline-flex; align-items: center; gap: 4px; font-size: 8.5px; color: var(--muted); }
.legend-item i { width: 6px; height: 6px; border-radius: 50%; }

.util-group { margin-top: 13px; }
.ug-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 7px; }
.ug-badge { padding: 2px 8px; border-radius: 5px; font-size: 9.5px; font-weight: 750; border: 1px solid transparent; }
.ug-head small { font-size: 8.5px; color: var(--muted); }
.util-item {
  position: relative;
  margin-top: 6px;
  padding: 9px 10px 9px 12px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.055);
  overflow: hidden;
}
.util-item::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--u-color); opacity: 0.85; }
.ui-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.ui-top b { font-size: 11.5px; font-weight: 700; color: var(--text); line-height: 1.35; }
.ui-side { flex: 0 0 auto; padding: 1px 6px; border-radius: 6px; font-size: 8px; font-weight: 750; letter-spacing: 0.03em; }
.ui-side.t { color: #e8c78f; background: rgba(217, 173, 98, 0.14); }
.ui-side.ct { color: #b4c9da; background: rgba(128, 163, 192, 0.14); }
.util-item p { margin: 4px 0 0; font-size: 9.5px; line-height: 1.65; color: #95a5b3; }

.ui-tags { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 5px; }
.ui-video {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 22px;
  padding: 0 7px;
  border-radius: 5px;
  border: 1px solid rgba(255, 90, 31, 0.4);
  background: rgba(255, 90, 31, 0.12);
  color: var(--accent);
  font-size: 8.5px;
  font-weight: 750;
  white-space: nowrap;
}
.ui-video:active { transform: translateY(1px); background: rgba(255, 90, 31, 0.2); }

/* 点位道具教学视频 */
.pc-tutorials {
  margin-top: 13px;
  padding: 10px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
}
.pt-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
.pt-head b { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 800; color: var(--text); letter-spacing: 0.02em; }
.pt-head b .app-icon { color: var(--accent); }
.pt-head span { font-size: 8px; color: var(--muted); white-space: nowrap; }
.pt-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 2px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  text-align: left;
}
.pt-row:active { background: rgba(255, 255, 255, 0.03); }
.pt-type {
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  font-style: normal;
  font-size: 10px;
  font-weight: 800;
  color: #141210;
  background: #e66836;
}
.pt-type.smoke { background: #f6a483; }
.pt-type.flash { background: #dfb265; }
.pt-type.molotov { background: #ddad5a; }
.pt-type.he { background: #a3d2b7; }
.pt-type.all { background: #c9d3db; }
.pt-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.pt-body b {
  font-size: 11px;
  font-weight: 750;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pt-body small {
  font-size: 8.5px;
  line-height: 1.45;
  color: var(--muted);
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.pt-row > .app-icon { flex: 0 0 auto; color: var(--accent); }
.pt-note { margin-top: 7px; font-size: 8px; line-height: 1.55; color: #677d8f; }

.pc-highlight-link {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  height: 32px;
  margin-top: 12px;
  border-radius: 6px;
  border: 1px solid rgba(255, 90, 31, 0.34);
  background: rgba(255, 90, 31, 0.1);
  color: var(--accent);
  font-size: 10px;
  font-weight: 750;
  letter-spacing: 0.01em;
  transition: transform 0.14s ease, background 0.14s ease;
}
.pc-highlight-link:active { transform: translateY(1px); background: rgba(255, 90, 31, 0.16); }

.pc-foot { display: flex; align-items: flex-start; gap: 6px; margin-top: 13px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.055); font-size: 8.5px; line-height: 1.6; color: #677d8f; }

.spots-links { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 14px; }
.link-card { display: flex; align-items: center; gap: 8px; padding: 10px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; color: var(--text-2); }
.link-card:active { transform: scale(0.98); }
.link-ic { width: 32px; height: 32px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 10px; color: #141210; background: #e97141; }
.link-ic.amber { background: #e6c284; }
.link-card .grow { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.link-card b { font-size: 10.5px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.link-card small { font-size: 8px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.link-card > .app-icon { opacity: 0.5; }
</style>
