<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { assetUrl, getBpSimulation, getRankings } from '../../api/request'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const loading = ref(true)
const loadError = ref('')
const teams = ref([])

const team1Id = ref(Number(props.query.team1) || 1)
const team2Id = ref(Number(props.query.team2) || 2)
const fmt = ref(['bo1', 'bo3', 'bo5'].includes(String(props.query.fmt || '')) ? String(props.query.fmt) : 'bo3')

const simLoading = ref(false)
const simError = ref('')
const result = ref(null)

const picker = ref('')
const pickerKeyword = ref('')
const pickerRegion = ref('')

const FORMATS = [
  { value: 'bo1', label: 'BO1', desc: '单图决胜' },
  { value: 'bo3', label: 'BO3', desc: '三图两胜' },
  { value: 'bo5', label: 'BO5', desc: '五图三胜' },
]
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

const winnerIs1 = computed(() => result.value?.predicted_winner_side === 'team1')
const bar1 = computed(() => Number(result.value?.win_rate1 || 0))
const maxDist = computed(() => Math.max(1, ...(result.value?.score_distribution || []).map((row) => Number(row.prob) || 0)))
const topDistribution = computed(() => (result.value?.score_distribution || []).slice(0, 4))
const poolRows = computed(() => result.value?.maps || [])

function swapTeams() {
  if (simLoading.value) return
  const a = team1Id.value
  team1Id.value = team2Id.value
  team2Id.value = a
  runBp()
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
  runBp()
}

