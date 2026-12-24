<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { getRankings } from '../../api/request'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const error = ref('')
const list = ref([])
const total = ref(0)
const region = ref(props.query.region || '')
let requestId = 0

const regions = [
  { value: '', label: '全部' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
  { value: 'ALL', label: '全球' },
]

const podium = computed(() => list.value.slice(0, 3))
const rest = computed(() => list.value.slice(3))
const maxPoints = computed(() => Math.max(1, ...list.value.map((team) => Number(team.ranking_points) || 0)))

function barWidth(points) {
  return `${Math.max(8, Math.round((Number(points) / maxPoints.value) * 100))}%`
}

function medalClass(rank) {
  return rank === 1 ? 'gold' : rank === 2 ? 'silver' : rank === 3 ? 'bronze' : ''
}

async function load() {
  const current = ++requestId
  loading.value = true
  error.value = ''
  try {
    const data = await getRankings({ page: 1, size: 100, region: region.value || undefined })
    if (current !== requestId) return
    list.value = data.list || []
    total.value = Number(data.total || list.value.length)
  } catch (err) {
    if (current !== requestId) return
    error.value = err?.message || '排行加载失败'
    list.value = []
  } finally {
    if (current === requestId) loading.value = false
  }
}

watch(region, load)
onMounted(load)
</script>

<template>
  <view class="page inner teams-page">
    <PageHeader title="战队排行" :subtitle="`${total} 支战队 · 2025–2026 赛季积分榜`" />

    <div class="chips region-filter">
      <button
        v-for="item in regions"
        :key="item.value"
        class="chip"
        :class="{ on: region === item.value }"
        type="button"
        @click="region = item.value"
      >
        {{ item.label }}
      </button>
    </div>

    <template v-if="loading">
      <view class="skeleton podium-skeleton"></view>
      <view class="skeleton list-skeleton"></view>
    </template>
    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else-if="list.length">
      <!-- 前三名 -->
      <view class="podium">
        <button
          v-for="team in podium"
          :key="team.id"
          class="podium-card"
          :class="medalClass(team.rank)"
          type="button"
          @click="nav(`/pages/team/team?id=${team.id}`)"
        >
          <div class="podium-head">
            <span class="medal" :class="medalClass(team.rank)">{{ team.rank }}</span>
            <span class="podium-region">{{ team.region_label || team.region }}</span>
          </div>
          <TeamLogo :name="team.short_name || team.name" :size="42" />
          <b>{{ team.short_name || team.name }}</b>
          <span class="podium-points">{{ team.ranking_points }}<small>分</small></span>
        </button>
      </view>

      <!-- 其余排名 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">{{ region ? '完整榜单' : '4 名之后' }}</h3>
          <div class="section-sub">按赛季积分从高到低排列</div>
        </div>
        <span class="section-note">{{ total }} 支</span>
      </div>
      <view class="rank-card">
        <button
          v-for="(team, index) in (region ? list : rest)"
          :key="team.id"
          class="team-row"
          type="button"
          @click="nav(`/pages/team/team?id=${team.id}`)"
        >
          <span class="row-rank" :class="medalClass(team.rank || index + 1)">{{ team.rank || index + 4 }}</span>
          <TeamLogo :name="team.short_name || team.name" :size="34" />
          <span class="grow row-info">
            <span class="row-top">
              <b>{{ team.name }}</b>
              <span class="row-pts">{{ team.ranking_points }}</span>
            </span>
            <span class="row-sub">{{ team.region_label || team.region }} · {{ team.country }}</span>
            <span class="row-bar"><i :style="{ width: barWidth(team.ranking_points) }"></i></span>
          </span>
          <AppIcon name="chevron-right" :size="15" />
        </button>
      </view>
    </template>
    <view v-else class="state">该赛区暂无战队</view>

    <div class="teams-foot">排名依据赛季积分；点击战队可查看阵容与核心选手。</div>
  </view>
</template>

<style scoped>
.teams-page { padding-top: env(safe-area-inset-top); }
.teams-page .page-head { margin-bottom: 10px; }
.region-filter { margin-bottom: 12px; }
.section-note { font-size: 10.5px; color: var(--muted); padding-top: 4px; }

.podium { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.podium-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 11px 6px 12px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  text-align: center;
  transition: transform 0.16s;
}
.podium-card:active { transform: scale(0.96); }
.podium-card.gold { border-color: rgba(217, 173, 98, 0.4); background: linear-gradient(165deg, rgba(217, 173, 98, 0.14), #1f1c1a 68%); }
.podium-card.silver { border-color: rgba(207, 215, 221, 0.32); }
.podium-card.bronze { border-color: rgba(198, 170, 121, 0.34); }
.podium-head { display: flex; align-items: center; justify-content: space-between; width: 100%; margin-bottom: 3px; }
.medal { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 7px; font-size: 11px; font-weight: 850; font-style: italic; color: var(--muted); background: rgba(255, 255, 255, 0.06); }
.medal.gold { color: #34260d; background: #ebcf9e; }
.medal.silver { color: #3a3633; background: linear-gradient(140deg, #f0f3f6, #bbc5cd); }
.medal.bronze { color: #302513; background: #dcc193; }
.podium-region { font-size: 8.5px; color: var(--muted); white-space: nowrap; }
.podium-card b { max-width: 100%; font-size: 12px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.podium-points { font-size: 15px; font-weight: 850; color: var(--accent); font-variant-numeric: tabular-nums; line-height: 1.1; }
.podium-card.gold .podium-points { color: var(--amber); }
.podium-points small { margin-left: 1px; font-size: 8.5px; font-weight: 500; color: var(--muted); }

.rank-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); }
.team-row { display: flex; align-items: center; gap: 9px; width: 100%; padding: 11px 0; text-align: left; }
.team-row + .team-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.team-row:active { opacity: 0.75; }
.row-rank { width: 20px; flex: 0 0 auto; text-align: center; font-size: 12.5px; font-weight: 800; font-style: italic; color: var(--muted); }
.row-rank.gold { color: #deb266; }
.row-rank.silver { color: #d4dbe0; }
.row-rank.bronze { color: #c6aa79; }
.row-info { display: flex; flex-direction: column; min-width: 0; }
.row-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.row-top b { font-size: 12.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row-pts { flex: 0 0 auto; font-size: 12.5px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }
.row-sub { margin-top: 1px; font-size: 10px; color: var(--muted); }
.row-bar { height: 3px; margin-top: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.row-bar i { display: block; height: 100%; border-radius: 5px; background: #933915; }
.team-row > .app-icon { flex: 0 0 auto; color: #5c7080; }

.teams-foot { padding: 18px 0 4px; text-align: center; font-size: 9.5px; color: #5c7080; }
.podium-skeleton { height: 132px; border-radius: 14px; }
.list-skeleton { height: 320px; margin-top: 18px; border-radius: 14px; }
</style>
