<script setup>
import { computed, ref, watch } from 'vue'
import { mediaUrl } from '@/utils/format'

const props = defineProps({
  src: { type: String, default: '' },
  name: { type: String, default: '' },
  size: { type: Number, default: 28 },
})

const broken = ref(false)
watch(() => props.src, () => { broken.value = false })

const letter = computed(() => {
  const text = String(props.name || '?').trim()
  return text ? text.slice(0, 1).toUpperCase() : '?'
})

const box = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  background: 'linear-gradient(160deg, #fbfcfe, #e7ecf4)',
  color: '#1a2433',
  fontSize: `${Math.max(11, Math.round(props.size * 0.42))}px`,
}))
</script>

<template>
  <span class="logo" :style="box">
    <img v-if="src && !broken" :src="mediaUrl(src)" :alt="name" @error="broken = true" />
    <template v-else>{{ letter }}</template>
  </span>
</template>

<style scoped>
.logo {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  overflow: hidden;
  border-radius: 28%;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.75), 0 4px 10px rgba(0, 0, 0, 0.22);
  color: #1a2433;
  font-weight: 700;
}
img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}
</style>
