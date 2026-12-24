<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import RelatedBar from '../../components/RelatedBar.vue'
import { asMatch, assetUrl, getMatch, getMaps } from '../../api/request'
import { mapCn, mapIcon, mapLabel, mapMeta, mapRadar } from '../../utils/maps'
import { addHistory, formatDateTime } from '../../utils/ui'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')
const toast = inject('toast')

const status = ref('loading')
const message = ref('')
const row = ref(null)
const mapList = ref([])
const playerStats = ref(null)
const activeScope = ref('all')

const mapInfo = computed(() => {
  if (!row.value || !row.value.map_name) return null
  const name = row.value.map_name
  const remote = mapList.value.find((item) => item.name.toLowerCase() === String(name || '').toLowerCase())
  return {
    label: remote?.label || mapLabel(name),
    cn: remote?.name_cn || mapCn(name),
    icon: assetUrl(remote?.icon) || mapIcon(name),
    radar: assetUrl(remote?.radar) || mapRadar(name),
    note: remote?.note || '本场地图来自 CS2 现役图池，图标与雷达图均为官方风格素材。',
    accent: remote?.accent || '#c9410b',
    count: remote?.match_count,
    ratio: remote?.ratio,
  }
})

const related = computed(() => {
  const r = row.value
  if (!r) return []
  const items = []
  const t1 = r.team1?.id
  const t2 = r.team2?.id
  if (t1 && t2) {
    const names = `${r.team1_name || r.team1?.name || ''} vs ${r.team2_name || r.team2?.name || ''}`
    items.push({ label: 'BP 模拟这场对阵', desc: names, icon: 'filter', to: `/pages/bp/bp?team1=${t1}&team2=${t2}`, hot: true })
    items.push({ label: '胜负预测', desc: '看这组对位的胜率与比分预测', icon: 'crosshair', to: `/pages/predict/predict?team1=${t1}&team2=${t2}` })
  }
  const slug = r.map_name ? mapMeta(r.map_name).slug : ''
  if (slug) items.push({ label: '地图点位道具', desc: `${mapLabel(r.map_name)} 的烟雾 / 闪光 / 燃烧弹点位`, icon: 'pin', to: `/pages/mapspots/mapspots?map=${slug}` })
  if (!items.length) items.push({ label: '直播数据大屏', desc: '看实时热度、赛程与数据链路', icon: 'bolt', to: '/pages/live/live' })
  return items
})
const statusKey = computed(() => row.value?.status || 'upcoming')
const stream = computed(() => row.value?.stream || {
  name: '哔哩哔哩',
  label: '去哔哩哔哩看直播',
  url: 'https://live.bilibili.com/21622811',
  note: 'CSGO官方赛事直播间 · CS2 赛事官方直播 / 回看',
})
const mapScores = computed(() => playerStats.value?.maps || [])
const statMaps = computed(() => (playerStats.value?.maps || []).filter((m) => m.team1 && m.team2))
const scopes = computed(() => {
  const ps = playerStats.value
  if (!ps?.all) return []
  const list = [{ key: 'all', label: statMaps.value.length > 1 ? `全场 ${statMaps.value.length} 图` : '全场', score: '' }]
  ;(ps.maps || []).forEach((m, idx) => {
    if (m.team1 && m.team2) list.push({ key: m.name, label: `图${idx + 1} ${m.name}`, score: `${m.score1} : ${m.score2}` })
  })
  return list
})
const scopeData = computed(() => {
  const ps = playerStats.value
  if (!ps?.all) return null
  if (activeScope.value !== 'all') {
    const idx = (ps.maps || []).findIndex((m) => m.name === activeScope.value && m.team1 && m.team2)
    if (idx >= 0) {
      const m = ps.maps[idx]
      return { team1: m.team1, team2: m.team2, rounds: m.rounds, label: `图${idx + 1} ${m.name}` }
    }
  }
  return { team1: ps.all.team1, team2: ps.all.team2, rounds: ps.all.rounds, label: '全场' }
})
const sides = computed(() => {
  const d = scopeData.value
  if (!d) return { left: [], right: [], showAssist: false, rounds: 0 }
  const byKills = (a, b) => b.k - a.k || a.d - b.d || a.name.localeCompare(b.name)
  const left = [...d.team1].sort(byKills)
  const right = [...d.team2].sort(byKills)
  const showAssist = left.length > 0 && right.length > 0 && left.every((x) => x.a != null) && right.every((x) => x.a != null)
  return { left, right, showAssist, rounds: d.rounds || 0 }
})
const pairs = computed(() => {
  const n = Math.max(sides.value.left.length, sides.value.right.length)
  return Array.from({ length: n }, (_, i) => ({ left: sides.value.left[i] || null, right: sides.value.right[i] || null }))
})
const summary = computed(() => {
  const calc = (rows) => {
    const list = rows.filter(Boolean)
    const k = list.reduce((sum, x) => sum + (Number(x.k) || 0), 0)
    const d = list.reduce((sum, x) => sum + (Number(x.d) || 0), 0)
    return { k, d, diff: k - d }
  }
  return { left: calc(sides.value.left), right: calc(sides.value.right) }
})
const statsTime = computed(() => String(playerStats.value?.updated_at || '').slice(5, 16).replace('T', ' '))
const stats = computed(() => (row.value?.stats || []).slice(0, 10))
const team1Rate = computed(() => Math.round(Number(row.value?.win_rate1 ?? 50)))
const team2Rate = computed(() => Math.max(0, 100 - team1Rate.value))

