<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import RadarChart from '@/components/RadarChart.vue'
import { fetchPlayers } from '@/api/players'
import { fetchRadar } from '@/api/stats'
import { alignRadars, mapRadar } from '@/api/adapt'
import { displayNum } from '@/utils/format'

const route = useRoute()
const players = ref({ loading: true, error: '', list: [] })
const leftId = ref('')
const rightId = ref('')
const leftKey = ref('')
const rightKey = ref('')
const radar = ref({ loading: false, error: '', left: null, right: null })

const leftPlayer = computed(() => players.value.list.find((item) => String(item.id) === String(leftId.value)))
const rightPlayer = computed(() => players.value.list.find((item) => String(item.id) === String(rightId.value)))
const leftOptions = computed(() => filterList(leftKey.value, rightId.value))
const rightOptions = computed(() => filterList(rightKey.value, leftId.value))
const aligned = computed(() => {
  const pack = [radar.value.left, radar.value.right].filter((item) => item?.indicators?.length)
  if (pack.length < 2) return { indicators: [], series: [] }
  return alignRadars(pack)
})

function filterList(keyword, exclude) {
  const text = keyword.trim().toLowerCase()
  return players.value.list.filter((item) => {
    if (exclude && String(item.id) === String(exclude)) return false
    if (!text) return true
    return `${item.name} ${item.teamName}`.toLowerCase().includes(text)
  }).slice(0, 8)
}

function choose(side, player) {
  if (side === 'left') {
    leftId.value = player.id
    leftKey.value = player.name
  } else {
    rightId.value = player.id
    rightKey.value = player.name
  }
}

function swap() {
  const id = leftId.value
  const key = leftKey.value
  leftId.value = rightId.value
  leftKey.value = rightKey.value
  rightId.value = id
  rightKey.value = key
}

function withName(data, player) {
  const named = { ...data, name: data.name || player?.name || '选手' }
  if (named.indicators.length) return named
  if (!player) return named
  const fallback = mapRadar(player, player.name)
  return fallback.indicators.length ? fallback : named
}

async function loadPlayers() {
  players.value = { loading: true, error: '', list: [] }
  try {
    const list = await fetchPlayers()
    players.value.list = list
    radar.value = { loading: true, error: '', left: null, right: null }
    const queryLeft = route.query.left
    if (queryLeft && list.some((item) => String(item.id) === String(queryLeft))) {
      const found = list.find((item) => String(item.id) === String(queryLeft))
      leftId.value = found.id
      leftKey.value = found.name
    } else if (list[0]) {
      leftId.value = list[0].id
      leftKey.value = list[0].name
    }
    const other = list.find((item) => String(item.id) !== String(leftId.value))
    if (other && !rightId.value) {
      rightId.value = other.id
      rightKey.value = other.name
    }
  } catch (error) {
    players.value.error = error.message || '加载失败'
  } finally {
    players.value.loading = false
  }
}

async function compare() {
  if (!leftId.value || !rightId.value || String(leftId.value) === String(rightId.value)) {
    radar.value = {
      loading: false,
      error: leftId.value && String(leftId.value) === String(rightId.value) ? '请选择两名不同选手' : '',
      left: null,
      right: null,
    }
    return
  }
  radar.value = { loading: true, error: '', left: null, right: null }
  try {
    const [left, right] = await Promise.all([fetchRadar(leftId.value), fetchRadar(rightId.value)])
    radar.value.left = withName(left, leftPlayer.value)
    radar.value.right = withName(right, rightPlayer.value)
    if (!radar.value.left.indicators.length || !radar.value.right.indicators.length) {
      radar.value.error = '雷达数据不足，无法对比'
    }
  } catch (error) {
    const leftFallback = leftPlayer.value ? mapRadar(leftPlayer.value, leftPlayer.value.name) : null
    const rightFallback = rightPlayer.value ? mapRadar(rightPlayer.value, rightPlayer.value.name) : null
    if (leftFallback?.indicators?.length && rightFallback?.indicators?.length) {
      radar.value.left = leftFallback
      radar.value.right = rightFallback
      radar.value.error = ''
    } else {
      radar.value.error = error.message || '加载失败'
    }
  } finally {
    radar.value.loading = false
  }
}

