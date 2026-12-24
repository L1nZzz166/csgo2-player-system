<script setup>
import { computed } from 'vue'

const props = defineProps({
  categories: { type: Array, default: () => [] },
  values: { type: Array, default: () => [] },
  secondary: { type: Array, default: () => [] },
  mode: { type: String, default: 'matches' },
  height: { type: Number, default: 168 },
})

const W = 340
const PAD = { left: 28, right: 14, top: 14, bottom: 26 }

const chart = computed(() => {
  const cats = props.categories || []
  const values = (props.values || []).map((v) => Number(v) || 0)
  const secondary = (props.secondary || []).map((v) => Number(v) || 0)
  const maxRaw = Math.max(1, ...values, ...secondary)
  const step = maxRaw <= 10 ? 5 : maxRaw <= 40 ? 10 : Math.ceil(maxRaw / 4 / 10) * 10
  const max = Math.ceil(maxRaw / step) * step
  const innerW = W - PAD.left - PAD.right
  const innerH = props.height - PAD.top - PAD.bottom
  const x = (i) => PAD.left + (cats.length <= 1 ? innerW / 2 : (i / (cats.length - 1)) * innerW)
  const y = (v) => PAD.top + innerH - (v / max) * innerH
  const line = values.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const area = `${line} L${x(values.length - 1).toFixed(1)},${PAD.top + innerH} L${x(0).toFixed(1)},${PAD.top + innerH} Z`
  const line2 = secondary.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const ticks = [0, 1, 2, 3].map((n) => {
    const value = Math.round((max / 3) * n)
    return { value, y: y(value) }
  })
  const labelIdx = [0, Math.floor((cats.length - 1) / 3), Math.floor(((cats.length - 1) * 2) / 3), cats.length - 1]
    .filter((v, i, arr) => v >= 0 && arr.indexOf(v) === i)
  const labels = labelIdx.map((i) => ({ x: x(i), text: String(cats[i] || '').slice(2) }))
  const points = values.map((v, i) => ({ x: x(i), y: y(v), v }))
  return { line, area, line2, ticks, labels, points, last: points[points.length - 1], cats, values, secondary }
})
</script>

<template>
  <div class="trend-chart">
    <svg :viewBox="`0 0 ${W} ${height}`" preserveAspectRatio="none" role="img" aria-label="月度趋势图">
      <defs>
        <linearGradient id="trendArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#c9410b" stop-opacity="0.42" />
          <stop offset="100%" stop-color="#c9410b" stop-opacity="0" />
        </linearGradient>
        <linearGradient id="trendArea2" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#d9ad62" stop-opacity="0.22" />
          <stop offset="100%" stop-color="#d9ad62" stop-opacity="0" />
        </linearGradient>
      </defs>
      <g class="grid">
        <line v-for="tick in chart.ticks" :key="tick.value" :x1="PAD.left" :x2="W - PAD.right" :y1="tick.y" :y2="tick.y" />
      </g>
      <g class="axis-text">
        <text v-for="tick in chart.ticks" :key="`y${tick.value}`" :x="PAD.left - 6" :y="tick.y + 3" text-anchor="end">{{ tick.value }}</text>
        <text v-for="item in chart.labels" :key="item.text" :x="item.x" :y="height - 6" text-anchor="middle">{{ item.text }}</text>
      </g>
      <template v-if="mode === 'win'">
        <path v-if="chart.line2" :d="`${chart.line2} L${chart.points[chart.points.length - 1].x},${PAD.top + height - PAD.top - PAD.bottom}`" fill="url(#trendArea2)" />
        <path v-if="chart.line2" :d="chart.line2" fill="none" stroke="#d9ad62" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
      </template>
      <template v-else>
        <path :d="chart.area" fill="url(#trendArea)" />
        <path :d="chart.line" fill="none" stroke="#c9410b" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
      </template>
      <line v-if="mode === 'win'" :d="chart.line" fill="none" stroke="#c9410b" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
      <g v-if="mode !== 'win'">
        <circle v-for="(p, i) in chart.points" :key="i" :cx="p.x" :cy="p.y" :r="i === chart.points.length - 1 ? 3.6 : 1.6" :fill="i === chart.points.length - 1 ? '#c9410b' : '#181513'" stroke="#c9410b" stroke-width="1.4" />
      </g>
      <g v-if="chart.last">
        <circle :cx="chart.last.x" :cy="chart.last.y" r="4" fill="#d9ad62" v-if="mode === 'win'" />
      </g>
    </svg>
  </div>
</template>

<style scoped>
.trend-chart { width: 100%; }
.trend-chart svg { display: block; width: 100%; height: auto; overflow: visible; }
.grid line { stroke: rgba(255, 255, 255, 0.07); stroke-width: 1; stroke-dasharray: 3 4; }
.axis-text text { fill: #718799; font-size: 9px; font-family: inherit; }
</style>
