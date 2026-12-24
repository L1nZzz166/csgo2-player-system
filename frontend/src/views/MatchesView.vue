<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import DateStrip from '@/components/DateStrip.vue'
import MatchGroup from '@/components/MatchGroup.vue'
import StateBlock from '@/components/StateBlock.vue'
import { fetchMatches } from '@/api/matches'
import { daysInMonth, formatDayLabel, pad, todayStr } from '@/utils/format'

const today = parseDate(todayStr())
const year = ref(today.y)
const month = ref(today.m)
const date = ref(todayStr())
const liveOnly = ref(false)
const state = ref({ loading: true, error: '', list: [] })

const years = computed(() => {
  const current = new Date().getFullYear()
  return Array.from({ length: 8 }, (_, index) => current - 5 + index)
})
const months = Array.from({ length: 12 }, (_, index) => index + 1)
const groups = computed(() => groupMatches(state.value.list))

function parseDate(value) {
  const [y, m, d] = String(value).split('-').map(Number)
  return { y, m, d }
}

function syncDate(nextYear, nextMonth) {
  const limit = daysInMonth(nextYear, nextMonth)
  const day = Math.min(parseDate(date.value).d || 1, limit)
  date.value = `${nextYear}-${pad(nextMonth)}-${pad(day)}`
}

function shift(step) {
  const cursor = new Date(year.value, month.value - 1 + step, 1)
  year.value = cursor.getFullYear()
  month.value = cursor.getMonth() + 1
  syncDate(year.value, month.value)
}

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

async function load() {
  state.value = { ...state.value, loading: true, error: '' }
  try {
    state.value.list = await fetchMatches({
      date: date.value,
      live_only: liveOnly.value ? 1 : undefined,
    })
  } catch (error) {
    state.value.list = []
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

watch([year, month], () => syncDate(year.value, month.value))
watch([date, liveOnly], load)
onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>赛事日历</h1>
        <p>{{ formatDayLabel(date) }} · 按赛事分组</p>
      </div>
    </div>
    <div class="toolbar">
      <button type="button" class="btn-ghost" @click="shift(-1)">上个月</button>
      <select v-model.number="year" class="select" aria-label="年份">
        <option v-for="item in years" :key="item" :value="item">{{ item }}年</option>
      </select>
      <select v-model.number="month" class="select" aria-label="月份">
        <option v-for="item in months" :key="item" :value="item">{{ item }}月</option>
      </select>
      <button type="button" class="btn-ghost" @click="shift(1)">下个月</button>
      <label class="switch">
        <input v-model="liveOnly" type="checkbox" />
        <i></i>
        只看进行中
      </label>
    </div>
    <DateStrip :year="year" :month="month" v-model="date" />
    <StateBlock
      :loading="state.loading"
      :error="state.error"
      :empty="!groups.length"
      empty-text="这一天没有比赛"
      @retry="load"
    >
      <div class="groups">
        <MatchGroup v-for="(group, index) in groups" :key="group.key" :group="group" :index="index" />
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.groups { display: grid; gap: 12px; }
</style>
