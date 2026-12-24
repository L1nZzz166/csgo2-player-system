<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import StateBlock from './StateBlock.vue'
import TeamLogo from './TeamLogo.vue'
import { delayStyle, formatRange, statusClass, statusText } from '@/utils/format'

const props = defineProps({
  events: { type: Array, default: () => [] },
  loading: Boolean,
  error: { type: String, default: '' },
  limit: { type: Number, default: 6 },
})
defineEmits(['retry'])

const router = useRouter()
const shown = computed(() => props.events.slice(0, props.limit))
function open(id) {
  if (id) router.push(`/events/${id}`)
}
</script>

<template>
  <section class="panel">
    <header class="panel-hd">
      <h2>近期重点赛事</h2>
      <router-link to="/events" class="more">查看赛事</router-link>
    </header>
    <div class="panel-bd">
      <StateBlock :loading="loading" :error="error" :empty="!shown.length" @retry="$emit('retry')">
        <ul class="list">
          <li
            v-for="(item, index) in shown"
            :key="item.id || item.name"
            class="item rise-in"
            :style="delayStyle(index)"
            @click="open(item.id)"
          >
            <TeamLogo :name="item.name" :src="item.logo" :size="32" />
            <div class="meta">
              <strong class="ellipsis">{{ item.name }}</strong>
              <span>{{ formatRange(item.startDate, item.endDate) }}</span>
            </div>
            <em class="tag" :class="statusClass(item.status)">{{ statusText(item.status, 'event') }}</em>
          </li>
        </ul>
      </StateBlock>
    </div>
  </section>
</template>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; }
.item {
  display: grid;
  grid-template-columns: 32px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 8px 4px;
  border-radius: 8px;
  cursor: pointer;
}
.item:hover { background: rgba(255, 255, 255, 0.03); }
.meta { min-width: 0; display: grid; }
.meta strong { font-weight: 600; }
.meta span { color: var(--faint); font-size: 12px; }
</style>
