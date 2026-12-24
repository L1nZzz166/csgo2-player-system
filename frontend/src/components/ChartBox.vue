<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import echarts from '@/utils/echarts'

const props = defineProps({
  option: { type: Object, default: null },
  height: { type: Number, default: 300 },
})
const emit = defineEmits(['chartClick'])

const el = ref(null)
let chart = null

function render(option) {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value)
  if (!option) {
    chart.clear()
    return
  }
  chart.setOption(option, true)
  chart.off('click')
  chart.on('click', (params) => emit('chartClick', params))
  chart.resize()
}

function resize() {
  chart && chart.resize()
}

onMounted(() => {
  render(props.option)
  window.addEventListener('resize', resize)
})

watch(() => props.option, (option) => render(option), { deep: true })

onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  chart && chart.dispose()
  chart = null
})
</script>

<template>
  <div class="chart-box" :style="{ height: `${height}px` }">
    <div ref="el" class="chart-canvas"></div>
  </div>
</template>

<style scoped>
.chart-box { width: 100%; }
.chart-canvas { width: 100%; height: 100%; }
</style>
