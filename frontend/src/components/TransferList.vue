<script setup>
import { computed } from 'vue'
import StateBlock from './StateBlock.vue'
import TeamLogo from './TeamLogo.vue'
import { delayStyle, formatRange } from '@/utils/format'

const props = defineProps({
  items: { type: Array, default: () => [] },
  loading: Boolean,
  error: { type: String, default: '' },
  limit: { type: Number, default: 0 },
  framed: { type: Boolean, default: true },
})
defineEmits(['retry'])

const shown = computed(() => (props.limit > 0 ? props.items.slice(0, props.limit) : props.items))
function day(value) {
  return formatRange(value, '')
}
</script>

<template>
  <component :is="framed ? 'section' : 'div'" :class="{ panel: framed }">
    <header v-if="framed" class="panel-hd">
      <h2>转会记录</h2>
      <router-link to="/players/transfer" class="more">更多</router-link>
    </header>
    <div :class="{ 'panel-bd': framed }">
      <StateBlock :loading="loading" :error="error" :empty="!shown.length" @retry="$emit('retry')">
        <ul class="list">
          <li v-for="(item, index) in shown" :key="item.id" class="item rise-in" :style="delayStyle(index)">
            <TeamLogo :name="item.playerName" :src="item.avatar" :size="28" />
            <div class="meta">
              <router-link v-if="item.playerId" :to="`/players/${item.playerId}`" class="link">{{ item.playerName }}</router-link>
              <strong v-else>{{ item.playerName }}</strong>
              <p>
                <span>{{ item.fromTeam }}</span>
                <i>→</i>
                <span>{{ item.toTeam }}</span>
              </p>
            </div>
            <time>{{ day(item.date) }}</time>
          </li>
        </ul>
      </StateBlock>
    </div>
  </component>
</template>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; }
.item {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 8px 4px;
}
.meta { min-width: 0; }
.meta p {
  margin: 2px 0 0;
  color: var(--muted);
  font-size: 12px;
  display: flex;
  gap: 6px;
}
.meta i { color: var(--accent); font-style: normal; }
time { color: var(--faint); font-size: 12px; white-space: nowrap; }
</style>
