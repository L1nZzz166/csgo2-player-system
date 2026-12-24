<script setup>
import { computed } from 'vue'

const props = defineProps({
  points: { type: Array, default: () => [] },
  height: { type: Number, default: 172 },
})

const W = 340
const PAD = { left: 30, right: 16, top: 18, bottom: 26 }

const chart = computed(() => {
  const rows = props.points || []
  const ratings = rows.map((row) => Number(row.rating) || 0)
  const rawMin = Math.min(...ratings)
  const rawMax = Math.max(...ratings)
  const pad = Math.max(0.08, (rawMax - rawMin) * 0.18)
  const yMin = Math.max(0.4, Math.floor((rawMin - pad) * 10) / 10)
  const yMax = Math.min(2.1, Math.ceil((rawMax + pad) * 10) / 10)
  const innerW = W - PAD.left - PAD.right
  const innerH = props.height - PAD.top - PAD.bottom
  const x = (i) => PAD.left + (rows.length <= 1 ? innerW / 2 : (i / (rows.length - 1)) * innerW)
  const y = (v) => PAD.top + innerH - ((v - yMin) / (yMax - yMin || 1)) * innerH
  const line = ratings.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const area = `${line} L${x(rows.length - 1).toFixed(1)},${PAD.top + innerH} L${x(0).toFixed(1)},${PAD.top + innerH} Z`
  const pts = ratings.map((v, i) => ({
    x: x(i),
    y: y(v),
    value: v,
    label: String(rows[i]?.start_time || '').slice(5, 10),
  }))
  const ticks = [0, 1, 2, 3].map((n) => {
    const value = yMin + ((yMax - yMin) / 3) * n
    return { value: value.toFixed(1), y: y(value) }
  })
  const labelIndexes = [0, Math.floor((rows.length - 1) / 2), rows.length - 1].filter((v, i, arr) => v >= 0 && arr.indexOf(v) === i)
  const labels = labelIndexes.map((i) => ({ x: x(i), text: pts[i].label, anchor: i === 0 ? 'start' : i === rows.length - 1 ? 'end' : 'middle' }))
  const last = pts[pts.length - 1] || null
  return { line, area, pts, ticks, labels, last, rows }
})
</script>

<template>
  <div class="rating-chart">
    <svg :viewBox="`0 0 ${W} ${height}`" role="img" aria-label="Rating 趋势图">
      <defs>
        <linearGradient id="ratingArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#c9410b" stop-opacity="0.34" />
          <stop offset="100%" stop-color="#c9410b" stop-opacity="0" />
        </linearGradient>
      </defs>
      <g class="grid">
        <line v-for="tick in chart.ticks" :key="tick.value" :x1="PAD.left" :x2="W - PAD.right" :y1="tick.y" :y2="tick.y" />
      </g>
      <g class="axis-text">
        <text v-for="tick in chart.ticks" :key="`y${tick.value}`" :x="PAD.left - 7" :y="tick.y + 3" text-anchor="end">{{ tick.value }}</text>
        <text v-for="item in chart.labels" :key="`${item.text}-${item.x}`" :x="item.x" :y="height - 6" :text-anchor="item.anchor">{{ item.text }}</text>
      </g>
      <path :d="chart.area" fill="url(#ratingArea)" />
      <path :d="chart.line" fill="none" stroke="#d75e2e" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
      <template v-if="chart.last">
        <line :x1="chart.last.x" :x2="chart.last.x" :y1="chart.last.y" :y2="PAD.top + height - PAD.top - PAD.bottom" stroke="rgba(201, 65, 11, 0.35)" stroke-width="1" stroke-dasharray="3 3" />
        <circle
          v-for="(point, index) in chart.pts"
          :key="index"
          :cx="point.x"
          :cy="point.y"
          :r="index === chart.pts.length - 1 ? 4.5 : 2.2"
          :fill="index === chart.pts.length - 1 ? '#171412' : '#1b1816'"
          stroke="#d75e2e"
          :stroke-width="index === chart.pts.length - 1 ? 2.4 : 1.4"
        />
        <g :transform="`translate(${Math.min(chart.last.x - 26, W - PAD.right - 52)}, ${Math.max(2, chart.last.y - 30)})`">
          <rect width="52" height="21" rx="7" fill="#221e1a" stroke="rgba(201, 65, 11, 0.42)" stroke-width="1" />
          <text x="26" y="14.5" text-anchor="middle" class="callout-text">{{ chart.last.value.toFixed(2) }}</text>
        </g>
      </template>
    </svg>
  </div>
</template>

<style scoped>
.rating-chart { width: 100%; }
.rating-chart svg { display: block; width: 100%; height: auto; overflow: visible; }
.grid line { stroke: rgba(255, 255, 255, 0.07); stroke-width: 1; stroke-dasharray: 3 4; }
.axis-text text { fill: #718799; font-size: 9px; font-family: inherit; }
.callout-text { fill: #f2b8a2; font-size: 10px; font-weight: 700; font-family: inherit; }
</style>
