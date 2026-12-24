<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import WinRateBar from '@/components/WinRateBar.vue'
import MatchCard from '@/components/MatchCard.vue'
import { fetchTeam } from '@/api/teams'
import { fetchPlayers } from '@/api/players'
import { fetchMatches } from '@/api/matches'
import { displayNum, regionLabel } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref('')
const team = ref(null)
const roster = ref({ loading: true, error: '', list: [] })
const matches = ref({ loading: true, error: '', list: [] })

const points = computed(() => {
  if (!team.value) return '—'
  return team.value.points != null ? displayNum(team.value.points) : displayNum(team.value.rating, 2)
})

async function load() {
  loading.value = true
  error.value = ''
  team.value = null
  const id = route.params.id
  try {
    team.value = await fetchTeam(id)
  } catch (err) {
    error.value = err.message || '加载失败'
    loading.value = false
    return
  }
  loading.value = false
  loadRoster(id)
  loadMatches(id)
}

async function loadRoster(id) {
  roster.value = { loading: true, error: '', list: [] }
  try {
    roster.value.list = await fetchPlayers({ team_id: id })
  } catch (err) {
    roster.value.error = err.message || '加载失败'
  } finally {
    roster.value.loading = false
  }
}

async function loadMatches(id) {
  matches.value = { loading: true, error: '', list: [] }
  try {
    matches.value.list = await fetchMatches({ team_id: id })
  } catch (err) {
    matches.value.error = err.message || '加载失败'
  } finally {
    matches.value.loading = false
  }
}

watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <div class="page">
    <nav class="crumb">
      <router-link to="/teams">战队</router-link>
      <span>/</span>
      <span>{{ team?.name || '详情' }}</span>
    </nav>
    <StateBlock :loading="loading" :error="error" :empty="!team" @retry="load">
      <section v-if="team" class="hero panel">
        <TeamLogo :name="team.name" :src="team.logo" :size="72" />
        <div class="info">
          <h1>{{ team.name }}</h1>
          <p>{{ team.region ? regionLabel(team.region) : '地区未知' }}<template v-if="team.country"> · {{ team.country }}</template></p>
          <div class="rate"><span>胜率</span><WinRateBar :value="team.winRate" /></div>
        </div>
        <ul class="stats">
          <li><b class="num">{{ team.rank ?? '—' }}</b><span>排名</span></li>
          <li><b class="num">{{ points }}</b><span>积分</span></li>
          <li><b class="num">{{ team.wins ?? '—' }}</b><span>胜场</span></li>
          <li><b class="num">{{ team.losses ?? '—' }}</b><span>负场</span></li>
        </ul>
      </section>

      <div class="split">
        <section class="panel">
          <header class="panel-hd"><h2>阵容</h2></header>
          <div class="panel-bd">
            <StateBlock :loading="roster.loading" :error="roster.error" :empty="!roster.list.length" @retry="loadRoster(route.params.id)">
              <button
                v-for="player in roster.list"
                :key="player.id || player.name"
                type="button"
                class="player"
                @click="player.id && router.push(`/players/${player.id}`)"
              >
                <TeamLogo :name="player.name" :src="player.avatar" :size="40" />
                <span>
                  <strong>{{ player.name }}</strong>
                  <small>Rating {{ displayNum(player.rating, 2) }}</small>
                </span>
              </button>
            </StateBlock>
          </div>
        </section>
        <section class="panel">
          <header class="panel-hd"><h2>相关比赛</h2></header>
          <div class="panel-bd">
            <StateBlock :loading="matches.loading" :error="matches.error" :empty="!matches.list.length" @retry="loadMatches(route.params.id)">
              <MatchCard v-for="item in matches.list" :key="item.id" :match="item" />
            </StateBlock>
          </div>
        </section>
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.hero {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 18px;
  align-items: center;
  padding: 18px;
}
h1 { margin: 0; font-size: 26px; }
.info p { margin: 6px 0 0; color: var(--muted); }
.rate { display: flex; align-items: center; gap: 10px; margin-top: 10px; max-width: 220px; color: var(--muted); font-size: 12px; }
.stats { display: flex; gap: 18px; list-style: none; margin: 0; padding: 0; }
.stats li { display: grid; justify-items: center; }
.stats b { font-size: 22px; }
.stats span { color: var(--faint); font-size: 12px; }
.split { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: 16px; margin-top: 16px; }
.player {
  width: 100%;
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 8px 4px;
  border: 0;
  background: transparent;
  cursor: pointer;
  text-align: left;
  border-radius: 8px;
}
.player:hover { background: rgba(255, 255, 255, 0.03); }
.player span { display: grid; }
.player small { color: var(--faint); }
@media (max-width: 900px) {
  .hero, .split { grid-template-columns: 1fr; }
}
</style>
