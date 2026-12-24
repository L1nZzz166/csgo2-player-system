<script setup>
import { computed, ref, watch } from 'vue'
import TeamMark from './TeamMark.vue'
import { teamLogoUrl } from '../utils/teams'

const props = defineProps({
  name: { type: String, default: '' },
  shortName: { type: String, default: '' },
  size: { type: [Number, String], default: 40 },
  ring: { type: Boolean, default: false },
})

const failed = ref(false)
const src = computed(() => teamLogoUrl(props.name) || teamLogoUrl(props.shortName))
watch(() => [props.name, props.shortName], () => { failed.value = false })

const boxStyle = computed(() => {
  const px = Number(props.size) || 40
  return {
    width: `${px}px`,
    height: `${px}px`,
    padding: `${Math.max(3, Math.round(px * 0.13))}px`,
    borderRadius: `${Math.max(8, Math.round(px * 0.28))}px`,
  }
})
</script>

<template>
  <span v-if="src && !failed" class="team-logo" :class="{ ring }" :style="boxStyle">
    <img :src="src" :alt="name || shortName" loading="lazy" @error="failed = true" />
  </span>
  <TeamMark v-else :name="name || shortName" :size="size" :ring="ring" />
</template>

<style scoped>
.team-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  background: linear-gradient(160deg, #fcfdfd, #eaeef1);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.7), 0 4px 10px rgba(0, 0, 0, 0.28);
  overflow: hidden;
}
.team-logo.ring { box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.7), 0 8px 16px rgba(0, 0, 0, 0.3); }
.team-logo img { display: block; width: 100%; height: 100%; object-fit: contain; }
</style>
