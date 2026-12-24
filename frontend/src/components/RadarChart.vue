<script setup>
import { computed } from 'vue'
import ChartBox from './ChartBox.vue'
import { radarOption } from '@/utils/charts'

const props = defineProps({
  indicators: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] },
  height: { type: Number, default: 280 },
})

const option = computed(() => {
  if (!props.indicators.length || !props.series.length) return null
  return radarOption(props.indicators, props.series)
})
</script>

<template>
  <ChartBox :option="option" :height="height" />
</template>
