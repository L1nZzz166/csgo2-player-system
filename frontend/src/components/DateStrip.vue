<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { daysInMonth, todayStr } from '@/utils/format'

const props = defineProps({
  year: { type: Number, required: true },
  month: { type: Number, required: true },
  modelValue: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue'])

const scroller = ref(null)
const today = todayStr()
const weeks = ['日', '一', '二', '三', '四', '五', '六']

const days = computed(() => {
  const total = daysInMonth(props.year, props.month)
  return Array.from({ length: total }, (_, index) => {
    const day = index + 1
    const value = `${props.year}-${String(props.month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
    const week = weeks[new Date(props.year, props.month - 1, day).getDay()]
    return { day, value, week, today: value === today }
  })
})

function pick(value) {
  emit('update:modelValue', value)
}

async function scrollCurrent() {
  await nextTick()
  const node = scroller.value?.querySelector('.day.on, .day.today')
  node?.scrollIntoView({ inline: 'center', block: 'nearest' })
}

watch(() => [props.modelValue, props.year, props.month], scrollCurrent, { immediate: true })
</script>

<template>
  <div ref="scroller" class="strip">
    <button
      v-for="item in days"
      :key="item.value"
      type="button"
      class="day"
      :class="{ on: item.value === modelValue, today: item.today }"
      @click="pick(item.value)"
    >
      <small>{{ item.week }}</small>
      <strong>{{ item.day }}</strong>
    </button>
  </div>
</template>

<style scoped>
.strip {
  position: relative;
  display: flex;
  gap: 2px;
  overflow-x: auto;
  padding: 8px 0 14px;
}
.strip::before {
  content: "";
  position: absolute;
  left: 8px;
  right: 8px;
  top: 42px;
  height: 2px;
  background: linear-gradient(90deg, transparent, #00d4c8 12%, #00d4c8 88%, transparent);
}
.day {
  position: relative;
  z-index: 1;
  flex: 0 0 46px;
  border: 0;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}
.day strong {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: #1a1d24;
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
}
.day small { font-size: 11px; }
.day.today strong { box-shadow: inset 0 0 0 1px rgba(0, 212, 200, 0.7); }
.day.on strong { background: var(--accent); color: #06211f; }
</style>
