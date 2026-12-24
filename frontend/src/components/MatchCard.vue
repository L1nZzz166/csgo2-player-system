<script setup>
import { computed } from 'vue'
import TeamLogo from './TeamLogo.vue'
import { formatBo, formatClock } from '@/utils/format'
import { mapIcon, mapLabel } from '@/utils/maps'

const props = defineProps({
  match: { type: Object, required: true },
  showDate: { type: Boolean, default: false },
})

const map = computed(() => {
  if (!props.match.map) return null
  return { icon: mapIcon(props.match.map), label: mapLabel(props.match.map) }
})
const hasScore = computed(() => {
  return props.match.status !== 'upcoming' && props.match.teamA.score != null && props.match.teamB.score != null
})
const hasOdds = computed(() => props.match.oddsA != null && props.match.oddsB != null)
const leftShare = computed(() => {
  if (!hasOdds.value) return 50
  const total = Number(props.match.oddsA) + Number(props.match.oddsB)
  if (!total) return 50
  return Math.max(0, Math.min(100, (Number(props.match.oddsA) / total) * 100))
})

function tone(side, other) {
  if (!hasScore.value) return ''
  if (Number(side.score) > Number(other.score)) return 'win'
  if (Number(side.score) < Number(other.score)) return 'loss'
  return ''
}
function dayText(value) {
  if (!value) return ''
  const matched = String(value).match(/(\d{4})-(\d{2})-(\d{2})/)
  return matched ? `${matched[2]}.${matched[3]}` : ''
}
</script>

<template>
  <article class="card">
    <div class="when">
      <span v-if="match.status === 'live'" class="live">进行中</span>
      <time>{{ formatClock(match.time) }}</time>
      <small>{{ formatBo(match.bo) || 'BO-' }}</small>
      <small v-if="showDate">{{ dayText(match.date) }}</small>
    </div>
    <div class="face">
      <div class="club left">
        <router-link v-if="match.teamA.id" :to="`/teams/${match.teamA.id}`" class="nm link ellipsis" @click.stop>{{ match.teamA.name }}</router-link>
        <span v-else class="nm ellipsis">{{ match.teamA.name }}</span>
        <TeamLogo :name="match.teamA.name" :src="match.teamA.logo" :size="28" />
      </div>
      <div class="mid">
        <div class="scoreline">
          <template v-if="hasScore">
            <b class="num" :class="tone(match.teamA, match.teamB)">{{ match.teamA.score }}</b>
            <span>:</span>
            <b class="num" :class="tone(match.teamB, match.teamA)">{{ match.teamB.score }}</b>
          </template>
          <span v-else class="vs">VS</span>
        </div>
        <div class="track" :class="{ known: hasOdds }">
          <i v-if="hasOdds" :style="{ width: `${leftShare}%` }"></i>
        </div>
        <div v-if="hasOdds" class="pct num">
          <span>{{ Math.round(match.oddsA) }}%</span>
          <span>{{ Math.round(match.oddsB) }}%</span>
        </div>
        <router-link v-if="map && map.icon" :to="{ path: '/maps', query: { map: match.map.toLowerCase() } }" class="map-tag" @click.stop>
          <img :src="map.icon" :alt="map.label" loading="lazy" />
          <span>{{ map.label }}</span>
        </router-link>
      </div>
      <div class="club right">
        <TeamLogo :name="match.teamB.name" :src="match.teamB.logo" :size="28" />
        <router-link v-if="match.teamB.id" :to="`/teams/${match.teamB.id}`" class="nm link ellipsis" @click.stop>{{ match.teamB.name }}</router-link>
        <span v-else class="nm ellipsis">{{ match.teamB.name }}</span>
      </div>
    </div>
  </article>
</template>

<style scoped>
.card {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
  min-height: 64px;
  margin-bottom: 4px;
  padding: 8px 12px;
  background: #141820;
  border-radius: 2px;
}
.when {
  display: grid;
  justify-items: center;
  color: var(--muted);
  line-height: 1.2;
}
.when time { font-variant-numeric: tabular-nums; color: var(--text); }
.when small { color: var(--faint); font-size: 12px; }
.live { color: #ff8d8d; font-size: 12px; }
.face {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 168px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
}
.club { display: flex; align-items: center; gap: 8px; min-width: 0; }
.club.left { justify-content: flex-end; }
.nm { font-weight: 600; }
.mid { display: grid; justify-items: center; gap: 2px; }
.scoreline { display: flex; align-items: center; gap: 6px; font-weight: 700; }
.vs { color: var(--muted); letter-spacing: 0.08em; font-size: 13px; }
.track {
  width: 100%;
  height: 3px;
  border-radius: 2px;
  background: #3a4150;
  overflow: hidden;
}
.track i {
  display: block;
  height: 100%;
  background: #00d4c8;
}
.track:not(.known) i { background: #00d4c8; }
.pct {
  width: 100%;
  display: flex;
  justify-content: space-between;
  color: var(--faint);
  font-size: 11px;
}
.map-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  padding: 1px 8px 1px 4px;
  border-radius: 999px;
  background: #1a2330;
  border: 1px solid #2a3748;
  color: #c7d2e0;
  font-size: 11px;
  line-height: 18px;
  white-space: nowrap;
}
.map-tag img { width: 16px; height: 16px; object-fit: contain; }
.map-tag:hover { border-color: #00d4c8; color: #fff; }
@media (max-width: 720px) {
  .card { grid-template-columns: 56px minmax(0, 1fr); }
  .face { grid-template-columns: minmax(0, 1fr) 102px minmax(0, 1fr); }
}
</style>
