<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import StateBlock from './StateBlock.vue'
import { fetchMaps } from '@/api/maps'

defineProps({
  compact: { type: Boolean, default: false },
})

const route = useRoute()
const state = ref({ loading: true, error: '', list: [] })
const activeSlug = computed(() => String(route.query.map || ''))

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
  <StateBlock :loading="state.loading" :error="state.error" :empty="!state.list.length" @retry="load">
    <div class="map-grid" :class="{ compact }">
      <router-link
        v-for="item in state.list"
        :key="item.name"
        :to="{ path: '/maps', query: { map: item.slug } }"
        class="map-card"
        :class="{ active: activeSlug === item.slug }"
        :style="{ '--accent': item.accent }"
      >
        <div class="radar">
          <img :src="item.radar" :alt="`${item.label} 官方地图雷达`" loading="lazy" />
          <img class="badge" :src="item.icon" :alt="item.label" loading="lazy" />
        </div>
        <div class="meta">
          <div class="names">
            <strong>{{ item.label }}</strong>
            <span>{{ item.nameCn }}</span>
          </div>
          <em class="num">{{ item.match_count }} 场 · {{ pct(item.ratio) }}</em>
        </div>
      </router-link>
    </div>
  </StateBlock>
</template>

<style scoped>
.map-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}
.map-card {
  display: block;
  overflow: hidden;
  border-radius: 10px;
  background: linear-gradient(160deg, #18202c, #11161f 72%);
  border: 1px solid #263140;
  transition: transform 0.18s ease, border-color 0.18s ease;
}
.map-card:hover,
.map-card.active {
  transform: translateY(-2px);
  border-color: var(--accent, #00d4c8);
}
.map-card.active {
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 35%, transparent), 0 10px 24px rgba(0, 0, 0, 0.35);
}
.radar {
  position: relative;
  aspect-ratio: 1 / 1;
  background:
    radial-gradient(circle at 50% 45%, rgba(0, 212, 200, 0.12), transparent 62%),
    #0d1219;
  display: grid;
  place-items: center;
  padding: 8px;
}
.radar img:first-child {
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(0 6px 14px rgba(0, 0, 0, 0.45));
}
.badge {
  position: absolute;
  right: 8px;
  top: 8px;
  width: 34px;
  height: 34px;
  object-fit: contain;
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.5));
}
.meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 8px 10px 9px;
  border-top: 1px solid #202a38;
}
.names { display: grid; gap: 1px; min-width: 0; }
.names strong { font-size: 13px; color: var(--text); line-height: 1.25; }
.names span { font-size: 11px; color: var(--faint); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.meta em { font-style: normal; font-size: 11px; color: var(--muted); white-space: nowrap; }
.compact .radar { padding: 4px; }
.compact .badge { width: 24px; height: 24px; right: 5px; top: 5px; }
.compact .meta { padding: 6px 7px 7px; }
.compact .names strong { font-size: 12px; }
.compact .meta em { display: block; font-size: 10px; }
.compact .meta { display: grid; gap: 2px; }
@media (max-width: 960px) {
  .map-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