function chooseFormat(value) {
  if (simLoading.value || fmt.value === value) return
  fmt.value = value
  runBp()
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

async function runBp() {
  if (!team1Id.value || !team2Id.value || Number(team1Id.value) === Number(team2Id.value)) return
  simLoading.value = true
  simError.value = ''
  try {
    result.value = await getBpSimulation(team1Id.value, team2Id.value, fmt.value)
  } catch (err) {
    simError.value = err?.message || 'BP 推演失败，请稍后重试'
    result.value = null
  } finally {
    simLoading.value = false
  }
}

function recordText(stat) {
  if (!stat || !stat.played) return '暂无样本'
  return `${stat.played} 场 ${stat.wins} 胜 · ${stat.win_rate}%`
}

function poolWidth(value) {
  return `${Math.max(6, Math.min(100, Number(value) || 0))}%`
}

function distWidth(prob) {
  return `${Math.max(4, Math.round((Number(prob) || 0) / maxDist.value * 100))}%`
}

async function init() {
  await loadTeams()
  if (!loadError.value) runBp()
}

onMounted(init)
</script>

<template>
  <view class="page inner bp-page">
    <PageHeader title="BP 模拟器" subtitle="禁用与选用推演 · 基于历史地图战绩">
      <template #right>
        <button class="icon-btn" type="button" aria-label="去胜负预测" title="同对阵去胜负预测" @click="nav(`/pages/predict/predict?team1=${team1Id}&team2=${team2Id}`)">
          <AppIcon name="crosshair" :size="17" />
        </button>
        <button class="icon-btn" type="button" aria-label="交换对阵双方" :disabled="simLoading" @click="swapTeams">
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
      <!-- 对阵选择 -->
      <view class="vs-card">
        <button class="vs-side" type="button" @click="openPicker('team1')">
          <TeamLogo v-if="team1" :name="team1.name" :size="50" ring />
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
          <TeamLogo v-if="team2" :name="team2.name" :size="50" ring />
          <b>{{ team2?.short_name || '选择客队' }}</b>
          <small>{{ team2?.name || '点击选择' }}</small>
          <span class="vs-pick"><AppIcon name="chevron-down" :size="11" /> 更换</span>
        </button>
      </view>

      <!-- 赛制 -->
      <div class="fmt-row">
        <button
          v-for="item in FORMATS"
          :key="item.value"
          class="fmt-btn"
          :class="{ on: fmt === item.value }"
          type="button"
          @click="chooseFormat(item.value)"
        >
          <b>{{ item.label }}</b>
          <small>{{ item.desc }}</small>
        </button>
      </div>

      <div class="bp-actions">
        <button class="btn primary block" type="button" :disabled="simLoading || !team1 || !team2" @click="runBp">
          <AppIcon name="filter" :size="15" />
          {{ simLoading ? '推演中…' : '生成 BP 推演' }}
        </button>
      </div>

      <template v-if="simLoading">
        <view class="skeleton result-skeleton"></view>
      </template>

      <view v-else-if="simError" class="state error card">
        <AppIcon name="info" :size="24" />
        <div style="margin-top: 6px">{{ simError }}</div>
        <button class="btn small" type="button" @click="runBp">重新推演</button>
      </view>

      <template v-else-if="result">
        <!-- 系列赛结论 -->
        <view class="verdict-card" :class="{ win2: !winnerIs1 }">
          <div class="verdict-top">
            <div class="prob-side left">
              <small>{{ result.team1.short_name }} 系列赛胜率</small>
              <b>{{ result.win_rate1 }}<i>%</i></b>
            </div>
            <div class="verdict-mid">
              <span class="conf-chip">{{ result.format_label }}</span>
              <small>预测比分</small>
            </div>
            <div class="prob-side right">
              <small>{{ result.team2.short_name }} 系列赛胜率</small>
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
                <b>{{ result.predicted_winner.short_name }}</b>
              </div>
            </div>
            <div class="vr-score">
              <small>预测大比分 · {{ result.format_label }}</small>
              <b>{{ result.predicted_score }}</b>
            </div>
          </div>
          <div class="dist-list">
            <div v-for="row in topDistribution" :key="row.score" class="dist-row">
              <span class="dist-score" :class="{ win: row.winner === 'team1' }">{{ row.score }}</span>
              <span class="dist-track"><i :class="{ alt: row.winner !== 'team1' }" :style="{ width: distWidth(row.prob) }"></i></span>
              <small>{{ row.prob }}%</small>
            </div>
          </div>
          <p class="verdict-note">
            样本：{{ result.sample.matches }} 场已结束比赛（{{ result.sample.start_date }} ~ {{ result.sample.end_date }}）· {{ result.sample.maps }} 张现役地图
          </p>
        </view>

        <!-- 选图板 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">地图选图板</h3>
            <div class="section-sub">8 张图池 · 主队先禁 · 剩余 1 张决胜</div>
          </div>
        </div>
        <div class="map-board">
          <div
            v-for="m in poolRows"
            :key="m.slug"
            class="map-tile"
            :class="`st-${m.status}`"
            :style="{ '--map-accent': m.accent || '#c9410b' }"
          >
            <span class="mt-step">{{ m.step }}</span>
            <img :src="assetUrl(m.icon)" :alt="m.label" loading="lazy" />
            <b>{{ m.label }}</b>
            <span class="mt-tag">{{ m.status_label }}</span>
            <small>{{ m.team_short_name || '双方争胜' }}</small>
          </div>
        </div>

        <!-- 推演步骤 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">禁用 / 选用流程</h3>
            <div class="section-sub">每一步都给出预测胜率与理由</div>
          </div>
        </div>
        <view class="steps-card">
          <div v-for="step in result.steps" :key="step.order" class="step-row" :class="`act-${step.action}`">
            <div class="step-top">
              <span class="step-no">{{ step.order }}</span>
              <TeamLogo v-if="step.team_short_name" :name="step.team_name" :size="22" />
              <span v-else class="step-decider"><AppIcon name="star" :size="12" /></span>
              <span class="step-team">{{ step.action === 'decider' ? '双方' : step.team_short_name }}</span>
              <span class="step-act">{{ step.action_label }}</span>
              <img class="step-map-ic" :src="assetUrl(step.map.icon)" :alt="step.map.label" loading="lazy" />
              <b class="step-map">{{ step.map.label }}</b>
              <span class="step-prob">{{ Number(step.win_prob).toFixed(1) }}%</span>
            </div>
            <p class="step-reason">{{ step.reason }}</p>
          </div>
        </view>

        <!-- 逐图胜率 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">逐图胜率</h3>
            <div class="section-sub">按出场顺序：选用图在前，决胜图压轴</div>
          </div>
        </div>
        <view class="played-card">
          <div v-for="row in result.map_results" :key="row.slug" class="played-row">
            <div class="pr-head">
              <span class="pr-no">{{ row.order }}</span>
              <img :src="assetUrl(row.icon)" :alt="row.label" loading="lazy" />
              <div class="grow">
                <b>{{ row.label }} <small>{{ row.name_cn }}</small></b>
                <small class="pr-role">
                  {{ row.role_label }}<template v-if="row.picked_by_short_name"> · {{ row.picked_by_short_name }} 选用</template> · {{ row.predicted_winner_short_name }} 占优
                </small>
              </div>
              <span class="pr-pct">{{ row.win_prob1 }}<i>%</i></span>
            </div>
            <div class="pr-bar">
              <span class="pr-left" :style="{ width: `${row.win_prob1}%` }"></span>
              <span class="pr-right" :style="{ width: `${row.win_prob2}%` }"></span>
            </div>
            <div class="pr-foot">
              <span>{{ row.team1.short_name }} {{ Number(row.win_prob1).toFixed(1) }}%</span>
              <span>{{ row.team2.short_name }} {{ Number(row.win_prob2).toFixed(1) }}%</span>
            </div>
            <div class="pr-stats">
              <span><b>{{ result.team1.short_name }}</b> {{ recordText(row.team1) }}</span>
              <span><b>{{ result.team2.short_name }}</b> {{ recordText(row.team2) }}</span>
            </div>
          </div>
        </view>

        <!-- 地图池实力对比 -->
        <div class="section-head">
          <div>
            <h3 class="section-title">全图池实力对比</h3>
            <div class="section-sub">实力分 = 地图胜率 60% + 整体胜率 25% + 阵容均评 15%</div>
          </div>
        </div>
        <view class="pool-card">
          <div class="pool-legend">
            <span><i class="lg left"></i>{{ result.team1.short_name }} 均评 {{ result.team1.avg_rating }}</span>
            <span><i class="lg right"></i>{{ result.team2.short_name }} 均评 {{ result.team2.avg_rating }}</span>
          </div>
          <div v-for="row in poolRows" :key="row.slug" class="pool-row">
            <span class="pool-name">{{ row.label }}</span>
            <div class="pool-bars">
              <div class="pool-line">
                <i class="left" :style="{ width: poolWidth(row.strength1) }"></i>
                <em>{{ row.strength1 }}</em>
              </div>
              <div class="pool-line">
                <i class="right" :style="{ width: poolWidth(row.strength2) }"></i>
                <em>{{ row.strength2 }}</em>
              </div>
            </div>
            <span class="pool-tag" :class="`st-${row.status}`">{{ row.status_label }}</span>
          </div>
        </view>

        <!-- 方法说明 -->
        <view class="method-card">
          <div class="method-title"><AppIcon name="info" :size="14" /> 推演方法</div>
          <p>{{ result.method }}</p>
          <p class="method-note">{{ result.note }}</p>
          <small>生成于 {{ result.generated_at }} · 样本 {{ result.sample.matches }} 场已结束比赛</small>
        </view>
      </template>
    </template>

    <!-- 选队弹层 -->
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
.bp-page { padding-top: env(safe-area-inset-top); }
.bp-page .page-head { margin-bottom: 10px; }
.vs-skeleton { height: 150px; border-radius: 14px; }
.result-skeleton { height: 300px; margin-top: 12px; border-radius: 14px; }

/* 对阵选择卡（与胜负猜测页一致） */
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
  flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 4px 2px; text-align: center; border-radius: 14px; transition: background 0.16s;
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

/* 赛制切换 */
.fmt-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 12px; }
.fmt-btn {
  display: flex; flex-direction: column; align-items: center; gap: 1px; padding: 9px 4px;
  border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17);
  border: 1px solid var(--line); color: var(--muted); transition: all 0.16s;
}
.fmt-btn b { font-size: 13px; font-weight: 800; letter-spacing: 0.02em; }
.fmt-btn small { font-size: 8.5px; }
.fmt-btn.on {
  color: #141210; border-color: transparent;
  background: #e66836;
  box-shadow: none;
}
.bp-actions { margin: 12px 0 4px; }
.bp-actions .btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; }