async function load() {
  if (!props.query.id) {
    status.value = 'error'
    message.value = '缺少比赛 id'
    return
  }
  status.value = 'loading'
  message.value = ''
  try {
    const [detail, maps] = await Promise.all([
      getMatch(props.query.id),
      getMaps().catch(() => ({ items: [] })),
    ])
    mapList.value = maps?.items || []
    const data = asMatch(detail)
    row.value = data
    playerStats.value = data?.player_stats || null
    activeScope.value = 'all'
    status.value = data ? 'ok' : 'empty'
    if (data) {
      addHistory({
        type: 'match',
        id: data.id,
        title: `${data.team1_name} vs ${data.team2_name}`,
        subtitle: `${data.event_name} · ${mapInfo.value?.label || ''}`,
        path: `/pages/detail/detail?id=${data.id}`,
      })
    }
  } catch (error) {
    row.value = null
    playerStats.value = null
    status.value = 'error'
    message.value = error.message || '加载失败'
  }
}

function monogram(name) {
  return String(name || '').trim().slice(0, 2).toUpperCase()
}
function fmtAdr(value) {
  return value == null ? '—' : Number(value).toFixed(1)
}
function fmtKast(value) {
  return value == null ? '' : `KAST ${Math.round(Number(value))}%`
}

function ratingWidth(rating) {
  const value = Number(rating) || 0
  return `${Math.min(100, Math.max(18, Math.round((value / 2) * 100)))}%`
}

function share() {
  if (!row.value) return
  const text = `${row.value.team1_name} vs ${row.value.team2_name} · ${row.value.event_name}`
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(`${text} ${location.href}`).then(() => toast('比赛链接已复制')).catch(() => toast(text))
  } else {
    toast(text)
  }
}

function goCommunity() {
  nav('/pages/community/community')
}

onMounted(load)
watch(() => props.query.id, load)
</script>

