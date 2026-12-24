<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import TeamRankPanel from '@/components/TeamRankPanel.vue'
import EventSideList from '@/components/EventSideList.vue'
import MatchGroup from '@/components/MatchGroup.vue'
import MapPool from '@/components/MapPool.vue'
import StateBlock from '@/components/StateBlock.vue'
import RadarChart from '@/components/RadarChart.vue'
import TransferList from '@/components/TransferList.vue'
import MvpList from '@/components/MvpList.vue'
import { fetchMatches } from '@/api/matches'
import { fetchEvents } from '@/api/events'
import { fetchMvpRanking, fetchOverview, fetchRadar, fetchTeamRanking } from '@/api/stats'
import { fetchTransfers } from '@/api/transfers'
import { mapRadar } from '@/api/adapt'
import { displayNum, formatDayLabel, todayStr } from '@/utils/format'

const today = todayStr()
const rankRegion = ref('All')
const liveOnly = ref(false)
const rank = ref({ loading: true, error: '', list: [] })
const events = ref({ loading: true, error: '', list: [] })
const matches = ref({ loading: true, error: '', list: [] })
const mvp = ref({ loading: true, error: '', list: [] })
const transfers = ref({ loading: true, error: '', list: [] })
const radar = ref({ loading: true, error: '', data: null })
const overview = ref(null)

const shownMatches = computed(() => (
  liveOnly.value ? matches.value.list.filter((item) => item.status === 'live') : matches.value.list
))
const groups = computed(() => groupMatches(shownMatches.value))
const liveCount = computed(() => matches.value.list.filter((item) => item.status === 'live').length)
const radarSeries = computed(() => {
  const data = radar.value.data
  if (!data?.indicators?.length) return []
  return [{ name: data.name || '选手', values: data.values }]
})

function groupMatches(list) {
  const map = new Map()
  ;[...list].sort((a, b) => String(a.time).localeCompare(String(b.time))).forEach((item) => {
    const key = String(item.eventId || item.eventName || '其他')
    if (!map.has(key)) {
      map.set(key, { key, eventId: item.eventId, eventName: item.eventName || '其他赛事', matches: [] })
    }
    map.get(key).matches.push(item)
  })
  return [...map.values()]
}

async function loadRank() {
  rank.value = { loading: true, error: '', list: [] }
  try {
    rank.value.list = await fetchTeamRanking(rankRegion.value)
  } catch (error) {
    rank.value.error = error.message || '加载失败'
  } finally {
    rank.value.loading = false
  }
}

async function loadEvents() {
  events.value = { loading: true, error: '', list: [] }
  try {
    const list = await fetchEvents()
    events.value.list = [...list].sort((a, b) => String(b.startDate).localeCompare(String(a.startDate)))
  } catch (error) {
    events.value.error = error.message || '加载失败'
  } finally {
    events.value.loading = false
  }
}

async function loadMatches() {
  matches.value = { loading: true, error: '', list: [] }
  try {
    matches.value.list = await fetchMatches({ date: today })
  } catch (error) {
    matches.value.error = error.message || '加载失败'
  } finally {
    matches.value.loading = false
  }
}

async function loadTransfers() {
  transfers.value = { loading: true, error: '', list: [] }
  try {
    transfers.value.list = await fetchTransfers()
  } catch (error) {
    transfers.value.error = error.message || '加载失败'
  } finally {
    transfers.value.loading = false
  }
}

async function loadMvp() {
  mvp.value = { loading: true, error: '', list: [] }
  radar.value = { loading: true, error: '', data: null }
  try {
    mvp.value.list = await fetchMvpRanking()
  } catch (error) {
    mvp.value.error = error.message || '加载失败'
    radar.value = { loading: false, error: error.message || '加载失败', data: null }
    return
  } finally {
    mvp.value.loading = false
  }
  const top = mvp.value.list[0]
  if (!top?.id) {
    radar.value = { loading: false, error: '', data: null }
    return
  }
  try {
    const data = await fetchRadar(top.id)
    radar.value.data = { ...data, name: data.name || top.name }
    if (!radar.value.data.indicators.length) {
      const fallback = mapRadar(top, top.name)
      if (fallback.indicators.length) radar.value.data = fallback
    }
  } catch (error) {
    const fallback = mapRadar(top, top.name)
    if (fallback.indicators.length) radar.value.data = fallback
    else radar.value.error = error.message || '加载失败'
  } finally {
    radar.value.loading = false
  }
}

