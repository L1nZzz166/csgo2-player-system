<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import MapPool from '@/components/MapPool.vue'
import StateBlock from '@/components/StateBlock.vue'
import { fetchMaps } from '@/api/maps'

const route = useRoute()
const router = useRouter()
const state = ref({ loading: true, error: '', list: [] })

const ranked = computed(() => [...state.value.list].sort((a, b) => b.match_count - a.match_count))

const active = computed(() => {
  const slug = String(route.query.map || '')
  return state.value.list.find((item) => item.slug === slug) || ranked.value[0] || null
})

const activeRank = computed(() => {
  if (!active.value) return 0
  return ranked.value.findIndex((item) => item.slug === active.value.slug) + 1
})

const total = computed(() => state.value.list.reduce((sum, item) => sum + item.match_count, 0))

async function load() {
  state.value = { loading: true, error: '', list: [] }
  try {
    state.value.list = await fetchMaps()
  } catch (error) {
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

function pct(value) {
  return `${Math.round(Number(value || 0) * 1000) / 10}%`
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>地图图池</h1>
        <p>CS2 现役 8 张地图的官方雷达俯视图与地图图标，场次来自赛程数据。</p>
      </div>
      <span v-if="state.list.length" class="summary">共 {{ state.list.length }} 张地图 · {{ total }} 场比赛</span>
    </div>

    <StateBlock :loading="state.loading" :error="state.error" :empty="!state.list.length" @retry="load">
      <section v-if="active" class="panel hero" :style="{ '--accent': active.accent }">
        <div class="hero-radar">
          <img :src="active.radar" :alt="`${active.label} 官方雷达图`" />
        </div>
        <div class="hero-info">
          <div class="title">
            <img :src="active.icon" :alt="active.label" />
            <div>
              <h1>{{ active.label }}</h1>
              <p>{{ active.nameCn }} · CS2 官方地图</p>
            </div>
          </div>
          <p class="note">{{ active.note }}</p>
          <ul class="stats">
            <li><b class="num">{{ active.match_count }}</b><span>地图场次</span></li>
            <li><b class="num">{{ pct(active.ratio) }}</b><span>使用占比</span></li>
            <li><b class="num">#{{ activeRank }}</b><span>热度排名</span></li>
          </ul>
          <div class="bar"><i :style="{ width: pct(active.ratio) }"></i></div>
          <p class="hint">切换到其他地图：点击下方卡片即可替换当前雷达图与场次数据。</p>
        </div>
      </section>

      <section class="panel all-maps">
        <header class="panel-hd">
          <h2>全部现役地图</h2>
          <span class="sub">雷达图 / 图标来自 CS2 官方游戏资源</span>
        </header>
        <div class="panel-bd">
          <MapPool />
        </div>
      </section>
    </StateBlock>
  </div>
</template>

<style scoped>
.summary { color: var(--muted); font-size: 13px; white-space: nowrap; }
.hero {
  display: grid;
  grid-template-columns: minmax(260px, 0.9fr) minmax(0, 1.1fr);
  gap: 20px;
  padding: 18px;
  margin-bottom: 14px;
  border-color: color-mix(in srgb, var(--accent) 45%, #263140);
}
.hero-radar {
  position: relative;
  display: grid;
  place-items: center;
  aspect-ratio: 1 / 1;
  max-height: 360px;
  border-radius: 12px;
  background:
    radial-gradient(circle at 50% 45%, color-mix(in srgb, var(--accent) 22%, transparent), transparent 62%),
    repeating-linear-gradient(0deg, rgba(255, 255, 255, 0.035) 0 1px, transparent 1px 28px),
    repeating-linear-gradient(90deg, rgba(255, 255, 255, 0.035) 0 1px, transparent 1px 28px),
    #0d1219;
  border: 1px solid #243040;
  padding: 12px;
}
.hero-radar img { width: 100%; height: 100%; object-fit: contain; filter: drop-shadow(0 12px 26px rgba(0, 0, 0, 0.55)); }
.hero-info { display: flex; flex-direction: column; justify-content: center; gap: 12px; }
.title { display: flex; align-items: center; gap: 14px; }
.title img { width: 64px; height: 64px; object-fit: contain; filter: drop-shadow(0 4px 10px rgba(0, 0, 0, 0.5)); }
.title h1 { margin: 0; font-size: 28px; line-height: 1.15; }
.title p { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
.note { margin: 0; color: #cfd7e2; line-height: 1.7; }
.stats { list-style: none; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 0; padding: 0; }
.stats li { display: grid; gap: 3px; padding: 10px 12px; border-radius: 8px; background: #11161f; border: 1px solid #222d3b; }
.stats b { font-size: 20px; color: var(--text); }
.stats span { color: var(--faint); font-size: 12px; }
.bar { height: 6px; border-radius: 4px; background: #1d2633; overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: 4px; background: var(--accent, #00d4c8); }
.hint { margin: 0; color: var(--faint); font-size: 12px; }
.all-maps .sub { margin-left: auto; color: var(--faint); font-size: 12px; }
@media (max-width: 960px) {
  .hero { grid-template-columns: 1fr; }
  .hero-radar { max-height: 300px; }
}
</style>