<template>
  <view class="page inner detail-page">
    <PageHeader title="比赛详情" :subtitle="row ? row.event_name : '正在加载'">
      <template #right>
        <button class="icon-btn" type="button" aria-label="分享" @click="share"><AppIcon name="share" :size="17" /></button>
      </template>
    </PageHeader>

    <template v-if="status === 'loading'">
      <view class="skeleton score-skeleton"></view>
      <view class="skeleton map-skeleton"></view>
      <view class="skeleton list-skeleton"></view>
    </template>
    <view v-else-if="status === 'error'" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ message }}</view>
      <button class="btn primary small" type="button" @click="load">重新加载</button>
    </view>

    <template v-else-if="row">
      <!-- 比分卡 -->
      <view class="score-card" :class="statusKey">
        <div class="sc-glow"></div>
        <div class="sc-head">
          <span class="sc-event"><i class="tier">{{ row.event_tier || 'A' }}</i>{{ row.event_name }}</span>
          <span class="sc-status" :class="statusKey">
            <i v-if="statusKey === 'live'"></i>{{ row.status_label || (statusKey === 'live' ? '进行中' : statusKey === 'finished' ? '已结束' : '未开始') }}
          </span>
        </div>
        <div class="sc-teams">
          <div class="sc-team">
            <TeamLogo :name="row.team1_name" :size="52" ring />
            <b>{{ row.team1_name }}</b>
            <small v-if="row.team1?.country">{{ row.team1.country }}</small>
          </div>
          <div class="sc-center">
            <template v-if="statusKey === 'upcoming'">
              <div class="sc-vs">VS</div>
              <div class="sc-when">{{ formatDateTime(row.start_time) }}</div>
            </template>
            <template v-else>
              <div class="sc-score" :class="{ live: statusKey === 'live' }">
                {{ row.score1 ?? 0 }}<i>:</i>{{ row.score2 ?? 0 }}
              </div>
              <div class="sc-when">{{ formatDateTime(row.start_time) }}</div>
            </template>
            <div class="sc-format">{{ row.format_label || `BO${row.best_of || 3}` }}</div>
          </div>
          <div class="sc-team right">
            <TeamLogo :name="row.team2_name" :size="52" ring />
            <b>{{ row.team2_name }}</b>
            <small v-if="row.team2?.country">{{ row.team2.country }}</small>
          </div>
        </div>
        <a class="stream-link" :href="stream.url" target="_blank" rel="noopener noreferrer" @click.stop>
          <span class="sl-icon"><AppIcon name="play-fill" :size="10" /></span>
          <span class="sl-text">
            <b>{{ stream.label || '去哔哩哔哩看直播' }}</b>
            <small>{{ stream.name || '哔哩哔哩' }} · {{ stream.note || 'CSGO官方赛事直播间' }}</small>
          </span>
          <AppIcon name="arrow-right" :size="13" />
        </a>
        <div class="sc-rate">
          <div class="sc-rate-labels">
            <span>{{ row.team1_name }} <b>{{ team1Rate }}%</b></span>
            <small>赛前胜率</small>
            <span><b>{{ team2Rate }}%</b> {{ row.team2_name }}</span>
          </div>
          <div class="sc-rate-bar">
            <i :style="{ width: `${team1Rate}%` }"></i>
            <em :style="{ width: `${team2Rate}%` }"></em>
          </div>
        </div>
        <div class="sc-meta">
          <span><AppIcon name="pin" :size="12" />{{ row.event_location || row.region_label || '待定' }}</span>
          <span><AppIcon name="globe" :size="12" />{{ row.region_label || row.region || '全球' }}</span>
          <span><AppIcon name="calendar" :size="12" />{{ row.start_time?.slice(0, 10) }}</span>
        </div>
      </view>

      <!-- 地图信息 -->
      <view v-if="mapInfo" class="map-card" :style="{ '--map-accent': mapInfo.accent }">
        <div class="map-head">
          <img class="map-icon" :src="mapInfo.icon" :alt="mapInfo.label" />
          <div class="grow">
            <div class="map-name">{{ mapInfo.label }} <span>{{ mapInfo.cn }}</span></div>
            <div class="map-sub">
              本场地图
              <template v-if="mapInfo.count != null"> · 本赛季出场 {{ mapInfo.count }} 场</template>
              <template v-if="mapInfo.ratio">（{{ (mapInfo.ratio * 100).toFixed(1) }}%）</template>
            </div>
          </div>
          <span class="map-flag">CS2 现役图</span>
        </div>
        <div class="radar-stage">
          <img v-if="mapInfo.radar" :src="mapInfo.radar" :alt="`${mapInfo.label} 雷达图`" loading="lazy" />
          <div class="radar-tip">官方雷达俯视图</div>
        </div>
        <p class="map-note">{{ mapInfo.note }}</p>
      </view>

      <!-- 真实赛程：选手战绩对比 / 首发阵容 -->
      <template v-if="playerStats">
        <div class="section-head">
          <div>
            <h3 class="section-title">选手战绩对比</h3>
            <div class="section-sub">{{ playerStats.all ? '左右逐位对比击杀 / 死亡 / ADR 等战绩，可切换全场或单图' : '双方首发阵容 · 开赛后更新本场战绩' }}</div>
          </div>
        </div>

        <template v-if="playerStats.all">
          <div v-if="mapScores.length > 1" class="maps-strip">
            <div v-for="(m, idx) in mapScores" :key="m.name" class="ms-item" :class="{ live: m.live }">
              <small>图{{ idx + 1 }}</small>
              <b>{{ m.name }}</b>
              <span v-if="m.live" class="ms-live"><i></i>进行中</span>
              <span v-else class="ms-score" :class="{ win1: m.score1 > m.score2, win2: m.score2 > m.score1 }">{{ m.score1 }} : {{ m.score2 }}</span>
            </div>
          </div>
          <div class="cmp-card">
            <div class="cmp-head">
              <div class="cmp-team left"><TeamLogo :name="row.team1_name" :size="28" /><b>{{ row.team1_name }}</b></div>
              <span class="cmp-vs">VS</span>
              <div class="cmp-team right"><b>{{ row.team2_name }}</b><TeamLogo :name="row.team2_name" :size="28" /></div>
            </div>

            <div v-if="scopes.length > 1" class="cmp-scopes">
              <button
                v-for="s in scopes"
                :key="s.key"
                class="cmp-scope"
                :class="{ on: activeScope === s.key }"
                type="button"
                @click="activeScope = s.key"
              >
                {{ s.label }}<i v-if="s.score">{{ s.score }}</i>
              </button>
            </div>

            <div class="cmp-summary">
              <div class="cs-side left">
                <div><b>{{ summary.left.k }}</b><small>击杀</small></div>
                <div><b>{{ summary.left.d }}</b><small>死亡</small></div>
                <div><b :class="summary.left.diff >= 0 ? 'pos' : 'neg'">{{ summary.left.diff >= 0 ? '+' : '' }}{{ summary.left.diff }}</b><small>净胜</small></div>
              </div>
              <div class="cs-mid"><small>{{ sides.rounds }} 回合</small></div>
              <div class="cs-side right">
                <div><b :class="summary.right.diff >= 0 ? 'pos' : 'neg'">{{ summary.right.diff >= 0 ? '+' : '' }}{{ summary.right.diff }}</b><small>净胜</small></div>
                <div><b>{{ summary.right.d }}</b><small>死亡</small></div>
                <div><b>{{ summary.right.k }}</b><small>击杀</small></div>
              </div>
            </div>

            <div class="cmp-table">
              <div v-for="(pair, i) in pairs" :key="i" class="cmp-row">
                <template v-if="pair.left">
                  <div class="cmp-id left">
                    <div class="cmp-who">
                      <img v-if="pair.left.avatar_url" class="cmp-ava" :src="assetUrl(pair.left.avatar_url)" :alt="pair.left.name" loading="lazy" />
                      <span v-else class="cmp-ava mono">{{ monogram(pair.left.name) }}</span>
                      <b>{{ pair.left.name }}</b>
                    </div>
                    <small v-if="pair.left.kast != null">{{ fmtKast(pair.left.kast) }}</small>
                  </div>
                  <div class="cmp-pill left">
                    <div class="kda">
                      <b>{{ pair.left.k }}</b><i>/</i><b>{{ pair.left.d }}</b>
                      <template v-if="sides.showAssist"><i>/</i><b>{{ pair.left.a }}</b></template>
                    </div>
                    <small>ADR {{ fmtAdr(pair.left.adr) }}</small>
                  </div>
                </template>
                <template v-else>
                  <div class="cmp-id left"></div>
                  <div class="cmp-pill empty"></div>
                </template>
                <span class="cmp-sep">·</span>
                <template v-if="pair.right">
                  <div class="cmp-pill right">
                    <div class="kda">
                      <b>{{ pair.right.k }}</b><i>/</i><b>{{ pair.right.d }}</b>
                      <template v-if="sides.showAssist"><i>/</i><b>{{ pair.right.a }}</b></template>
                    </div>
                    <small>ADR {{ fmtAdr(pair.right.adr) }}</small>
                  </div>
                  <div class="cmp-id right">
                    <div class="cmp-who">
                      <img v-if="pair.right.avatar_url" class="cmp-ava" :src="assetUrl(pair.right.avatar_url)" :alt="pair.right.name" loading="lazy" />
                      <span v-else class="cmp-ava mono amber">{{ monogram(pair.right.name) }}</span>
                      <b>{{ pair.right.name }}</b>
                    </div>
                    <small v-if="pair.right.kast != null">{{ fmtKast(pair.right.kast) }}</small>
                  </div>
                </template>
                <template v-else>
                  <div class="cmp-pill empty"></div>
                  <div class="cmp-id right"></div>
                </template>
              </div>
            </div>
            <div class="cmp-foot">
              <span v-if="playerStats.note">{{ playerStats.note }}</span>
              <span>数据来源：{{ playerStats.source }}<template v-if="statsTime"> · 更新于 {{ statsTime }}</template></span>
            </div>
          </div>
        </template>

        <template v-else-if="playerStats.lineup">
          <div class="cmp-card">
            <div class="cmp-head">
              <div class="cmp-team left"><TeamLogo :name="row.team1_name" :size="28" /><b>{{ row.team1_name }}</b></div>
              <span class="cmp-vs">VS</span>
              <div class="cmp-team right"><b>{{ row.team2_name }}</b><TeamLogo :name="row.team2_name" :size="28" /></div>
            </div>
            <div class="lineup-grid">
              <div class="lineup-col left">
                <div v-for="(name, i) in playerStats.lineup.team1" :key="name" class="lu-row">
                  <i>{{ i + 1 }}</i>
                  <img v-if="playerStats.lineup_avatars && playerStats.lineup_avatars.team1 && playerStats.lineup_avatars.team1[name]" class="lu-ava" :src="assetUrl(playerStats.lineup_avatars.team1[name])" :alt="name" loading="lazy" />
                  <span v-else class="lu-ava mono">{{ monogram(name) }}</span>
                  <b>{{ name }}</b>
                </div>
              </div>
              <div class="lineup-col right">
                <div v-for="(name, i) in playerStats.lineup.team2" :key="name" class="lu-row">
                  <i>{{ i + 1 }}</i>
                  <img v-if="playerStats.lineup_avatars && playerStats.lineup_avatars.team2 && playerStats.lineup_avatars.team2[name]" class="lu-ava" :src="assetUrl(playerStats.lineup_avatars.team2[name])" :alt="name" loading="lazy" />
                  <span v-else class="lu-ava mono">{{ monogram(name) }}</span>
                  <b>{{ name }}</b>
                </div>
              </div>
            </div>
            <div class="cmp-foot">
              <span v-if="playerStats.note">{{ playerStats.note }}</span>
              <span>名单来源：{{ playerStats.source }}<template v-if="statsTime"> · 更新于 {{ statsTime }}</template></span>
            </div>
          </div>
        </template>
      </template>

      <!-- 课程数据集比赛：选手数据 -->
      <template v-else>
        <div class="section-head">
          <div>
            <h3 class="section-title">选手数据</h3>
            <div class="section-sub">{{ stats.length ? '按 Rating 从高到低排列' : '该场比赛暂无选手统计' }}</div>
          </div>
        </div>
        <view v-if="stats.length" class="stats-card">
          <div class="stats-head">
            <span>选手</span>
            <span class="col-kda">K / D / A</span>
            <span class="col-adr">ADR</span>
            <span class="col-rating">Rating</span>
          </div>
          <button
            v-for="item in stats"
            :key="item.id"
            class="stat-row"
            type="button"
            @click="nav(`/pages/player/player?id=${item.player_id}`)"
          >
            <span class="stat-player">
              <i class="side-dot" :class="item.team_id === row.team1?.id ? 't1' : 't2'"></i>
              <b>{{ item.nickname }}</b>
            </span>
            <span class="col-kda">{{ item.kills }} / {{ item.deaths }} / {{ item.assists }}</span>
            <span class="col-adr">{{ Number(item.adr || 0).toFixed(1) }}</span>
            <span class="col-rating">
              <b>{{ Number(item.rating || 0).toFixed(2) }}</b>
              <i class="rating-track"><em :style="{ width: ratingWidth(item.rating) }"></em></i>
            </span>
          </button>
        </view>
        <view v-else class="card empty-data">
          <AppIcon name="chart" :size="22" />
          <span>比赛结束后会生成选手 Rating、KDA 与 ADR 数据</span>
        </view>
      </template>

      <!-- 讨论引导 -->
      <view class="discuss">
        <div class="grow">
          <b>对这场比赛有看法？</b>
          <p>去社区发帖，和其他观众一起复盘对局、预测比分</p>
        </div>
        <button class="btn primary small" type="button" @click="goCommunity">去社区 <AppIcon name="arrow-right" :size="13" /></button>
      </view>

      <RelatedBar title="围绕这场比赛" :items="related" />
    </template>
  </view>
