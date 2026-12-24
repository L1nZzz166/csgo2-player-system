<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import MatchGroup from '@/components/MatchGroup.vue'
import { fetchEventDetail } from '@/api/events'
import { fetchMatches } from '@/api/matches'
import { filterEventMatches } from '@/api/adapt'
import { formatPrize, formatRange, statusClass, statusText } from '@/utils/format'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const event = ref(null)
const matches = ref([])

const group = computed(() => {
  if (!event.value) return null
  return {
    key: String(event.value.id || event.value.name),
    eventId: event.value.id,
    eventName: event.value.name,
    matches: matches.value,
  }
})

async function load() {
  loading.value = true
  error.value = ''
  event.value = null
  matches.value = []
  try {
    const detail = await fetchEventDetail(route.params.id)
    event.value = detail.event
    if (detail.matches) {
      matches.value = filterEventMatches(detail.matches, detail.event)
    } else {
      const list = await fetchMatches({ event_id: detail.event.id || route.params.id, event_name: detail.event.name })
      matches.value = filterEventMatches(list, detail.event)
    }
  } catch (err) {
    error.value = err.message || '加载失败'
  } finally {
    loading.value = false
  }
}

watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <div class="page">
    <nav class="crumb">
      <router-link to="/events">赛事</router-link>
      <span>/</span>
      <span>{{ event?.name || '详情' }}</span>
    </nav>
    <StateBlock :loading="loading" :error="error" :empty="!event" @retry="load">
      <section v-if="event" class="hero panel">
        <TeamLogo :name="event.name" :src="event.logo" :size="64" />
        <div>
          <div class="line">
            <h1>{{ event.name }}</h1>
            <span class="tag" :class="statusClass(event.status)">{{ statusText(event.status, 'event') }}</span>
          </div>
          <p>{{ formatRange(event.startDate, event.endDate) }}</p>
        </div>
        <dl>
          <div><dt>地点</dt><dd>{{ event.location || '—' }}</dd></div>
          <div><dt>奖金</dt><dd>{{ formatPrize(event.prize) }}</dd></div>
          <div><dt>级别</dt><dd>{{ event.tier || '—' }}</dd></div>
          <div><dt>参赛队</dt><dd>{{ event.teamCount ?? '—' }}</dd></div>
        </dl>
      </section>
      <h2 class="block-title">相关比赛</h2>
      <StateBlock :loading="false" :empty="!matches.length" empty-text="暂无相关比赛">
        <MatchGroup v-if="group" :group="group" />
      </StateBlock>
    </StateBlock>
  </div>
</template>

<style scoped>
.hero {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 16px;
  padding: 18px;
  align-items: center;
}
.line { display: flex; align-items: center; gap: 10px; }
h1 { margin: 0; font-size: 24px; }
.hero p { margin: 6px 0 0; color: var(--muted); }
dl {
  grid-column: 1 / -1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin: 0;
}
dt { color: var(--faint); font-size: 12px; }
dd { margin: 4px 0 0; font-weight: 600; }
.block-title { margin: 18px 0 10px; font-size: 16px; }
@media (max-width: 800px) {
  dl { grid-template-columns: 1fr 1fr; }
}
</style>
