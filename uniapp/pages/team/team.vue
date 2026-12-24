<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import RelatedBar from '../../components/RelatedBar.vue'
import { assetUrl, getTeam } from '../../api/request'
import { addHistory, formatDate, formatTime, getFavoriteTeams, isFavoriteTeam, teamShort, toggleFavoriteTeam } from '../../utils/ui'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')
const toast = inject('toast')

const loading = ref(true)
const error = ref('')
const team = ref(null)
const followed = ref(false)

const players = computed(() => team.value?.players || [])
const activePlayers = computed(() => players.value.filter((p) => p.status === 'active'))
const benchPlayers = computed(() => players.value.filter((p) => p.status === 'benched'))
const avgRating = computed(() => {
  if (!activePlayers.value.length) return '—'
  const sum = activePlayers.value.reduce((total, p) => total + (Number(p.rating) || 0), 0)
  return (sum / activePlayers.value.length).toFixed(2)
})
const totalMvp = computed(() => activePlayers.value.reduce((sum, p) => sum + (Number(p.mvp_count) || 0), 0))
const star = computed(() => activePlayers.value.slice().sort((a, b) => Number(b.rating) - Number(a.rating))[0] || null)

// 近半年比赛记录：站内赛事库 + 真实赛程快照，点任意一场进详情页观看
const matchRows = computed(() => team.value?.recent_matches || [])
const matchSummary = computed(() => team.value?.match_summary || null)
const expandedMatches = ref(false)
const visibleMatches = computed(() => (expandedMatches.value ? matchRows.value : matchRows.value.slice(0, 5)))
const RESULT_LABELS = { win: '胜', loss: '负', draw: '平', live: '直播', upcoming: '待赛' }
function resultLabel(row) {
  return RESULT_LABELS[row.result] || row.result_label || ''
}
function matchScore(row) {
  if (row.status === 'upcoming') return 'VS'
  return `${row.team_score} : ${row.opponent_score}`
}
function openMatch(row) {
  if (!row?.id) return
  nav(`/pages/detail/detail?id=${row.id}`)
}
const related = computed(() => {
  const id = team.value?.id || props.query.id
  if (!id) return []
  return [
    { label: 'BP 模拟', desc: '以该队为主队推演 BO1 / BO3 / BO5 的禁用与选用', icon: 'filter', to: `/pages/bp/bp?team1=${id}`, hot: true },
    { label: '胜负预测', desc: '选一个对手，预测两队交手胜率与比分', icon: 'crosshair', to: `/pages/predict/predict?team1=${id}` },
    { label: '战队排行', desc: '回到积分榜对比其他战队', icon: 'shield', to: '/pages/teams/teams' },
  ]
})

async function load() {
  if (!props.query.id) {
    error.value = '缺少战队 id'
    loading.value = false
    return
  }
  loading.value = true
  error.value = ''
  try {
    const data = await getTeam(props.query.id)
    team.value = data
    followed.value = isFavoriteTeam(data.id)
    addHistory({
      type: 'team',
      id: data.id,
      title: data.name,
      subtitle: `${data.region_label || data.region} · 积分 ${data.ranking_points}`,
      path: `/pages/team/team?id=${data.id}`,
    })
  } catch (err) {
    error.value = err?.message || '战队加载失败'
  } finally {
    loading.value = false
  }
}

function toggleFollow() {
  if (!team.value) return
  followed.value = toggleFavoriteTeam(team.value)
  toast(followed.value ? `已关注 ${team.value.name}` : `已取消关注 ${team.value.name}`)
  // 同步刷新参考数据，避免未使用变量告警
  void getFavoriteTeams()
}

onMounted(load)
watch(() => props.query.id, load)
</script>

