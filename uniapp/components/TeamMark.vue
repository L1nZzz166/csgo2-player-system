<script setup>
import { computed } from 'vue'
import { monogram, teamColors } from '../utils/ui'

const props = defineProps({
  name: { type: String, default: '' },
  size: { type: [Number, String], default: 40 },
  ring: { type: Boolean, default: false },
})

const style = computed(() => {
  const px = Number(props.size) || 40
  return {
    width: `${px}px`,
    height: `${px}px`,
    fontSize: `${Math.max(10, Math.round(px * 0.32))}px`,
    ...teamColors(props.name),
  }
})
</script>

<template>
  <span class="team-mark" :class="{ ring }" :style="style">{{ monogram(name) }}</span>
</template>

<style scoped>
.team-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  border-radius: 50%;
  color: #ffffff;
  font-weight: 800;
  letter-spacing: -0.02em;
  text-shadow: 0 1px 4px rgba(0, 0, 0, 0.28);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.18), 0 6px 14px rgba(0, 0, 0, 0.28);
  overflow: hidden;
}
.team-mark.ring { box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.22), 0 6px 14px rgba(0, 0, 0, 0.3); }
</style>
