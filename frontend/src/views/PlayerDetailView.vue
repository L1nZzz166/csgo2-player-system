<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import RadarChart from '@/components/RadarChart.vue'
import { fetchPlayer } from '@/api/players'
import { fetchRadar } from '@/api/stats'
import { mapRadar } from '@/api/adapt'
import { displayNum, formatPercent } from '@/utils/format'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const player = ref(null)
const radar = ref({ loading: true, error: '', data: null })

const tiles = computed(() => {
  const item = player.value
  if (!item) return []
  return [
    ['Rating', displayNum(item.rating, 2)],
    ['ADR', displayNum(item.adr, 1)],
    ['KAST', formatPercent(item.kast)],
    ['Impact', displayNum(item.impact, 2)],
    ['KPR', displayNum(item.kpr, 2)],
    ['DPR', displayNum(item.dpr, 2)],
    ['爆头率', formatPercent(item.hs)],
    ['样本', displayNum(item.maps)],
  ]
})

const series = computed(() => {
  const data = radar.value.data
  if (!data?.indicators?.length) return []
  return [{ name: data.name || player.value?.name || '选手', values: data.values }]
})

async function loadRadar(item) {
  radar.value = { loading: true, error: '', data: null }
  try {
    const data = await fetchRadar(item.id)
    const named = { ...data, name: data.name || item.name }
    radar.value.data = named.indicators.length ? named : mapRadar(item, item.name)
    if (!radar.value.data.indicators.length) radar.value.data = named
  } catch (err) {
    const fallback = mapRadar(item, item.name)
    if (fallback.indicators.length) radar.value.data = fallback
    else radar.value.error = err.message || '加载失败'
  } finally {
    radar.value.loading = false
  }
}

async function load() {
  loading.value = true
  error.value = ''
  player.value = null
  try {
    player.value = await fetchPlayer(route.params.id)
  } catch (err) {
    error.value = err.message || '加载失败'
    loading.value = false
    return
  }
  loading.value = false
  if (player.value?.id) loadRadar(player.value)
  else radar.value = { loading: false, error: '', data: null }
}

watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <div class="page">
    <nav class="crumb">
      <router-link to="/players">选手</router-link>
      <span>/</span>
      <span>{{ player?.name || '详情' }}</span>
    </nav>
    <StateBlock :loading="loading" :error="error" :empty="!player" @retry="load">
      <div v-if="player" class="layout-2">
        <section class="panel hero">
          <TeamLogo :name="player.name" :src="player.avatar" :size="112" />
          <div>
            <h1>{{ player.name }}</h1>
            <p>
              <router-link v-if="player.teamId" :to="`/teams/${player.teamId}`" class="link">{{ player.teamName }}</router-link>
              <template v-else>{{ player.teamName || '自由选手' }}</template>
              <template v-if="player.country"> · {{ player.country }}</template>
            </p>
            <router-link :to="`/pk?left=${player.id}`" class="btn-primary go">去 PK</router-link>
          </div>
          <ul class="tiles">
            <li v-for="[label, value] in tiles" :key="label">
              <b class="num">{{ value }}</b>
              <span>{{ label }}</span>
            </li>
          </ul>
        </section>
        <section class="panel">
          <header class="panel-hd"><h2>能力雷达</h2></header>
          <div class="panel-bd">
            <StateBlock :loading="radar.loading" :error="radar.error" :empty="!series.length" @retry="loadRadar(player)">
              <RadarChart :indicators="radar.data?.indicators || []" :series="series" :height="360" />
            </StateBlock>
          </div>
        </section>
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.layout-2 { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(320px, 0.9fr); gap: 16px; }
.hero { padding: 18px; }
.hero > :first-child { border: 2px solid rgba(0, 212, 200, 0.4); box-shadow: 0 10px 26px rgba(0, 0, 0, 0.45); }
h1 { margin: 12px 0 0; font-size: 26px; }
.hero p { margin: 6px 0 0; color: var(--muted); }
.go { display: inline-flex; align-items: center; margin-top: 12px; }
.tiles {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin: 18px 0 0;
  padding: 0;
}
.tiles li {
  background: #12151b;
  border-radius: 8px;
  padding: 10px;
  display: grid;
}
.tiles b { font-size: 18px; }
.tiles span { color: var(--faint); font-size: 12px; }
@media (max-width: 960px) {
  .layout-2 { grid-template-columns: 1fr; }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