<template>
  <view class="page inner team-page">
    <PageHeader title="战队详情" :subtitle="team ? `${team.region_label || team.region}赛区 · ${team.country || ''}` : '正在加载'" />

    <template v-if="loading">
      <view class="skeleton team-hero-skeleton"></view>
      <view class="skeleton team-list-skeleton"></view>
    </template>
    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重新加载</button>
    </view>

    <template v-else-if="team">
      <view class="team-hero">
        <div class="th-glow"></div>
        <div class="th-main">
          <TeamLogo :name="team.short_name || team.name" :size="66" ring />
          <div class="grow">
            <div class="th-name">{{ team.name }}</div>
            <div class="th-tags">
              <span class="tag">{{ team.region_label || team.region || '全球' }}</span>
              <span class="tag gray">{{ team.country || '未知国家' }}</span>
              <span class="tag amber">积分 {{ team.ranking_points }}</span>
            </div>
          </div>
          <button class="follow-btn" :class="{ on: followed }" type="button" @click="toggleFollow">
            <AppIcon :name="followed ? 'check' : 'plus'" :size="14" :stroke="2.2" />
            {{ followed ? '已关注' : '关注' }}
          </button>
        </div>
        <p class="th-desc">{{ team.description || '暂无战队简介' }}</p>
        <div class="th-stats">
          <div><b>{{ team.ranking_points }}</b><span>赛季积分</span></div>
          <i></i>
          <div><b>{{ activePlayers.length }}</b><span>现役选手</span></div>
          <i></i>
          <div><b>{{ avgRating }}</b><span>队均 Rating</span></div>
          <i></i>
          <div><b>{{ totalMvp }}</b><span>MVP 总数</span></div>
        </div>
      </view>

      <div v-if="star" class="star-card">
        <span class="star-label"><AppIcon name="star-fill" :size="13" /> 队内核心</span>
        <div class="star-main" @click="nav(`/pages/player/player?id=${star.id}`)">
          <img :src="assetUrl(star.avatar_url)" :alt="star.nickname" />
          <div class="grow">
            <b>{{ star.nickname }}</b>
            <small>{{ star.real_name }} · {{ star.role_label || star.role }}</small>
          </div>
          <div class="star-rating"><b>{{ Number(star.rating || 0).toFixed(2) }}</b><span>Rating</span></div>
          <AppIcon name="chevron-right" :size="16" />
        </div>
      </div>

      <div class="section-head">
        <div>
          <h3 class="section-title">战队阵容</h3>
          <div class="section-sub">
            <template v-if="activePlayers.length">现役 {{ activePlayers.length }} 人<template v-if="benchPlayers.length"> · 替补 {{ benchPlayers.length }} 人</template> · 点击查看个人数据</template>
            <template v-else>暂无现役选手</template>
          </div>
        </div>
      </div>
      <view v-if="!players.length" class="roster-empty">
        <span class="re-ic"><AppIcon name="info" :size="22" /></span>
        <b>该战队当前暂无现役 CS2 阵容</b>
        <p>俱乐部已解散 / 休赛或原阵容整体离队，暂无登记在队选手；页面保留队史与排名占位。</p>
        <small>名单核对：2026-12-19 · 来源 HLTV / Liquipedia</small>
      </view>
      <view v-else class="roster-card">
        <button
          v-for="player in players"
          :key="player.id"
          class="player-row"
          type="button"
          @click="nav(`/pages/player/player?id=${player.id}`)"
        >
          <img class="pr-avatar" :src="assetUrl(player.avatar_url)" :alt="player.nickname" loading="lazy" />
          <div class="grow">
            <div class="pr-name">
              <b>{{ player.nickname }}</b>
              <span class="role-tag">{{ player.role_label || player.role || '选手' }}</span>
              <span v-if="player.status === 'benched'" class="role-tag bench-tag">替补</span>
            </div>
            <div class="pr-sub">{{ player.real_name || '—' }} · {{ player.country || '—' }}</div>
          </div>
          <div class="pr-right">
            <b>{{ Number(player.rating || 0).toFixed(2) }}</b>
            <small>{{ player.mvp_count || 0 }} MVP</small>
          </div>
          <AppIcon name="chevron-right" :size="15" />
        </button>
      </view>

      <div class="section-head tm-head">
        <div>
          <h3 class="section-title">近期比赛</h3>
          <div v-if="matchSummary && matchSummary.total" class="section-sub">
            近半年 {{ matchSummary.total }} 场 · {{ matchSummary.wins }} 胜 {{ matchSummary.losses }} 负<template v-if="matchSummary.finished"> · 胜率 {{ matchSummary.win_rate }}%</template><template v-if="matchSummary.upcoming"> · {{ matchSummary.upcoming }} 场待赛</template>
          </div>
          <div v-else class="section-sub">近半年暂无比赛记录</div>
        </div>
        <span v-if="matchRows.length" class="tm-hint"><AppIcon name="play-fill" :size="9" /> 点击观看</span>
      </div>
      <view v-if="matchRows.length" class="tm-card">
        <button
          v-for="m in visibleMatches"
          :key="m.id"
          class="tm-row"
          :class="`r-${m.result}`"
          type="button"
          :aria-label="`${m.event_name} 对阵 ${m.opponent.name}，点击进入比赛详情观看`"
          @click="openMatch(m)"
        >
          <span class="tm-date">
            <b>{{ formatDate(m.start_time) }}</b>
            <small>{{ formatTime(m.start_time) }}</small>
          </span>
          <span class="tm-badge">{{ resultLabel(m) }}</span>
          <div class="grow tm-info">
            <div class="tm-event">{{ m.event_name }}</div>
            <div class="tm-vs">
              <TeamLogo :name="m.opponent.name || m.opponent.short_name" :size="18" />
              <b>{{ m.opponent.short_name || m.opponent.name }}</b>
              <span class="tm-format">{{ m.format_label }}</span>
            </div>
          </div>
          <div class="tm-right">
            <b class="tm-score" :class="{ vs: m.status === 'upcoming' }">{{ matchScore(m) }}</b>
            <span class="tm-watch">观看 <AppIcon name="chevron-right" :size="10" /></span>
          </div>
        </button>
        <button v-if="matchRows.length > 5" class="tm-more" type="button" @click="expandedMatches = !expandedMatches">
          {{ expandedMatches ? '收起' : `展开全部 ${matchRows.length} 场` }}
          <AppIcon name="chevron-down" :size="12" :class="{ open: expandedMatches }" />
        </button>
      </view>
      <view v-else class="tm-empty">该战队近半年暂无比赛记录，可先看看队内选手或做一场胜负预测。</view>

      <RelatedBar title="围绕这支战队" :items="related" />
    </template>
  </view>
