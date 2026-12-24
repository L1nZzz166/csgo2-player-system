<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import RegionTabs from '@/components/RegionTabs.vue'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import WinRateBar from '@/components/WinRateBar.vue'
import { fetchTeams } from '@/api/teams'
import { useRegionStore } from '@/stores/region'
import { delayStyle, displayNum, regionLabel } from '@/utils/format'

const router = useRouter()
const regionStore = useRegionStore()
const region = computed({
  get: () => regionStore.region,
  set: (value) => regionStore.setRegion(value),
})
const state = ref({ loading: true, error: '', list: [] })

async function load() {
  state.value.loading = true
  state.value.error = ''
  try {
    state.value.list = await fetchTeams(region.value)
  } catch (error) {
    state.value.list = []
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

function open(id) {
  if (id) router.push(`/teams/${id}`)
}
function pointsOf(team) {
  return team.points != null ? displayNum(team.points) : displayNum(team.rating, 2)
}
function record(team) {
  if (team.wins == null && team.losses == null) return '—'
  return `${team.wins ?? 0}-${team.losses ?? 0}`
}
function medal(rank) {
  if (rank === 1) return 'gold'
  if (rank === 2) return 'silver'
  if (rank === 3) return 'bronze'
  return ''
}

watch(region, load)
onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>战队</h1>
        <p>按地区查看积分与胜率</p>
      </div>
      <RegionTabs v-model="region" />
    </div>
    <div class="panel">
      <StateBlock :loading="state.loading" :error="state.error" :empty="!state.list.length" @retry="load">
        <table class="grid-table">
          <thead>
            <tr>
              <th>排名</th>
              <th>战队</th>
              <th>地区</th>
              <th>积分</th>
              <th>胜-负</th>
              <th>胜率</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(team, index) in state.list"
              :key="team.id || team.name"
              class="rise-in"
              :style="delayStyle(index)"
              @click="open(team.id)"
            >
              <td class="num" :class="medal(team.rank || index + 1)">{{ team.rank || index + 1 }}</td>
              <td>
                <div class="who">
                  <TeamLogo :name="team.name" :src="team.logo" :size="28" />
                  <span>{{ team.name }}</span>
                </div>
              </td>
              <td>{{ team.region ? regionLabel(team.region) : '—' }}</td>
              <td class="num">{{ pointsOf(team) }}</td>
              <td class="num">{{ record(team) }}</td>
              <td><WinRateBar :value="team.winRate" /></td>
            </tr>
          </tbody>
        </table>
      </StateBlock>
    </div>
  </div>
</template>

<style scoped>
.who { display: flex; align-items: center; gap: 8px; }
</style>
