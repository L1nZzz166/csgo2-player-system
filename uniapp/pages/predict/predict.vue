<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { assetUrl, getPredict, getRankings } from '../../api/request'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const loadError = ref('')
const teams = ref([])

const team1Id = ref(Number(props.query.team1) || 1)
const team2Id = ref(Number(props.query.team2) || 2)

const predictLoading = ref(false)
const predictError = ref('')
const result = ref(null)

const picker = ref('')
const pickerKeyword = ref('')
const pickerRegion = ref('')

const REGIONS = [
  { value: '', label: '全部' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
  { value: 'ALL', label: '全球' },
]

const team1 = computed(() => teams.value.find((t) => Number(t.id) === Number(team1Id.value)) || null)
const team2 = computed(() => teams.value.find((t) => Number(t.id) === Number(team2Id.value)) || null)

const filteredTeams = computed(() => {
  const kw = pickerKeyword.value.trim().toLowerCase()
  return teams.value.filter((t) => {
    if (pickerRegion.value && t.region !== pickerRegion.value) return false
    if (!kw) return true
    return `${t.name} ${t.short_name} ${t.country}`.toLowerCase().includes(kw)
  })
})

const winnerIs1 = computed(() => result.value && Number(result.value.predicted_winner?.id) === Number(team1Id.value))
const bar1 = computed(() => Number(result.value?.win_rate1 || 0))

function swapTeams() {
  if (predictLoading.value) return
  const a = team1Id.value
  team1Id.value = team2Id.value
  team2Id.value = a
  loadPredict()
}

function openPicker(side) {
  picker.value = side
  pickerKeyword.value = ''
  pickerRegion.value = ''
}

function chooseTeam(team) {
  const side = picker.value
  if (!side) return
  if (side === 'team1') {
    if (Number(team.id) === Number(team2Id.value)) team2Id.value = team1Id.value
    team1Id.value = Number(team.id)
  } else {
    if (Number(team.id) === Number(team1Id.value)) team1Id.value = team2Id.value
    team2Id.value = Number(team.id)
  }
  picker.value = ''
  loadPredict()
}

function pickOther(team) {
  if (Number(team.id) === Number(team1Id.value)) {
    openPicker('team1')
    return
  }
  team2Id.value = Number(team.id)
  loadPredict()
}

async function loadTeams() {
  loading.value = true
  loadError.value = ''
  try {
    const data = await getRankings({ page: 1, size: 100 })
    teams.value = data?.list || []
    if (teams.value.length) {
      const ids = new Set(teams.value.map((t) => Number(t.id)))
      if (!ids.has(Number(team1Id.value))) team1Id.value = Number(teams.value[0].id)
      if (!ids.has(Number(team2Id.value)) || Number(team2Id.value) === Number(team1Id.value)) {
        const other = teams.value.find((t) => Number(t.id) !== Number(team1Id.value))
        team2Id.value = other ? Number(other.id) : Number(team1Id.value)
      }
    }
  } catch (err) {
    loadError.value = err?.message || '战队数据加载失败'
  } finally {
    loading.value = false
  }
}

async function loadPredict() {
  if (!team1Id.value || !team2Id.value || Number(team1Id.value) === Number(team2Id.value)) return
  predictLoading.value = true
  predictError.value = ''
  try {
    const data = await getPredict(team1Id.value, team2Id.value)
    result.value = data
  } catch (err) {
    predictError.value = err?.message || '预测失败，请稍后重试'
    result.value = null
  } finally {
    predictLoading.value = false
  }
}

function avatar(p) {
  return assetUrl(p?.avatar_url || '')
}

function factorWidth(row, side) {
  const a = Number(row.team1) || 0
  const b = Number(row.team2) || 0
  const max = Math.max(a, b, 0.0001)
  return `${Math.max(6, Math.round(((side === 'team1' ? a : b) / max) * 100))}%`
}

function recentList(team) {
  return (team?.recent?.matches || []).slice(0, 5)
}

async function init() {
  await loadTeams()
  if (!loadError.value) loadPredict()
}

onMounted(init)
</script>

<template>
  <view class="page inner predict-page">
    <PageHeader title="胜负猜测" subtitle="历史比赛数据建模 · 两队交手胜率预测">
      <template #right>
        <button class="icon-btn" type="button" aria-label="去 BP 模拟" title="同对阵去 BP 模拟" @click="nav(`/pages/bp/bp?team1=${team1Id}&team2=${team2Id}&fmt=bo3`)">
          <AppIcon name="filter" :size="17" />
        </button>
        <button class="icon-btn" type="button" aria-label="交换对阵双方" :disabled="predictLoading" @click="swapTeams">
          <AppIcon name="refresh" :size="18" />
        </button>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton vs-skeleton"></view>
      <view class="skeleton result-skeleton"></view>
    </template>

    <view v-else-if="loadError" class="state error">
      <AppIcon name="info" :size="24" />
      <div style="margin-top: 6px">{{ loadError }}</div>
      <button class="btn primary small" type="button" @click="init">重试</button>
    </view>

    <template v-else>
      <!-- 选择对阵双方 -->
      <view class="vs-card">
        <button class="vs-side" type="button" @click="openPicker('team1')">
          <TeamLogo v-if="team1" :name="team1.name" :size="52" ring />
          <b>{{ team1?.short_name || '选择主队' }}</b>
          <small>{{ team1?.name || '点击选择' }}</small>
          <span class="vs-pick"><AppIcon name="chevron-down" :size="11" /> 更换</span>
        </button>
        <div class="vs-mid">
          <span class="vs-badge">VS</span>
          <button class="vs-swap" type="button" aria-label="交换" @click="swapTeams">
            <AppIcon name="refresh" :size="13" />
          </button>
        </div>
        <button class="vs-side right" type="button" @click="openPicker('team2')">
          <TeamLogo v-if="team2" :name="team2.name" :size="52" ring />
          <b>{{ team2?.short_name || '选择客队' }}</b>
          <small>{{ team2?.name || '点击选择' }}</small>
          <span class="vs-pick"><AppIcon name="chevron-down" :size="11" /> 更换</span>
        </button>
      </view>

      <div class="predict-actions">
        <button class="btn primary block" type="button" :disabled="predictLoading || !team1 || !team2" @click="loadPredict">
          <AppIcon name="sparkles" :size="15" />
          {{ predictLoading ? '模型计算中…' : '重新预测' }}
        </button>
      </div>

      <template v-if="predictLoading">
        <view class="skeleton result-skeleton"></view>
      </template>

      <view v-else-if="predictError" class="state error card">
        <AppIcon name="info" :size="24" />
        <div style="margin-top: 6px">{{ predictError }}</div>
        <button class="btn small" type="button" @click="loadPredict">重新预测</button>
      </view>

      <template v-else-if="result">
        <!-- 预测结论 -->
        <view class="verdict-card" :class="{ win1: winnerIs1, win2: !winnerIs1 }">
          <div class="verdict-top">
            <div class="prob-side left">
              <small>{{ result.team1.short_name }} 胜率</small>
              <b>{{ result.win_rate1 }}<i>%</i></b>
            </div>
            <div class="verdict-mid">
              <span class="conf-chip">{{ result.confidence }}</span>
              <small>置信度</small>
            </div>
            <div class="prob-side right">
              <small>{{ result.team2.short_name }} 胜率</small>
              <b>{{ result.win_rate2 }}<i>%</i></b>
            </div>
          </div>
          <div class="prob-bar">
            <span class="pb-left" :style="{ width: `${bar1}%` }"></span>
            <span class="pb-right" :style="{ width: `${100 - bar1}%` }"></span>
          </div>
          <div class="verdict-result">
            <div class="vr-team">
              <TeamLogo :name="result.predicted_winner.name" :size="38" />
              <div>
                <small>预测胜者</small>
                <b>{{ result.predicted_winner.short_name }} <span>{{ result.predicted_score }}</span></b>
              </div>
            </div>
            <div class="vr-score">
              <small>预测比分（BO3）</small>
              <b>{{ result.predicted_score }}</b>
            </div>
          </div>
          <p class="verdict-note">{{ result.explanation }}</p>
        </view>

        <!-- 胜率因子 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">胜率因子</h3>
            <div class="section-sub">左侧 {{ result.team1.short_name }} · 右侧 {{ result.team2.short_name }}</div>
          </div>
        </div>
        <view class="factor-card">
          <div v-for="row in result.factors" :key="row.key" class="factor-row">
            <div class="fr-head">
              <span class="fr-label">{{ row.label }}</span>
              <span v-if="row.weight != null" class="fr-weight">权重 {{ Math.round(row.weight * 100) }}%</span>
              <span v-else class="fr-weight h2h">交手修正 {{ Math.round(result.h2h_weight * 100) }}%</span>
            </div>
            <div class="fr-values">
              <b class="left" :class="{ better: row.better === 'team1' }">{{ row.display1 }}</b>
              <div class="fr-bars">
                <div class="fr-bar left">
                  <i :style="{ width: factorWidth(row, 'team1') }"></i>
                </div>
                <div class="fr-bar right">
                  <i :style="{ width: factorWidth(row, 'team2') }"></i>
                </div>
              </div>
              <b class="right" :class="{ better: row.better === 'team2' }">{{ row.display2 }}</b>
            </div>
          </div>
        </view>

        <!-- 近期状态 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">近期状态</h3>
            <div class="section-sub">各自最近 {{ result.sample.window }} 场战绩</div>
          </div>
        </div>
        <view class="form-card">
          <div v-for="team in [result.team1, result.team2]" :key="team.id" class="form-team">
            <div class="form-head">
              <TeamLogo :name="team.name" :size="30" />
              <b>{{ team.name }}</b>
              <span class="form-rate" :class="{ good: team.recent.win_rate >= 60 }">
                {{ team.recent.wins }} 胜 {{ team.recent.losses }} 负 · {{ team.recent.win_rate }}%
              </span>
            </div>
            <div class="form-list">
              <button
                v-for="m in recentList(team)"
                :key="m.id"
                class="form-row"
                type="button"
                @click="nav(`/pages/detail/detail?id=${m.id}`)"
              >
                <span class="form-res" :class="{ win: m.result === 'W' }">{{ m.result }}</span>
                <b class="form-opp">{{ m.opponent_short_name }}</b>
                <span class="form-score">{{ m.score }}</span>
                <small>{{ m.date }}</small>
                <small class="form-map">{{ m.map_name }}</small>
              </button>
            </div>
          </div>
        </view>

        <!-- 历史交手 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">历史交手</h3>
            <div class="section-sub">
              {{ result.h2h.total ? `${result.team1.short_name} ${result.h2h.team1_wins} 胜 - ${result.h2h.team2_wins} 胜 ${result.team2.short_name}` : '近年没有交手记录' }}
            </div>
          </div>
        </div>
        <view v-if="result.h2h.total" class="h2h-card">
          <div class="h2h-summary">
            <b>{{ result.h2h.team1_wins }}</b>
            <span class="h2h-bar"><i :style="{ width: `${result.h2h.team1_rate}%` }"></i></span>
            <b>{{ result.h2h.team2_wins }}</b>
          </div>
          <button
            v-for="m in result.h2h.matches"
            :key="m.id"
            class="h2h-row"
            type="button"
            @click="nav(`/pages/detail/detail?id=${m.id}`)"
          >
            <span class="h2h-score" :class="{ win1: m.winner_id === result.team1.id }">
              {{ m.team1_name }} {{ m.score1 }} : {{ m.score2 }} {{ m.team2_name }}
            </span>
            <small>{{ m.date }} · {{ m.event_name }} · {{ m.format }} · {{ m.map_name }}</small>
          </button>
        </view>
        <view v-else class="card empty-h2h">
          <AppIcon name="info" :size="18" />
          <span>两队近年没有交锋，模型只按整体实力与近期状态判断。</span>
        </view>

        <!-- 关键选手 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">关键选手</h3>
            <div class="section-sub">两队阵容中 Rating 最高的 3 名选手</div>
          </div>
        </div>
        <div class="key-grid">
          <view v-for="team in [result.team1, result.team2]" :key="team.id" class="key-card">
            <div class="key-team">
              <TeamLogo :name="team.name" :size="26" />
              <b>{{ team.short_name }}</b>
              <small>均评 {{ team.avg_rating }}</small>
            </div>
            <div v-for="p in team.key_players" :key="p.id" class="key-row">
              <img v-if="p.avatar_url" class="key-ava" :src="avatar(p)" :alt="p.nickname" loading="lazy" />
              <span v-else class="key-ava mono">{{ p.nickname.slice(0, 2).toUpperCase() }}</span>
              <div class="grow">
                <b>{{ p.nickname }}</b>
                <small>{{ p.role }} · {{ p.mvp_count }} 次 MVP</small>
              </div>
              <span class="key-rating">{{ Number(p.rating).toFixed(2) }}</span>
            </div>
          </view>
        </div>

        <!-- 模型说明 -->
        <view class="method-card">
          <div class="method-title"><AppIcon name="info" :size="14" /> 预测方法</div>
          <p>{{ result.method }}</p>
          <p>{{ result.note }}</p>
          <small>样本：{{ result.sample.matches }} 场已结束比赛（{{ result.sample.start_date }} ~ {{ result.sample.end_date }}）· 生成于 {{ result.generated_at }}</small>
        </view>

        <!-- 换个对手试试 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">换组对手试试</h3>
            <div class="section-sub">点击战队即与 {{ result.team1.short_name }} 重新推演</div>
          </div>
        </div>
        <div class="quick-teams">
          <button
            v-for="t in teams.slice(0, 10)"
            :key="t.id"
            class="qt-item"
            :class="{ on: Number(t.id) === Number(team2Id) }"
            type="button"
            @click="pickOther(t)"
          >
            <TeamLogo :name="t.name" :size="26" />
            <span>{{ t.short_name }}</span>
          </button>
        </div>
      </template>
    </template>

    <!-- 战队选择弹层 -->
    <view v-if="picker" class="sheet-mask" @click.self="picker = ''">
      <view class="sheet picker-sheet">
        <view class="sheet-grip"></view>
        <div class="sheet-head">
          <b class="sheet-title">{{ picker === 'team1' ? '选择主队' : '选择客队' }}</b>
          <button class="icon-btn" type="button" aria-label="关闭" @click="picker = ''">
            <AppIcon name="close" :size="18" />
          </button>
        </div>
        <input v-model="pickerKeyword" class="picker-search" placeholder="搜索战队名称或国家/地区" />
        <div class="chips picker-chips">
          <button
            v-for="r in REGIONS"
            :key="r.value"
            class="chip"
            :class="{ on: pickerRegion === r.value }"
            type="button"
            @click="pickerRegion = r.value"
          >
            {{ r.label }}
          </button>
        </div>
        <div class="picker-list">
          <button
            v-for="t in filteredTeams"
            :key="t.id"
            class="picker-row"
            :class="{ on: Number(t.id) === Number(picker === 'team1' ? team1Id : team2Id) }"
            type="button"
            @click="chooseTeam(t)"
          >
            <TeamLogo :name="t.name" :size="36" />
            <div class="grow">
              <b>{{ t.name }}</b>
              <small>{{ t.region_label }} · {{ t.country }} · {{ t.ranking_points }} 积分</small>
            </div>
            <AppIcon
              v-if="Number(t.id) === Number(picker === 'team1' ? team1Id : team2Id)"
              name="check"
              :size="17"
            />
          </button>
          <div v-if="!filteredTeams.length" class="picker-empty">没有匹配的战队</div>
        </div>
      </view>
    </view>
  </view>
</template>

<style scoped>
.predict-page { padding-top: env(safe-area-inset-top); }
.predict-page .page-head { margin-bottom: 10px; }
.vs-skeleton { height: 150px; border-radius: 14px; }
.result-skeleton { height: 300px; margin-top: 12px; border-radius: 14px; }

/* 对阵选择卡 */
.vs-card {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 14px 8px;
  border-radius: 14px;
  background:
    radial-gradient(ellipse at 15% 0%, rgba(201, 65, 11, 0.18), transparent 55%),
    radial-gradient(ellipse at 85% 0%, rgba(217, 173, 98, 0.16), transparent 55%),
    linear-gradient(165deg, #292521, #1c1917);
  border: 1px solid var(--line);
}
.vs-side {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 4px 2px;
  text-align: center;
  border-radius: 14px;
  transition: background 0.16s;
}
.vs-side:active { background: rgba(255, 255, 255, 0.05); }
.vs-side b { max-width: 100%; font-size: 13.5px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vs-side small { max-width: 100%; font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vs-pick { display: inline-flex; align-items: center; gap: 1px; margin-top: 3px; padding: 2px 7px; border-radius: 5px; font-size: 9px; color: var(--accent); background: rgba(201, 65, 11, 0.1); }
.vs-side.right .vs-pick { color: var(--amber); background: rgba(217, 173, 98, 0.11); }
.vs-mid { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.vs-badge { font-size: 15px; font-weight: 850; font-style: italic; letter-spacing: 0.04em; color: rgba(255, 255, 255, 0.55); }
.vs-swap { width: 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; color: var(--text-2); background: rgba(255, 255, 255, 0.07); border: 1px solid rgba(255, 255, 255, 0.07); }
.vs-swap:active { transform: rotate(180deg); color: var(--accent); }
.predict-actions { margin: 12px 0 4px; }
.predict-actions .btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }

/* 结论卡 */
.verdict-card {
  margin-top: 12px;
  padding: 16px 14px 14px;
  border-radius: 14px;
  background:
    radial-gradient(ellipse at 20% 0%, rgba(201, 65, 11, 0.2), transparent 55%),
    radial-gradient(ellipse at 80% 0%, rgba(217, 173, 98, 0.16), transparent 55%),
    linear-gradient(160deg, #2a2622, #1c1917);
  border: 1px solid rgba(201, 65, 11, 0.22);
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.28);
}
.verdict-card.win2 { border-color: rgba(217, 173, 98, 0.26); }
.verdict-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.prob-side { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.prob-side.right { align-items: flex-end; text-align: right; }
.prob-side small { font-size: 9.5px; color: var(--muted); white-space: nowrap; }
.prob-side b { font-size: 32px; font-weight: 850; line-height: 1; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }
.prob-side b i { font-style: normal; font-size: 14px; font-weight: 700; margin-left: 1px; opacity: 0.7; }
.prob-side.left b { color: var(--accent); }
.prob-side.right b { color: var(--amber); }
.verdict-mid { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.verdict-mid small { font-size: 8.5px; color: var(--muted); }
.conf-chip { padding: 3px 9px; border-radius: 5px; font-size: 10px; font-weight: 700; color: #141210; background: #e66836; white-space: nowrap; }
.prob-bar { display: flex; height: 9px; margin-top: 13px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.07); }
.prob-bar span { display: block; height: 100%; transition: width 0.5s cubic-bezier(0.22, 1, 0.36, 1); }
.pb-left { background: #b03809; }
.pb-right { background: #d9ad62; }
.verdict-result { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 13px; padding: 10px 12px; border-radius: 14px; background: rgba(255, 255, 255, 0.045); }
.vr-team { display: flex; align-items: center; gap: 9px; min-width: 0; }
.vr-team div { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.vr-team small, .vr-score small { font-size: 8.5px; color: var(--muted); }
.vr-team b { font-size: 14px; font-weight: 800; white-space: nowrap; }
.vr-team b span { margin-left: 4px; color: var(--accent); font-variant-numeric: tabular-nums; }
.vr-score { display: flex; flex-direction: column; align-items: flex-end; gap: 1px; flex: 0 0 auto; }
.vr-score b { font-size: 18px; font-weight: 850; color: var(--amber); letter-spacing: 0.02em; font-variant-numeric: tabular-nums; }
.verdict-note { margin: 11px 0 0; font-size: 10px; line-height: 1.65; color: #acb9c3; }

/* 因子卡 */
.factor-card { padding: 4px 14px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.factor-row { padding: 11px 0; }
.factor-row + .factor-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.fr-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 7px; }
.fr-label { font-size: 11px; font-weight: 650; color: var(--text-2); }
.fr-weight { font-size: 8.5px; color: var(--muted); padding: 2px 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.05); }
.fr-weight.h2h { color: var(--purple); background: rgba(222, 197, 167, 0.12); }
.fr-values { display: grid; grid-template-columns: 86px 1fr 86px; align-items: center; gap: 8px; }
.fr-values b { font-size: 10px; font-weight: 600; color: #9dacb8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-variant-numeric: tabular-nums; }
.fr-values b.left { text-align: left; }
.fr-values b.right { text-align: right; }
.fr-values b.better { color: var(--text); font-weight: 750; }
.fr-values b.left.better { color: #ec8c66; }
.fr-values b.right.better { color: #e8c78f; }
.fr-bars { display: flex; flex-direction: column; gap: 4px; }
.fr-bar { height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.06); overflow: hidden; }
.fr-bar.left { display: flex; justify-content: flex-end; }
.fr-bar i { display: block; height: 100%; border-radius: 5px; transition: width 0.4s ease; }
.fr-bar.left i { background: #b03809; }
.fr-bar.right i { background: #e8c78f; }

/* 近期状态 */
.form-card { padding: 4px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.form-team { padding: 10px 0; }
.form-team + .form-team { border-top: 1px solid rgba(255, 255, 255, 0.06); }
.form-head { display: flex; align-items: center; gap: 7px; margin-bottom: 7px; }
.form-head b { flex: 1; min-width: 0; font-size: 12px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.form-rate { flex: 0 0 auto; font-size: 9px; color: var(--muted); }
.form-rate.good { color: var(--accent); }
.form-row { display: flex; align-items: center; gap: 7px; width: 100%; padding: 5px 0; text-align: left; }
.form-row + .form-row { border-top: 1px dashed rgba(255, 255, 255, 0.045); }
.form-res { width: 18px; height: 18px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 6px; font-size: 9px; font-weight: 800; color: #f5afa7; background: rgba(239, 121, 108, 0.14); }
.form-res.win { color: #dc8766; background: rgba(209, 106, 65, 0.15); }
.form-opp { flex: 1; min-width: 0; font-size: 10.5px; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.form-score { font-size: 10.5px; font-weight: 700; color: var(--text-2); font-variant-numeric: tabular-nums; }
.form-row small { font-size: 8.5px; color: var(--muted); white-space: nowrap; }
.form-map { max-width: 52px; overflow: hidden; text-overflow: ellipsis; }
.form-row:active { opacity: 0.75; }

/* 历史交手 */
.h2h-card { padding: 12px 14px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.h2h-summary { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.h2h-summary b { font-size: 16px; font-weight: 800; color: var(--text); font-variant-numeric: tabular-nums; }
.h2h-bar { flex: 1; height: 6px; border-radius: 5px; background: rgba(217, 173, 98, 0.45); overflow: hidden; }
.h2h-bar i { display: block; height: 100%; border-radius: 5px; background: #b03809; }
.h2h-row { display: flex; flex-direction: column; gap: 2px; width: 100%; padding: 8px 0; text-align: left; }
.h2h-row + .h2h-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.h2h-score { font-size: 11.5px; font-weight: 700; color: var(--text-2); }
.h2h-score.win1 { color: #ec8c66; }
.h2h-row small { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.empty-h2h { display: flex; align-items: center; gap: 9px; font-size: 11px; color: var(--muted); line-height: 1.6; }

/* 关键选手 */
.key-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.key-card { padding: 11px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.key-team { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; }
.key-team b { flex: 1; min-width: 0; font-size: 11.5px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.key-team small { flex: 0 0 auto; font-size: 8.5px; color: var(--muted); }
.key-row { display: flex; align-items: center; gap: 6px; padding: 6px 0; }
.key-row + .key-row { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.key-ava { width: 26px; height: 26px; flex: 0 0 auto; border-radius: 50%; object-fit: cover; background: #282420; border: 1px solid rgba(201, 65, 11, 0.3); }
.key-ava.mono { display: inline-flex; align-items: center; justify-content: center; font-size: 8px; font-weight: 800; color: var(--accent); }
.key-row .grow { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.key-row b { font-size: 10.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.key-row small { font-size: 8px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.key-rating { flex: 0 0 auto; font-size: 11px; font-weight: 800; color: var(--accent); font-variant-numeric: tabular-nums; }

/* 模型说明 */
.method-card { margin-top: 18px; padding: 13px 14px; border-radius: 14px; background: rgba(255, 255, 255, 0.028); border: 1px dashed rgba(255, 255, 255, 0.12); }
.method-title { display: flex; align-items: center; gap: 6px; font-size: 11px; font-weight: 700; color: var(--text-2); margin-bottom: 6px; }
.method-card p { margin: 0 0 5px; font-size: 9.5px; line-height: 1.65; color: #8d9fad; }
.method-card small { display: block; font-size: 8.5px; color: #627788; line-height: 1.5; }

/* 快速换对手 */
.quick-teams { display: flex; gap: 8px; overflow-x: auto; margin: 0 -14px; padding: 0 14px 6px; }
.qt-item { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center; gap: 5px; width: 66px; padding: 9px 4px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); font-size: 9.5px; font-weight: 650; color: var(--text-2); }
.qt-item span { max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.qt-item.on { border-color: rgba(217, 173, 98, 0.55); background: rgba(217, 173, 98, 0.08); color: #e8c78f; }
.qt-item:active { transform: scale(0.96); }

/* 选择弹层 */
.picker-sheet { max-height: 78vh; display: flex; flex-direction: column; }
.picker-search { width: 100%; height: 40px; padding: 0 12px; border-radius: 12px; font-size: 12px; color: var(--text); background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.08); }
.picker-search::placeholder { color: #677d8f; }
.picker-chips { margin: 10px 0 6px; }
.picker-list { flex: 1; min-height: 0; overflow-y: auto; padding-bottom: 8px; }
.picker-row { display: flex; align-items: center; gap: 10px; width: 100%; padding: 9px 6px; text-align: left; border-radius: 12px; }
.picker-row + .picker-row { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.picker-row .grow { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.picker-row b { font-size: 12.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.picker-row small { font-size: 9px; color: var(--muted); }
.picker-row.on { background: rgba(201, 65, 11, 0.07); color: var(--accent); }
.picker-empty { padding: 24px 0; text-align: center; font-size: 11px; color: var(--muted); }
</style>