function cell(series, index) {
  const value = series?.values?.[index]
  return value == null ? '—' : displayNum(value, 2)
}

watch([leftId, rightId], compare)
onMounted(loadPlayers)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>选手对比</h1>
        <p>选择两名选手，叠合能力雷达</p>
      </div>
      <button type="button" class="btn-ghost" @click="swap">交换</button>
    </div>
    <StateBlock :loading="players.loading" :error="players.error" :empty="!players.list.length" empty-text="暂无可对比选手" @retry="loadPlayers">
      <div class="pickers">
        <section class="panel picker">
          <header class="panel-hd"><h2>选手 A</h2></header>
          <div class="panel-bd">
            <input v-model="leftKey" class="field" type="search" placeholder="搜索选手" />
            <button
              v-for="item in leftOptions"
              :key="item.id"
              type="button"
              class="opt"
              :class="{ on: String(item.id) === String(leftId) }"
              @click="choose('left', item)"
            >
              <TeamLogo :name="item.name" :src="item.avatar" :size="24" />
              <span class="ellipsis">{{ item.name }}</span>
              <small>{{ item.teamName }}</small>
            </button>
          </div>
        </section>
        <div class="vs">VS</div>
        <section class="panel picker">
          <header class="panel-hd"><h2>选手 B</h2></header>
          <div class="panel-bd">
            <input v-model="rightKey" class="field" type="search" placeholder="搜索选手" />
            <button
              v-for="item in rightOptions"
              :key="item.id"
              type="button"
              class="opt"
              :class="{ on: String(item.id) === String(rightId) }"
              @click="choose('right', item)"
            >
              <TeamLogo :name="item.name" :src="item.avatar" :size="24" />
              <span class="ellipsis">{{ item.name }}</span>
              <small>{{ item.teamName }}</small>
            </button>
          </div>
        </section>
      </div>
      <section class="panel result">
        <header class="panel-hd"><h2>雷达对比</h2></header>
        <StateBlock :loading="radar.loading" :error="radar.error" :empty="!aligned.series.length" @retry="compare">
          <RadarChart :indicators="aligned.indicators" :series="aligned.series" :height="380" />
          <table class="grid-table">
            <thead>
              <tr>
                <th>指标</th>
                <th>{{ aligned.series[0]?.name }}</th>
                <th>{{ aligned.series[1]?.name }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(axis, index) in aligned.indicators" :key="axis.name">
                <td>{{ axis.name }}</td>
                <td class="num" :class="{ win: Number(aligned.series[0]?.values?.[index]) > Number(aligned.series[1]?.values?.[index]) }">
                  {{ cell(aligned.series[0], index) }}
                </td>
                <td class="num" :class="{ win: Number(aligned.series[1]?.values?.[index]) > Number(aligned.series[0]?.values?.[index]) }">
                  {{ cell(aligned.series[1], index) }}
                </td>
              </tr>
            </tbody>
          </table>
        </StateBlock>
      </section>
    </StateBlock>
  </div>
</template>

<style scoped>
.pickers {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 64px minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}
.picker .field { width: 100%; margin-bottom: 8px; }
.opt {
  width: 100%;
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 7px 4px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  text-align: left;
}
.opt small { color: var(--faint); }
.opt.on,
.opt:hover { background: rgba(0, 212, 200, 0.08); }
.vs {
  height: 64px;
  margin-top: 48px;
  display: grid;
  place-items: center;
  color: var(--accent);
  font-weight: 700;
  letter-spacing: 0.08em;
}
.result { margin-top: 16px; }
@media (max-width: 800px) {
  .pickers { grid-template-columns: 1fr; }
  .vs { height: auto; margin: 0; }
}
</style>