async function loadOverview() {
  try {
    overview.value = await fetchOverview()
  } catch {
    overview.value = null
  }
}

watch(rankRegion, loadRank)

onMounted(() => {
  loadRank()
  loadEvents()
  loadMatches()
  loadTransfers()
  loadMvp()
  loadOverview()
})
</script>

<template>
  <div class="page">
    <div class="cols-3">
      <div class="stack">
        <TeamRankPanel
          v-model:region="rankRegion"
          :teams="rank.list"
          :loading="rank.loading"
          :error="rank.error"
          @retry="loadRank"
        />
        <EventSideList :events="events.list" :loading="events.loading" :error="events.error" @retry="loadEvents" />
      </div>

      <section class="schedule">
        <div class="page-head">
          <div>
            <h1>今日赛程</h1>
            <p>
              {{ formatDayLabel(today) }}
              · 比赛 {{ displayNum(overview?.today ?? (matches.loading || matches.error ? null : matches.list.length)) }}
              · 进行中 {{ displayNum(overview?.live ?? (matches.loading || matches.error ? null : liveCount)) }}
              <template v-if="overview">
                · 战队 {{ displayNum(overview.teams) }}
                · 选手 {{ displayNum(overview.players) }}
              </template>
            </p>
          </div>
          <div class="head-side">
            <label class="switch">
              <input v-model="liveOnly" type="checkbox" />
              <i></i>
              只看进行中
            </label>
            <router-link to="/matches" class="more">查看更多赛程</router-link>
          </div>
        </div>
        <StateBlock
          :loading="matches.loading"
          :error="matches.error"
          :empty="!groups.length"
          empty-text="今日暂无赛程"
          @retry="loadMatches"
        >
          <div class="groups">
            <MatchGroup v-for="(group, index) in groups" :key="group.key" :group="group" :index="index" />
          </div>
        </StateBlock>
        <section class="panel home-maps">
          <header class="panel-hd">
            <h2>地图图池</h2>
            <router-link to="/maps" class="more">全部地图</router-link>
          </header>
          <div class="panel-bd">
            <MapPool compact />
          </div>
        </section>
      </section>

      <div class="stack col-right">
        <section class="panel">
          <header class="panel-hd">
            <h2>高光选手雷达</h2>
            <span v-if="radar.data?.name" class="more">{{ radar.data.name }}</span>
          </header>
          <div class="panel-bd">
            <StateBlock :loading="radar.loading" :error="radar.error" :empty="!radarSeries.length" @retry="loadMvp">
              <RadarChart :indicators="radar.data?.indicators || []" :series="radarSeries" :height="260" />
            </StateBlock>
          </div>
        </section>

        <router-link to="/pk" class="pk">
          <div>
            <strong>选手数据PK</strong>
            <p>谁强谁弱，数据说话</p>
          </div>
          <span>开始对比</span>
        </router-link>

        <TransferList
          :items="transfers.list"
          :loading="transfers.loading"
          :error="transfers.error"
          :limit="5"
          @retry="loadTransfers"
        />
        <MvpList :items="mvp.list" :loading="mvp.loading" :error="mvp.error" :limit="6" @retry="loadMvp" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.head-side { display: flex; align-items: center; gap: 12px; }
.groups { display: grid; gap: 12px; }
.home-maps { margin-top: 14px; }
.pk {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-radius: var(--radius);
  background:
    linear-gradient(120deg, rgba(0, 212, 200, 0.18), rgba(0, 212, 200, 0.04)),
    var(--bg-2);
  border: 1px solid rgba(0, 212, 200, 0.35);
}
.pk strong { display: block; font-size: 16px; }
.pk p { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
.pk span {
  height: 32px;
  padding: 0 14px;
  border-radius: 16px;
  display: inline-flex;
  align-items: center;
  background: var(--accent);
  color: #06211f;
  font-weight: 600;
  white-space: nowrap;
}
</style>