/* 结论卡 */
.verdict-card {
  margin-top: 12px; padding: 16px 14px 12px; border-radius: 14px;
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
.vr-score { display: flex; flex-direction: column; align-items: flex-end; gap: 1px; flex: 0 0 auto; }
.vr-score b { font-size: 19px; font-weight: 850; color: var(--amber); letter-spacing: 0.02em; font-variant-numeric: tabular-nums; }
.dist-list { margin-top: 11px; display: flex; flex-direction: column; gap: 5px; }
.dist-row { display: grid; grid-template-columns: 34px 1fr 42px; align-items: center; gap: 8px; }
.dist-score { font-size: 10.5px; font-weight: 750; color: #e8c78f; font-variant-numeric: tabular-nums; }
.dist-score.win { color: #ec8c66; }
.dist-track { display: block; height: 5px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.06); }
.dist-track i { display: block; height: 100%; border-radius: 5px; background: #b03809; }
.dist-track i.alt { background: #d9ad62; }
.dist-row small { font-size: 9px; color: var(--muted); text-align: right; font-variant-numeric: tabular-nums; }
.verdict-note { margin: 11px 0 0; font-size: 9.5px; line-height: 1.6; color: #8c9eac; }

/* 选图板 */
.map-board { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
.map-tile {
  position: relative; display: flex; flex-direction: column; align-items: center; gap: 3px;
  padding: 10px 2px 8px; border-radius: 14px; text-align: center;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
}
.map-tile img { width: 30px; height: 30px; object-fit: contain; }
.map-tile b { font-size: 10px; font-weight: 750; white-space: nowrap; }
.map-tile small { font-size: 8px; color: var(--muted); white-space: nowrap; max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
.mt-step {
  position: absolute; top: 4px; left: 5px; min-width: 14px; height: 14px; padding: 0 3px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 5px; font-size: 8px; font-weight: 800; color: #aebbc5; background: rgba(255, 255, 255, 0.08);
}
.mt-tag { padding: 1px 6px; border-radius: 5px; font-size: 8px; font-weight: 700; }
.map-tile.st-ban { border-color: rgba(239, 121, 108, 0.22); }
.map-tile.st-ban .mt-tag { color: #f5afa7; background: rgba(239, 121, 108, 0.13); }
.map-tile.st-ban img { opacity: 0.45; filter: grayscale(0.5); }
.map-tile.st-pick { border-color: rgba(201, 65, 11, 0.38); background: linear-gradient(165deg, rgba(201, 65, 11, 0.13), #1d1a17); }
.map-tile.st-pick .mt-tag { color: #ec8c66; background: rgba(201, 65, 11, 0.14); }
.map-tile.st-decider { border-color: rgba(217, 173, 98, 0.42); background: linear-gradient(165deg, rgba(217, 173, 98, 0.13), #1d1a17); }
.map-tile.st-decider .mt-tag { color: #e8c78f; background: rgba(217, 173, 98, 0.15); }

/* 流程 */
.steps-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.step-row { padding: 10px 0; }
.step-row + .step-row { border-top: 1px solid rgba(255, 255, 255, 0.055); }
.step-top { display: flex; align-items: center; gap: 6px; }
.step-no {
  width: 18px; height: 18px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%; font-size: 9px; font-weight: 800; color: #aebbc5; background: rgba(255, 255, 255, 0.07);
}
.step-team { font-size: 10.5px; font-weight: 700; color: var(--text-2); white-space: nowrap; max-width: 62px; overflow: hidden; text-overflow: ellipsis; }
.step-act { flex: 0 0 auto; padding: 1px 6px; border-radius: 6px; font-size: 8.5px; font-weight: 750; }
.act-ban .step-act { color: #f5afa7; background: rgba(239, 121, 108, 0.14); }
.act-pick .step-act { color: #ec8c66; background: rgba(201, 65, 11, 0.14); }
.act-decider .step-act { color: #e8c78f; background: rgba(217, 173, 98, 0.15); }
.step-decider { width: 22px; height: 22px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; color: var(--amber); background: rgba(217, 173, 98, 0.14); }
.step-map-ic { width: 18px; height: 18px; margin-left: auto; object-fit: contain; opacity: 0.9; }
.step-map { font-size: 10.5px; font-weight: 750; white-space: nowrap; }
.step-prob { font-size: 10px; font-weight: 700; color: var(--text-2); font-variant-numeric: tabular-nums; min-width: 42px; text-align: right; }
.act-decider .step-prob { color: #e8c78f; }
.step-reason { margin: 5px 0 0 24px; font-size: 9.5px; line-height: 1.6; color: #8c9eac; }

/* 逐图胜率 */
.played-card { padding: 2px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.played-row { padding: 11px 0 10px; }
.played-row + .played-row { border-top: 1px solid rgba(255, 255, 255, 0.055); }
.pr-head { display: flex; align-items: center; gap: 8px; }
.pr-no {
  width: 18px; height: 18px; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%; font-size: 9px; font-weight: 800; color: #141210; background: var(--accent);
}
.pr-head img { width: 26px; height: 26px; flex: 0 0 auto; object-fit: contain; }
.pr-head .grow { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.pr-head b { font-size: 12px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pr-head b small { font-weight: 500; font-size: 9px; color: var(--muted); margin-left: 3px; }
.pr-role { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
.pr-pct { flex: 0 0 auto; font-size: 16px; font-weight: 850; color: #ec8c66; font-variant-numeric: tabular-nums; }
.pr-pct i { font-style: normal; font-size: 9px; opacity: 0.7; margin-left: 1px; }
.pr-bar { display: flex; height: 7px; margin-top: 8px; border-radius: 5px; overflow: hidden; background: rgba(255, 255, 255, 0.06); }
.pr-bar span { display: block; height: 100%; }
.pr-left { background: #b03809; }
.pr-right { background: #d9ad62; }
.pr-foot { display: flex; justify-content: space-between; margin-top: 4px; font-size: 8.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
.pr-stats { display: flex; justify-content: space-between; gap: 8px; margin-top: 6px; padding-top: 6px; border-top: 1px dashed rgba(255, 255, 255, 0.06); font-size: 8.5px; color: #8c9eac; }
.pr-stats span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pr-stats b { color: var(--text-2); font-weight: 700; margin-right: 2px; }

/* 全图池对比 */
.pool-card { padding: 10px 12px 6px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1d1a17); border: 1px solid var(--line); }
.pool-legend { display: flex; justify-content: space-between; font-size: 8.5px; color: var(--muted); margin-bottom: 4px; }
.pool-legend span { display: inline-flex; align-items: center; gap: 4px; }
.lg { display: inline-block; width: 10px; height: 4px; border-radius: 5px; }
.lg.left { background: #e66836; }
.lg.right { background: #e8c78f; }
.pool-row { display: grid; grid-template-columns: 58px 1fr 40px; align-items: center; gap: 8px; padding: 5px 0; }
.pool-row + .pool-row { border-top: 1px dashed rgba(255, 255, 255, 0.045); }
.pool-name { font-size: 9.5px; font-weight: 650; color: var(--text-2); white-space: nowrap; }
.pool-bars { display: flex; flex-direction: column; gap: 3px; }
.pool-line { display: flex; align-items: center; gap: 5px; }
.pool-line i { display: block; height: 4px; border-radius: 5px; }
.pool-line i.left { background: #b03809; }
.pool-line i.right { background: #e8c78f; }
.pool-line em { font-style: normal; font-size: 8px; color: var(--muted); font-variant-numeric: tabular-nums; }
.pool-tag { font-size: 8px; text-align: center; padding: 1px 0; border-radius: 6px; color: var(--muted); background: rgba(255, 255, 255, 0.05); white-space: nowrap; }
.pool-tag.st-pick { color: #ec8c66; background: rgba(201, 65, 11, 0.13); }
.pool-tag.st-decider { color: #e8c78f; background: rgba(217, 173, 98, 0.14); }
.pool-tag.st-ban { color: #f5afa7; background: rgba(239, 121, 108, 0.12); }

/* 方法说明 */
.method-card { margin-top: 16px; padding: 13px 14px; border-radius: 14px; background: rgba(255, 255, 255, 0.035); border: 1px solid var(--line); }
.method-title { display: flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 750; color: var(--text-2); margin-bottom: 6px; }
.method-card p { margin: 0 0 6px; font-size: 10px; line-height: 1.7; color: #94a4b2; }
.method-card p.method-note { color: #7c90a0; }
.method-card small { display: block; font-size: 8.5px; color: #637788; margin-top: 2px; }

/* 选队弹层 */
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
