<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import StateBlock from './StateBlock.vue'
import TeamLogo from './TeamLogo.vue'
import WinRateBar from './WinRateBar.vue'
import { delayStyle, displayNum, REGIONS } from '@/utils/format'

const props = defineProps({
  teams: { type: Array, default: () => [] },
  loading: Boolean,
  error: { type: String, default: '' },
  limit: { type: Number, default: 10 },
  region: { type: String, default: 'All' },
})
defineEmits(['retry', 'update:region'])

const router = useRouter()
const shown = computed(() => props.teams.slice(0, props.limit))

function medal(rank) {
  if (rank === 1) return 'gold'
  if (rank === 2) return 'silver'
  if (rank === 3) return 'bronze'
  return ''
}
function open(id) {
  if (id) router.push(`/teams/${id}`)
}
function pointsOf(team) {
  if (team.points != null) return displayNum(team.points)
  return displayNum(team.rating, 2)
}
</script>

<template>
  <section class="panel">
    <header class="panel-hd">
      <h2>全球战队排名</h2>
      <div class="mini">
        <button
          v-for="item in REGIONS"
          :key="item.value"
          type="button"
          :class="{ on: region === item.value }"
          @click="$emit('update:region', item.value)"
        >
          {{ item.value === 'All' ? 'All' : item.value }}
        </button>
      </div>
    </header>
    <div class="panel-bd">
      <StateBlock :loading="loading" :error="error" :empty="!shown.length" @retry="$emit('retry')">
        <ul class="ranks">
          <li
            v-for="(team, index) in shown"
            :key="team.id || team.name"
            class="row rise-in"
            :style="delayStyle(index)"
            @click="open(team.id)"
          >
            <span class="rk num" :class="medal(team.rank || index + 1)">{{ team.rank || index + 1 }}</span>
            <TeamLogo :name="team.name" :src="team.logo" :size="24" />
            <span class="ellipsis name">{{ team.name }}</span>
            <WinRateBar :value="team.winRate" />
            <b class="pts num">{{ pointsOf(team) }}</b>
          </li>
        </ul>
      </StateBlock>
      <router-link to="/teams" class="foot-link">查看排名</router-link>
    </div>
  </section>
</template>

<style scoped>
.ranks { list-style: none; margin: 0; padding: 0; }
.row {
  display: grid;
  grid-template-columns: 26px 24px minmax(0, 1fr) 86px 42px;
  gap: 8px;
  align-items: center;
  padding: 7px 4px;
  border-radius: 8px;
  cursor: pointer;
}
.row:hover { background: rgba(255, 255, 255, 0.03); }
.rk { text-align: center; color: var(--muted); font-weight: 600; }
.name { font-weight: 550; }
.pts { text-align: right; font-weight: 600; color: var(--text); }
.mini { margin-left: auto; display: flex; gap: 2px; }
.mini button {
  border: 0;
  background: transparent;
  color: var(--faint);
  cursor: pointer;
  padding: 0 4px;
  font-size: 12px;
}
.mini button.on { color: var(--accent); }
.foot-link {
  display: block;
  margin-top: 6px;
  text-align: center;
  color: var(--accent);
  font-size: 12px;
}
</style>