</template>

<style scoped>
.detail-page { padding-top: env(safe-area-inset-top); }
.detail-page .page-head { margin-bottom: 10px; }

.score-card {
  position: relative;
  padding: 14px;
  border-radius: 14px;
  background: linear-gradient(150deg, #332d28 0%, #2c2722 48%, #292420 100%);
  border: 1px solid rgba(148, 178, 202, 0.17);
  overflow: hidden;
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.3);
}
.score-card.live { border-color: rgba(239, 121, 108, 0.32); background: linear-gradient(150deg, #3a1f21 0%, #2a2623 52%, #24211e 100%); }
.sc-glow { position: absolute; left: 50%; top: -70px; width: 220px; height: 160px; transform: translateX(-50%); background: radial-gradient(ellipse, rgba(201, 65, 11, 0.24), transparent 68%); pointer-events: none; }
.sc-head { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 15px; }
.sc-event { display: flex; align-items: center; gap: 5px; min-width: 0; font-size: 11px; color: rgba(255, 255, 255, 0.7); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tier { display: inline-flex; align-items: center; justify-content: center; width: 17px; height: 17px; flex: 0 0 auto; border-radius: 5px; background: rgba(217, 173, 98, 0.2); color: #efd8b0; font-size: 9.5px; font-weight: 800; font-style: normal; }
.sc-status { display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; padding: 3px 8px; border-radius: 5px; font-size: 10px; font-weight: 650; color: #cfd7dd; background: rgba(255, 255, 255, 0.12); }
.sc-status.live { color: #fbdbd7; background: rgba(239, 121, 108, 0.26); }
.sc-status.live i { width: 5px; height: 5px; border-radius: 50%; background: #f2978d; animation: livePulse 1.3s infinite; }
.sc-status.upcoming { color: #dfe8ef; background: rgba(128, 163, 192, 0.22); }
@keyframes livePulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }

.sc-teams { position: relative; display: grid; grid-template-columns: 1fr auto 1fr; align-items: start; gap: 6px; }
.sc-team { display: flex; flex-direction: column; align-items: center; gap: 6px; min-width: 0; padding-top: 2px; }
.sc-team b { max-width: 100%; font-size: 12.5px; font-weight: 700; text-align: center; line-height: 1.3; color: #ffffff; }
.sc-team small { font-size: 9.5px; color: rgba(255, 255, 255, 0.5); }
.sc-center { min-width: 96px; text-align: center; padding-top: 5px; }
.sc-vs { font-size: 26px; font-weight: 800; letter-spacing: 0.06em; color: rgba(255, 255, 255, 0.82); line-height: 1.15; }
.sc-score { font-size: 32px; font-weight: 850; line-height: 1.1; color: #ffffff; letter-spacing: 0.02em; font-variant-numeric: tabular-nums; }
.sc-score i { margin: 0 4px; font-style: normal; font-weight: 500; color: rgba(255, 255, 255, 0.45); }
.sc-score.live { color: #f5afa7; }
.sc-when { margin-top: 4px; font-size: 10px; color: rgba(255, 255, 255, 0.6); white-space: nowrap; }
.sc-format { display: inline-block; margin-top: 5px; padding: 2px 7px; border-radius: 6px; background: rgba(255, 255, 255, 0.12); font-size: 9px; font-weight: 650; color: rgba(255, 255, 255, 0.75); }

.sc-rate { position: relative; margin-top: 15px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.1); }
.sc-rate-labels { display: flex; align-items: center; justify-content: space-between; font-size: 10px; color: rgba(255, 255, 255, 0.65); }
.sc-rate-labels b { color: #ebb5a0; font-weight: 750; }
.sc-rate-labels small { font-size: 9px; color: rgba(255, 255, 255, 0.42); }
.sc-rate-bar { display: flex; height: 5px; margin-top: 7px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.08); }
.sc-rate-bar i { display: block; height: 100%; background: #bf4c1f; }
.sc-rate-bar em { display: block; height: 100%; background: linear-gradient(90deg, rgba(255, 255, 255, 0.3), rgba(255, 255, 255, 0.45)); }
.sc-meta { position: relative; display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: 11px; font-size: 10px; color: rgba(255, 255, 255, 0.55); }
.sc-meta span { display: inline-flex; align-items: center; gap: 3px; }

.map-card { margin-top: 14px; padding: 14px; border-radius: 14px; background: linear-gradient(160deg, #26221f, #1b1816); border: 1px solid var(--line); }
.map-head { display: flex; align-items: center; gap: 10px; }
.map-icon { width: 48px; height: 48px; flex: 0 0 auto; object-fit: contain; border-radius: 12px; background: #171513; border: 1px solid rgba(255, 255, 255, 0.08); padding: 4px; }
.map-name { font-size: 15px; font-weight: 750; color: var(--text); }
.map-name span { margin-left: 4px; font-size: 11px; font-weight: 400; color: var(--muted); }
.map-sub { margin-top: 3px; font-size: 10px; color: var(--muted); }
.map-flag { flex: 0 0 auto; padding: 3px 7px; border-radius: 6px; font-size: 9px; font-weight: 650; color: var(--map-accent, var(--accent)); background: color-mix(in srgb, var(--map-accent, #c9410b) 14%, transparent); border: 1px solid color-mix(in srgb, var(--map-accent, #c9410b) 26%, transparent); }
.radar-stage {
  position: relative;
  margin-top: 12px;
  padding: 10px;
  border-radius: 14px;
  background: radial-gradient(circle at 50% 45%, color-mix(in srgb, var(--map-accent, #c9410b) 16%, transparent), transparent 64%), #151210;
  border: 1px solid rgba(255, 255, 255, 0.06);
  text-align: center;
  overflow: hidden;
}
.radar-stage img { width: 100%; max-width: 270px; height: auto; margin: 0 auto; object-fit: contain; filter: drop-shadow(0 10px 22px rgba(0, 0, 0, 0.5)); }
.radar-tip { position: absolute; left: 10px; top: 9px; font-size: 8.5px; letter-spacing: 0.06em; color: rgba(255, 255, 255, 0.35); }
.map-note { margin: 11px 2px 0; font-size: 11.5px; line-height: 1.6; color: #adb9c3; }

.stats-card { padding: 4px 13px; border-radius: 14px; background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96)); border: 1px solid var(--line); }
.stats-head { display: grid; grid-template-columns: 1fr 86px 46px 58px; gap: 4px; padding: 9px 0 8px; font-size: 9.5px; color: var(--muted); border-bottom: 1px solid rgba(255, 255, 255, 0.06); }
.stats-head .col-kda { text-align: center; }
.stats-head .col-adr { text-align: right; }
.stats-head .col-rating { text-align: right; }
.stat-row { display: grid; grid-template-columns: 1fr 86px 46px 58px; align-items: center; gap: 4px; width: 100%; padding: 9px 0; text-align: left; }
.stat-row + .stat-row { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.stat-row:active { opacity: 0.72; }
.stat-player { display: flex; align-items: center; gap: 6px; min-width: 0; }
.stat-player b { font-size: 12px; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.side-dot { width: 6px; height: 6px; flex: 0 0 auto; border-radius: 50%; }
.side-dot.t1 { background: var(--accent); }
.side-dot.t2 { background: var(--amber); }
.stat-row .col-kda { text-align: center; font-size: 10.5px; color: var(--text-2); font-variant-numeric: tabular-nums; white-space: nowrap; }
.stat-row .col-adr { text-align: right; font-size: 10.5px; color: var(--text-2); font-variant-numeric: tabular-nums; }
.stat-row .col-rating { display: flex; flex-direction: column; align-items: flex-end; gap: 3px; }
.stat-row .col-rating b { font-size: 12px; font-weight: 750; color: var(--accent); font-variant-numeric: tabular-nums; }
.rating-track { width: 44px; height: 3px; border-radius: 5px; background: rgba(255, 255, 255, 0.08); overflow: hidden; }
.rating-track em { display: block; height: 100%; border-radius: 5px; background: var(--accent); }
.empty-data { display: flex; flex-direction: column; align-items: center; gap: 7px; padding: 22px 12px; text-align: center; font-size: 11px; color: var(--muted); }

.discuss { display: flex; align-items: center; gap: 10px; margin-top: 16px; padding: 13px; border-radius: 14px; background: linear-gradient(120deg, rgba(201, 65, 11, 0.11), rgba(32, 29, 26, 0.9)); border: 1px solid rgba(201, 65, 11, 0.16); }
.discuss b { display: block; font-size: 12.5px; font-weight: 700; }
.discuss p { margin: 3px 0 0; font-size: 10px; line-height: 1.45; color: var(--muted); }
.discuss .btn { flex: 0 0 auto; }

/* 比分下的 B 站直播跳转 */
.stream-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 13px;
  padding: 8px 10px;
  border-radius: 13px;
  text-decoration: none;
  color: #f5e1e2;
  background: linear-gradient(100deg, rgba(219, 146, 151, 0.2), rgba(219, 146, 151, 0.07));
  border: 1px solid rgba(219, 146, 151, 0.34);
  transition: transform 0.15s, background 0.2s;
}
.stream-link:active { transform: scale(0.985); }
.sl-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  flex: 0 0 auto;
  border-radius: 50%;
  color: #ffffff;
  background: #e3abaf;
  box-shadow: 0 4px 10px rgba(219, 146, 151, 0.4);
}
.sl-text { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.sl-text b { font-size: 11.5px; font-weight: 750; color: #f8ebec; letter-spacing: 0.01em; }
.sl-text small { font-size: 8.8px; color: rgba(245, 224, 226, 0.58); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stream-link > .app-icon { flex: 0 0 auto; opacity: 0.7; }

/* 地图比分条 */
.maps-strip { display: flex; flex-wrap: wrap; gap: 6px; padding: 1px 0 9px; }
.ms-item {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
  padding: 5px 8px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(255, 255, 255, 0.06);
  white-space: nowrap;
}
.ms-item small { font-size: 8.5px; color: var(--muted); }
.ms-item b { font-size: 10px; font-weight: 700; color: var(--text-2); }
.ms-score { font-size: 10px; font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }
.ms-score.win1 { color: var(--accent); }
.ms-score.win2 { color: var(--amber); }
.ms-item.live { border-color: rgba(239, 121, 108, 0.34); background: rgba(239, 121, 108, 0.08); }
.ms-live { display: inline-flex; align-items: center; gap: 3px; font-size: 9px; font-weight: 650; color: #f5afa7; }
.ms-live i { width: 4px; height: 4px; border-radius: 50%; background: #f2978d; animation: livePulse 1.3s infinite; }

/* 选手战绩对比卡 */
.cmp-card {
  padding: 13px;
  border-radius: 14px;
  background: linear-gradient(160deg, rgba(41, 37, 34, 0.96), rgba(29, 26, 23, 0.96));
  border: 1px solid var(--line);
}
.cmp-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding-bottom: 10px; border-bottom: 1px solid rgba(255, 255, 255, 0.06); }
.cmp-team { display: flex; align-items: center; gap: 6px; min-width: 0; flex: 1; }
.cmp-team.right { justify-content: flex-end; }
.cmp-team b { font-size: 12px; font-weight: 750; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cmp-vs { flex: 0 0 auto; font-size: 9.5px; font-weight: 750; letter-spacing: 0.08em; color: var(--muted); }

.cmp-scopes { display: flex; gap: 6px; overflow-x: auto; padding: 10px 0 2px; }
.cmp-scope {
  flex: 0 0 auto;
  padding: 5px 9px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 650;
  color: var(--muted);
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid transparent;
  white-space: nowrap;
}
.cmp-scope i { margin-left: 4px; font-style: normal; font-weight: 500; opacity: 0.65; }
.cmp-scope.on { color: #141210; background: #e66836; box-shadow: none; }
.cmp-scope.on i { opacity: 0.78; }

.cmp-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin: 10px 0 4px;
  padding: 8px 10px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.035);
}
.cs-side { display: flex; align-items: center; gap: 12px; }
.cs-side > div { display: flex; flex-direction: column; align-items: center; gap: 1px; }
.cs-side b { font-size: 13px; font-weight: 800; line-height: 1.1; color: var(--text); font-variant-numeric: tabular-nums; }
.cs-side small { font-size: 8.5px; color: var(--muted); }
.cs-side .pos { color: var(--green); }
.cs-side .neg { color: #f2978d; }
.cs-mid small { font-size: 8.5px; color: rgba(255, 255, 255, 0.36); white-space: nowrap; }

.cmp-table { margin-top: 2px; }
.cmp-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 10px auto minmax(0, 1fr);
  align-items: center;
  gap: 4px;
  padding: 8px 0;
}
.cmp-row + .cmp-row { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.cmp-id { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.cmp-id.left { align-items: flex-start; }
.cmp-id.right { align-items: flex-end; text-align: right; }
.cmp-who { display: flex; align-items: center; gap: 5px; min-width: 0; max-width: 100%; }
.cmp-id.right .cmp-who { flex-direction: row-reverse; }
.cmp-ava {
  width: 24px;
  height: 24px;
  flex: 0 0 auto;
  border-radius: 50%;
  object-fit: cover;
  background: radial-gradient(circle at 50% 30%, #35414a, #1a1714);
  border: 1px solid rgba(201, 65, 11, 0.42);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
}
.cmp-id.right .cmp-ava { border-color: rgba(217, 173, 98, 0.42); }
.cmp-ava.mono { display: inline-flex; align-items: center; justify-content: center; font-size: 8px; font-weight: 800; letter-spacing: 0.02em; color: var(--accent); background: rgba(201, 65, 11, 0.15); }
.cmp-ava.mono.amber { color: var(--amber); background: rgba(217, 173, 98, 0.15); }
.cmp-id b { max-width: 100%; font-size: 11px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cmp-id small { font-size: 8px; color: var(--muted); white-space: nowrap; letter-spacing: 0.01em; }
.cmp-pill {
  flex: 0 0 auto;
  width: 68px;
  padding: 5px 3px 4px;
  border-radius: 9px;
  text-align: center;
}
.cmp-pill .kda { display: flex; align-items: baseline; justify-content: center; gap: 2px; white-space: nowrap; font-variant-numeric: tabular-nums; }
.cmp-pill .kda b { font-size: 11.5px; font-weight: 800; line-height: 1.1; }
.cmp-pill .kda i { font-style: normal; font-size: 8.5px; opacity: 0.42; margin: 0 1px; }
.cmp-pill small { display: block; margin-top: 3px; font-size: 8px; line-height: 1; opacity: 0.78; white-space: nowrap; letter-spacing: 0.01em; }
.cmp-pill.left { color: #eeac92; background: rgba(201, 65, 11, 0.11); border: 1px solid rgba(201, 65, 11, 0.18); }
.cmp-pill.right { color: #ebcf9e; background: rgba(217, 173, 98, 0.1); border: 1px solid rgba(217, 173, 98, 0.17); }
.cmp-pill.empty { background: transparent; border: 1px dashed rgba(255, 255, 255, 0.07); min-height: 34px; }
.cmp-sep { font-size: 10px; text-align: center; color: rgba(255, 255, 255, 0.16); }

.cmp-foot { display: flex; flex-direction: column; gap: 3px; margin-top: 9px; padding-top: 9px; border-top: 1px solid rgba(255, 255, 255, 0.05); font-size: 9px; line-height: 1.5; color: rgba(255, 255, 255, 0.42); }

/* 未开赛：首发阵容 */
.lineup-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 11px; }
.lu-row { display: flex; align-items: center; gap: 6px; margin-bottom: 5px; padding: 6px 8px; border-radius: 9px; background: rgba(255, 255, 255, 0.035); font-size: 11px; }
.lu-row i {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 15px;
  height: 15px;
  flex: 0 0 auto;
  border-radius: 50%;
  font-style: normal;
  font-size: 8px;
  font-weight: 700;
  color: var(--accent);
  background: rgba(201, 65, 11, 0.16);
}
.lu-row b { font-size: 11px; font-weight: 650; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lineup-col.right .lu-row { flex-direction: row-reverse; }
.lineup-col.right .lu-row i { color: var(--amber); background: rgba(217, 173, 98, 0.15); }
.lu-ava {
  width: 24px;
  height: 24px;
  flex: 0 0 auto;
  border-radius: 50%;
  object-fit: cover;
  background: radial-gradient(circle at 50% 30%, #35414a, #1a1714);
  border: 1px solid rgba(201, 65, 11, 0.38);
}
.lineup-col.right .lu-ava { border-color: rgba(217, 173, 98, 0.38); }
.lu-ava.mono { display: inline-flex; align-items: center; justify-content: center; font-size: 7.5px; font-weight: 800; color: var(--accent); background: rgba(201, 65, 11, 0.15); }
.lineup-col.right .lu-ava.mono { color: var(--amber); background: rgba(217, 173, 98, 0.15); }

.score-skeleton { height: 246px; border-radius: 14px; }
.map-skeleton { height: 260px; margin-top: 14px; border-radius: 14px; }
.list-skeleton { height: 200px; margin-top: 20px; border-radius: 14px; }
</style>
