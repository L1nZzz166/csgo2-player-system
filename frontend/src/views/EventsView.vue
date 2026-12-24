<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import { fetchEvents } from '@/api/events'
import { delayStyle, formatPrize, formatRange, statusClass, statusText } from '@/utils/format'

const router = useRouter()
const status = ref('')
const mode = ref('card')
const state = ref({ loading: true, error: '', list: [] })

const filters = [
  { value: '', label: '全部' },
  { value: 'live', label: '进行中' },
  { value: 'upcoming', label: '即将开始' },
  { value: 'finished', label: '已结束' },
]

const shown = computed(() => {
  if (!status.value) return state.value.list
  if (!state.value.list.some((item) => item.status)) return state.value.list
  return state.value.list.filter((item) => item.status === status.value)
})

async function load() {
  state.value.loading = true
  state.value.error = ''
  try {
    state.value.list = await fetchEvents(status.value)
  } catch (error) {
    state.value.list = []
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

function open(id) {
  if (id) router.push(`/events/${id}`)
}

watch(status, load)
onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>赛事</h1>
        <p>按状态查看进行中、即将开始与已结束的赛事</p>
      </div>
      <div class="chips">
        <button type="button" class="chip" :class="{ on: mode === 'card' }" @click="mode = 'card'">卡片</button>
        <button type="button" class="chip" :class="{ on: mode === 'list' }" @click="mode = 'list'">列表</button>
      </div>
    </div>
    <div class="chips filters">
      <button
        v-for="item in filters"
        :key="item.label"
        type="button"
        class="chip"
        :class="{ on: status === item.value }"
        @click="status = item.value"
      >
        {{ item.label }}
      </button>
    </div>
    <StateBlock :loading="state.loading" :error="state.error" :empty="!shown.length" @retry="load">
      <div v-if="mode === 'card'" class="cards">
        <article
          v-for="(item, index) in shown"
          :key="item.id || item.name"
          class="event-card rise-in"
          :style="delayStyle(index)"
          @click="open(item.id)"
        >
          <TeamLogo :name="item.name" :src="item.logo" :size="42" />
          <div class="body">
            <div class="line">
              <h2 class="ellipsis">{{ item.name }}</h2>
              <span class="tag" :class="statusClass(item.status)">{{ statusText(item.status, 'event') }}</span>
            </div>
            <p>{{ formatRange(item.startDate, item.endDate) }}</p>
            <p>{{ item.location || '地点待定' }} · 奖金 {{ formatPrize(item.prize) }}</p>
          </div>
        </article>
      </div>
      <div v-else class="panel">
        <table class="grid-table">
          <thead>
            <tr>
              <th>赛事</th>
              <th>时间</th>
              <th>地点</th>
              <th>奖金</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, index) in shown" :key="item.id || item.name" class="rise-in" :style="delayStyle(index)" @click="open(item.id)">
              <td>
                <div class="who">
                  <TeamLogo :name="item.name" :src="item.logo" :size="24" />
                  <span>{{ item.name }}</span>
                </div>
              </td>
              <td>{{ formatRange(item.startDate, item.endDate) }}</td>
              <td>{{ item.location || '—' }}</td>
              <td>{{ formatPrize(item.prize) }}</td>
              <td><span class="tag" :class="statusClass(item.status)">{{ statusText(item.status, 'event') }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.filters { margin-bottom: 14px; }
.event-card {
  display: flex;
  gap: 12px;
  padding: 14px;
  background: var(--bg-2);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  cursor: pointer;
}
.event-card:hover { border-color: rgba(0, 212, 200, 0.45); }
.body { min-width: 0; flex: 1; }
.line { display: flex; align-items: center; gap: 8px; }
h2 { margin: 0; font-size: 15px; min-width: 0; }
p { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
.who { display: flex; align-items: center; gap: 8px; }
</style>
