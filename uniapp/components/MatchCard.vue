<script setup>
import { computed, inject } from 'vue'
import TeamLogo from './TeamLogo.vue'
import AppIcon from './AppIcon.vue'
import { mapIcon, mapLabel } from '../utils/maps'
import { formatDate, formatTime } from '../utils/ui'

const props = defineProps({
  match: { type: Object, required: true },
  compact: { type: Boolean, default: false },
  // 时间轴按比赛日分组后，卡片内只显示开赛时刻，避免重复日期
  timeOnly: { type: Boolean, default: false },
})
const emit = defineEmits(['open'])
const nav = inject('nav')

const status = computed(() => props.match.status || 'upcoming')
const hasMap = computed(() => Boolean(props.match.map_name))
const icon = computed(() => (hasMap.value ? mapIcon(props.match.map_name) : ''))
const label = computed(() => (hasMap.value ? mapLabel(props.match.map_name) : (props.match.stage || '赛程待定')))
const team1Name = computed(() => props.match.team1_name || props.match.team1?.name || '主队')
const team2Name = computed(() => props.match.team2_name || props.match.team2?.name || '客队')
const score1 = computed(() => props.match.score1 ?? props.match.team1_score ?? 0)
const score2 = computed(() => props.match.score2 ?? props.match.team2_score ?? 0)
const statusText = computed(() => props.match.status_label || (status.value === 'live' ? '进行中' : status.value === 'finished' ? '已结束' : '未开始'))
const timeText = computed(() => {
  if (props.timeOnly) return formatTime(props.match.start_time)
  return `${formatDate(props.match.start_time)} ${formatTime(props.match.start_time)}`
})

function open() {
  if (emit) emit('open', props.match)
  nav(`/pages/detail/detail?id=${props.match.id}`)
}

// 点队名 / 队标直接进战队页（有战队 ID 时），不触发整卡跳转
function openTeam(team) {
  const id = team && typeof team === 'object' ? team.id : null
  if (id) nav(`/pages/team/team?id=${id}`)
}
</script>

<template>
  <view class="match-card" :class="[status, { compact }]" @click="open">
    <i class="mc-rail" aria-hidden="true"></i>
    <div class="mc-top">
      <span class="mc-event"><i class="tier">{{ match.event_tier || 'A' }}</i>{{ match.event_name || 'CS2 赛事' }}</span>
      <span class="mc-status" :class="status">
        <i v-if="status === 'live'" class="live-dot"></i>{{ statusText }}
      </span>
    </div>
    <div class="mc-body">
      <button class="mc-team" type="button" @click.stop="openTeam(match.team1)">
        <TeamLogo :name="team1Name" :size="compact ? 28 : 34" />
        <span class="mc-name">{{ team1Name }}</span>
      </button>
      <div class="mc-center">
        <template v-if="status === 'upcoming'">
          <strong class="mc-vs">VS</strong>
          <span class="mc-time">{{ timeText }}</span>
        </template>
        <template v-else>
          <strong class="mc-score" :class="{ live: status === 'live' }">
            {{ score1 }}<i>:</i>{{ score2 }}
          </strong>
          <span class="mc-time">{{ timeText }}</span>
        </template>
      </div>
      <button class="mc-team right" type="button" @click.stop="openTeam(match.team2)">
        <span class="mc-name">{{ team2Name }}</span>
        <TeamLogo :name="team2Name" :size="compact ? 28 : 34" />
      </button>
    </div>
    <div class="mc-foot">
      <span class="mc-map">
        <img v-if="icon" :src="icon" :alt="label" />
        {{ label }}
      </span>
      <span class="mc-meta">
        {{ match.format_label || match.format || 'BO3' }} · {{ match.region_label || match.region || '全球' }}
        <AppIcon name="chevron-right" :size="12" />
      </span>
    </div>
  </view>
</template>

<style scoped>
.match-card {
  position: relative;
  padding: 12px 13px 0 16px;
  margin-bottom: 10px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease;
}
.match-card:active { transform: scale(0.985); border-color: var(--line-strong); }
.mc-rail { position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--line); }
.match-card.live { border-color: rgba(229, 72, 77, 0.32); }
.match-card.live .mc-rail { background: var(--red); }
.match-card.upcoming .mc-rail { background: var(--accent); }
.match-card.finished .mc-rail { background: var(--panel-3); }

.mc-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
.mc-event { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: 11px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tier {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  flex: 0 0 auto;
  border-radius: 4px;
  background: transparent;
  border: 1px solid rgba(219, 162, 63, 0.45);
  color: var(--amber);
  font-family: var(--font-num);
  font-size: 9.5px;
  font-weight: 800;
  font-style: normal;
}
.mc-status {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 650;
  color: var(--muted);
  background: transparent;
  border: 1px solid var(--line);
}
.mc-status.live { color: #ff8b8f; background: rgba(229, 72, 77, 0.12); border-color: rgba(229, 72, 77, 0.36); }
.mc-status.upcoming { color: #ffa07c; background: transparent; border-color: rgba(255, 90, 31, 0.4); }
.live-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--red); animation: livePulse 1.3s ease-in-out infinite; }
@keyframes livePulse { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.35; transform: scale(0.7); } }

.mc-body { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 5px; }
.mc-team { display: flex; align-items: center; gap: 7px; min-width: 0; padding: 0; background: none; border: 0; text-align: left; }
.mc-team.right { justify-content: flex-end; }
.mc-team.right .mc-name { text-align: right; }
.mc-team:active .mc-name { color: var(--accent); }
.mc-name { min-width: 0; font-size: 13px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; transition: color 0.15s; }
.mc-center { min-width: 72px; text-align: center; }
.mc-vs { display: block; font-family: var(--font-num); font-size: 14px; font-weight: 800; color: var(--muted); letter-spacing: 0.16em; }
.mc-score {
  display: block;
  font-family: var(--font-num);
  font-size: 23px;
  font-weight: 800;
  line-height: 1.1;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.02em;
}
.mc-score i { margin: 0 4px; font-style: normal; font-weight: 500; color: var(--faint); }
.mc-score.live { color: #ff8b8f; }
.mc-time { display: block; margin-top: 3px; font-size: 9.5px; color: var(--muted); white-space: nowrap; font-family: var(--font-num); letter-spacing: 0.02em; }

.mc-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 11px -13px 0 -16px;
  padding: 8px 13px 8px 16px;
  background: rgba(255, 255, 255, 0.022);
  border-top: 1px solid var(--line);
}
.mc-map { display: inline-flex; align-items: center; gap: 6px; font-size: 11px; color: var(--text-2); min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mc-map img { width: 20px; height: 20px; object-fit: contain; border-radius: 4px; background: var(--panel-2); flex-shrink: 0; }
.mc-meta { display: inline-flex; align-items: center; gap: 2px; flex-shrink: 0; font-size: 10px; color: var(--muted); white-space: nowrap; font-family: var(--font-num); letter-spacing: 0.03em; }
.match-card.compact { padding: 10px 11px 0 14px; margin-bottom: 8px; }
.match-card.compact .mc-foot { margin: 9px -11px 0 -14px; padding: 7px 11px 7px 14px; }
.match-card.compact .mc-name { font-size: 12px; }
</style>