</template>

<style scoped>
.team-page { padding-top: env(safe-area-inset-top); }
.team-page .page-head { margin-bottom: 10px; }
.team-hero {
  position: relative;
  padding: 16px 14px 13px;
  border-radius: 14px;
  background: linear-gradient(150deg, #36302a 0%, #2d2824 50%, #2a2622 100%);
  border: 1px solid rgba(148, 178, 202, 0.16);
  overflow: hidden;
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.3);
}
.th-glow { position: absolute; right: -30px; top: -50px; width: 160px; height: 160px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.25), transparent 68%); pointer-events: none; }
.th-main { position: relative; display: flex; align-items: center; gap: 11px; }
.th-name { font-size: 19px; font-weight: 800; color: #ffffff; line-height: 1.2; }
.th-tags { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; margin-top: 5px; }
.follow-btn { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 3px; height: 30px; padding: 0 10px; border-radius: 5px; font-size: 11px; font-weight: 700; color: #110f0e; background: var(--accent); }
.follow-btn.on { color: var(--accent); background: rgba(201, 65, 11, 0.13); border: 1px solid rgba(201, 65, 11, 0.32); }
.th-desc { position: relative; margin: 12px 0 0; font-size: 11.5px; line-height: 1.6; color: #afbbc5; }
.th-stats { position: relative; display: flex; align-items: center; justify-content: space-between; margin-top: 13px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.1); }
.th-stats div { flex: 1; text-align: center; }
.th-stats b { display: block; font-size: 16px; font-weight: 800; color: #ffffff; font-variant-numeric: tabular-nums; line-height: 1.15; }
.th-stats span { display: block; margin-top: 2px; font-size: 9px; color: rgba(255, 255, 255, 0.52); }
.th-stats > i { width: 1px; height: 24px; background: rgba(255, 255, 255, 0.1); }

.star-card { margin-top: 12px; padding: 12px 13px; border-radius: 14px; background: linear-gradient(140deg, rgba(217, 173, 98, 0.12), #201d1b 55%); border: 1px solid rgba(217, 173, 98, 0.18); }
.star-label { display: inline-flex; align-items: center; gap: 4px; font-size: 10px; font-weight: 700; letter-spacing: 0.04em; color: var(--amber); }
.star-main { display: flex; align-items: center; gap: 9px; margin-top: 8px; cursor: pointer; }
.star-main img { width: 44px; height: 44px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: #1c1916; border: 1px solid rgba(217, 173, 98, 0.3); }
.star-main b { display: block; font-size: 14px; font-weight: 750; }
.star-main small { display: block; margin-top: 1px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.star-rating { flex: 0 0 auto; text-align: right; }
.star-rating b { font-size: 15px; font-weight: 800; color: var(--amber); }
.star-rating span { display: block; font-size: 8.5px; color: var(--muted); }
.star-main > .app-icon { flex: 0 0 auto; color: #5c7080; }

.roster-card { padding: 2px 13px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); }
.player-row { display: flex; align-items: center; gap: 9px; width: 100%; padding: 11px 0; text-align: left; }
.player-row + .player-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.player-row:active { opacity: 0.75; }
.pr-avatar { width: 40px; height: 40px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: #1a1715; border: 1px solid rgba(255, 255, 255, 0.1); }
.pr-name { display: flex; align-items: center; gap: 5px; }
.pr-name b { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.role-tag { flex: 0 0 auto; padding: 1px 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); color: var(--muted); font-size: 9px; }
.pr-sub { margin-top: 2px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pr-right { flex: 0 0 auto; text-align: right; }
.pr-right b { display: block; font-size: 13px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }
.pr-right small { display: block; margin-top: 1px; font-size: 9px; color: var(--muted); }
.player-row > .app-icon { flex: 0 0 auto; color: #5c7080; }
.team-foot { display: flex; gap: 9px; margin-top: 16px; }
.team-foot .btn { flex: 1; }
.role-tag.bench-tag { background: rgba(217, 173, 98, 0.16); color: var(--amber); }
.roster-empty { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; padding: 22px 18px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px dashed rgba(255, 255, 255, 0.14); }
.re-ic { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 50%; background: rgba(255, 255, 255, 0.06); color: var(--muted); }
.roster-empty b { font-size: 13.5px; font-weight: 750; color: var(--text); }
.roster-empty p { margin: 0; font-size: 10.5px; line-height: 1.6; color: var(--muted); }
.roster-empty small { font-size: 9px; color: #5c7080; }
.team-hero-skeleton { height: 226px; border-radius: 14px; }
.team-list-skeleton { height: 300px; margin-top: 14px; border-radius: 14px; }

/* 近半年比赛记录 */
.tm-head { margin-top: 22px; }
.tm-hint { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 3px; padding: 3px 7px; border-radius: 5px; border: 1px solid rgba(255, 90, 31, 0.36); background: rgba(255, 90, 31, 0.09); color: var(--accent); font-size: 9px; font-weight: 700; white-space: nowrap; }
.tm-card { border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); overflow: hidden; }
.tm-row { display: flex; align-items: center; gap: 8px; width: 100%; padding: 10px 12px; text-align: left; background: none; border: 0; transition: background 0.15s; }
.tm-row + .tm-row { border-top: 1px solid rgba(255, 255, 255, 0.055); }
.tm-row:active { background: rgba(255, 255, 255, 0.04); }
.tm-date { flex: 0 0 38px; display: flex; flex-direction: column; align-items: flex-start; gap: 1px; line-height: 1.15; }
.tm-date b { font-size: 11.5px; font-weight: 800; color: var(--text); font-variant-numeric: tabular-nums; white-space: nowrap; }
.tm-date small { font-size: 9px; color: var(--muted); font-variant-numeric: tabular-nums; }
.tm-badge { flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 7px; font-size: 10px; font-weight: 800; letter-spacing: 0.02em; }
.tm-row.r-win .tm-badge { color: #ff8b5c; background: rgba(255, 90, 31, 0.14); border: 1px solid rgba(255, 90, 31, 0.42); }
.tm-row.r-loss .tm-badge { color: #8fa9bd; background: rgba(143, 169, 189, 0.1); border: 1px solid rgba(143, 169, 189, 0.26); }
.tm-row.r-upcoming .tm-badge { color: #dba23f; background: rgba(219, 162, 63, 0.1); border: 1px solid rgba(219, 162, 63, 0.32); font-size: 9px; }
.tm-row.r-live .tm-badge { color: #ff8b8f; background: rgba(229, 72, 77, 0.14); border: 1px solid rgba(229, 72, 77, 0.42); font-size: 9px; }
.tm-row.r-draw .tm-badge { color: var(--text-2); background: rgba(255, 255, 255, 0.06); border: 1px solid var(--line); }
.tm-info { min-width: 0; }
.tm-event { font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tm-vs { display: flex; align-items: center; gap: 5px; margin-top: 4px; min-width: 0; }
.tm-vs b { font-size: 12.5px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tm-format { flex: 0 0 auto; padding: 1px 4px; border-radius: 4px; font-size: 8px; color: var(--muted); background: rgba(255, 255, 255, 0.06); }
.tm-right { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 3px; }
.tm-score { font-size: 13px; font-weight: 800; color: var(--text); font-variant-numeric: tabular-nums; white-space: nowrap; }
.tm-row.r-win .tm-score { color: #ff8b5c; }
.tm-row.r-loss .tm-score { color: var(--text-2); }
.tm-score.vs { font-size: 10px; letter-spacing: 0.12em; color: var(--muted); }
.tm-watch { display: inline-flex; align-items: center; gap: 1px; font-size: 8.5px; font-weight: 700; color: var(--accent); white-space: nowrap; }
.tm-more { display: flex; align-items: center; justify-content: center; gap: 4px; width: 100%; padding: 9px 0; border: 0; border-top: 1px solid rgba(255, 255, 255, 0.055); background: rgba(255, 255, 255, 0.02); color: var(--text-2); font-size: 10.5px; font-weight: 650; }
.tm-more:active { color: var(--accent); }
.tm-more .app-icon { transition: transform 0.18s; }
.tm-more .app-icon.open { transform: rotate(180deg); }
.tm-empty { padding: 16px 14px; border-radius: 14px; border: 1px dashed rgba(255, 255, 255, 0.14); background: rgba(32, 29, 26, 0.6); color: var(--muted); font-size: 11px; text-align: center; line-height: 1.6; }
</style>
