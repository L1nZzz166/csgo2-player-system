<script setup>
import MatchCard from './MatchCard.vue'
import { delayStyle } from '@/utils/format'

defineProps({
  group: { type: Object, required: true },
  index: { type: Number, default: 0 },
})
</script>

<template>
  <section class="group rise-in" :style="delayStyle(index)">
    <header>
      <router-link v-if="group.eventId" :to="`/events/${group.eventId}`" class="link ellipsis">{{ group.eventName }}</router-link>
      <strong v-else class="ellipsis">{{ group.eventName }}</strong>
      <span>{{ group.matches.length }} 场</span>
    </header>
    <MatchCard v-for="item in group.matches" :key="item.id" :match="item" />
  </section>
</template>

<style scoped>
.group {
  background: transparent;
  padding: 0 0 8px;
}
header {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 36px;
  padding: 8px 4px 4px;
}
header strong,
header a { font-weight: 600; min-width: 0; }
header span { margin-left: auto; color: var(--faint); font-size: 12px; }
</style>
