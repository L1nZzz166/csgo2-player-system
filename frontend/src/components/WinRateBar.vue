<script setup>
import { computed, onMounted, ref } from 'vue'

const props = defineProps({
  value: { type: Number, default: null },
})

const go = ref(false)
const pct = computed(() => {
  if (props.value == null || Number.isNaN(Number(props.value))) return null
  return Math.max(0, Math.min(100, Number(props.value)))
})
const width = computed(() => (pct.value == null ? '0%' : `${pct.value}%`))
const text = computed(() => (pct.value == null ? '—' : `${Math.round(pct.value)}%`))
const tone = computed(() => {
  if (pct.value == null) return ''
  return pct.value >= 50 ? 'is-win' : 'is-loss'
})

onMounted(() => {
  requestAnimationFrame(() => { go.value = true })
})
</script>

<template>
  <div class="wr" :title="text">
    <div class="wr-track">
      <div class="wr-fill" :class="[tone, { go }]" :style="{ '--w': width }"></div>
    </div>
    <span class="num">{{ text }}</span>
  </div>
</template>

<style scoped>
.wr {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 6px;
  align-items: center;
  min-width: 72px;
}
.wr-track {
  height: 6px;
  border-radius: 4px;
  background: #2a3140;
  overflow: hidden;
}
.wr-fill {
  height: 100%;
  width: 0;
  border-radius: inherit;
  background: var(--accent);
}
.wr-fill.is-win { background: linear-gradient(90deg, #149864, var(--win)); }
.wr-fill.is-loss { background: linear-gradient(90deg, #9d3140, var(--loss)); }
.wr-fill.go { width: var(--w); transition: width 0.8s cubic-bezier(0.22, 0.8, 0.24, 1); }
.num {
  color: var(--muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
@media (prefers-reduced-motion: reduce) {
  .wr-fill.go { transition: none; width: var(--w); }
}
</style>
