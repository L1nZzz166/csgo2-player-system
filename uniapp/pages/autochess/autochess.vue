<script setup>
import { computed, inject, onUnmounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import AcUnit from '../../components/AcUnit.vue'
import PageHeader from '../../components/PageHeader.vue'
import {
  BOARD_SIZE, EXP_COST, MAX_LEVEL, MAX_ROUND, REFRESH_COST, ROLES, TRAIT_KEYS, TRAIT_META, UNITS_BY_ID,
  computeSynergy, createGame, deployedCount, expNeed, reduce, sellValue, simulate,
} from '../../utils/autochess'

const nav = inject('nav')
const toast = inject('toast')

const BEST_KEY = 'csgo_dust2_chess_best_v1'
const ROLE_VERB = { rifler: '射击', entry: '突破', awper: '狙杀', igl: '压制', lurker: '切入', support: '支援' }
const COST_CN = { 1: '一费', 2: '二费', 3: '三费', 4: '四费', 5: '五费' }

function loadBest() {
  try {
    const raw = localStorage.getItem(BEST_KEY)
    return raw ? JSON.parse(raw) : null
  } catch (err) {
    return null
  }
}
function saveBest(value) {
  try {
    localStorage.setItem(BEST_KEY, JSON.stringify(value))
  } catch (err) {
    // 无痕模式等场景忽略
  }
}

const state = ref(createGame())
const sel = ref(null)
const phase = ref('prep')
const battle = ref(null)
const outcome = ref(null)
const floats = ref({})
const logLine = ref('')
const lastSide = ref('p')
const speed = ref(1)
const showHelp = ref(false)
const showRestart = ref(false)
const showSyn = ref(false)
const best = ref(loadBest())
let battleTimer = 0
let floatSeq = 0

const hpPct = computed(() => Math.max(0, Math.min(100, state.value.hp)))
const deployed = computed(() => deployedCount(state.value))
const expPct = computed(() => {
  const s = state.value
  if (s.level >= MAX_LEVEL) return 100
  return Math.min(100, Math.round((s.exp / expNeed(s.level)) * 100))
})
const expText = computed(() => {
  const s = state.value
  if (s.level >= MAX_LEVEL) return '已满级'
  return `${s.exp}/${expNeed(s.level)}`
})
const streakBadge = computed(() => {
  const s = state.value.streak
  if (s >= 2) return { text: `连胜 ${s}`, cls: 'win' }
  if (s <= -2) return { text: `连败 ${-s}`, cls: 'lose' }
  return null
})

const synergy = computed(() => computeSynergy(state.value.board.filter(Boolean)))
const synChips = computed(() => synergy.value.list
  .filter((t) => t.count > 0)
  .slice()
  .sort((a, b) => Number(b.active) - Number(a.active) || b.count - a.count))
const activeTraits = computed(() => synergy.value.list.filter((t) => t.active))

const playerCells = computed(() => state.value.board.map((unit, index) => ({
  index,
  unit,
  def: unit ? UNITS_BY_ID[unit.unitId] : null,
  uid: 'p-' + index,
})))

const enemySlots = computed(() => {
  const arr = new Array(BOARD_SIZE).fill(null)
  const enemy = state.value.enemy
  if (enemy?.units) enemy.units.forEach((u) => { arr[u.slot] = u })
  return arr
})
// 敌方视角：后排在上、前排靠近中线（在下）
const enemyCells = computed(() => [4, 5, 6, 7, 0, 1, 2, 3].map((slot) => {
  const unit = enemySlots.value[slot]
  return { slot, unit, def: unit ? UNITS_BY_ID[unit.unitId] : null, uid: 'e-' + slot }
}))

const shopOffers = computed(() => state.value.shop.map((id) => (id ? UNITS_BY_ID[id] : null)))

const selUnit = computed(() => {
  const cur = sel.value
  if (!cur) return null
  return cur.zone === 'board' ? state.value.board[cur.index] : state.value.bench[cur.index]
})
const selDef = computed(() => (selUnit.value ? UNITS_BY_ID[selUnit.value.unitId] : null))
const selSell = computed(() => (selUnit.value ? sellValue(selUnit.value) : 0))

const actionHint = computed(() => {
  if (phase.value !== 'prep') return ''
  if (!deployed.value && !sel.value) return '先在招募台招人，放入备战席'
  if (sel.value && selDef.value) {
    return sel.value.zone === 'bench'
      ? `已选 ${selDef.value.alias}：点棋盘空位上场，或点另一个备战位换位`
      : `已选 ${selDef.value.alias}：点棋盘格移动/换位，或点备战席收回`
  }
  return '点棋子选中，再点棋盘格上场或换位'
})

const aliveP = computed(() => playerCells.value.filter((c) => c.unit && !deadOf(c.uid)).length)
const aliveE = computed(() => enemyCells.value.filter((c) => c.unit && !deadOf(c.uid)).length)

function deadOf(uid) {
  return battle.value ? !!battle.value.dead[uid] : false
}
function hpOf(uid) {
  return battle.value ? battle.value.hp[uid] : null
}
function maxHpOf(uid) {
  return battle.value ? battle.value.maxHp[uid] : 0
}
function shieldOf(uid) {
  return battle.value ? battle.value.sh[uid] : 0
}
function floatOf(uid) {
  return floats.value[uid] || null
}
function isSel(zone, index) {
  return !!sel.value && sel.value.zone === zone && sel.value.index === index
}

function pushToast(text) {
  if (text) toast(text)
}

function addFloat(uid, text, cls) {
  floatSeq += 1
  const key = floatSeq
  floats.value = { ...floats.value, [uid]: { text, cls, key } }
  setTimeout(() => {
    const cur = floats.value[uid]
    if (cur && cur.key === key) {
      const next = { ...floats.value }
      delete next[uid]
      floats.value = next
    }
  }, 720)
}

// ---------- 备战操作 ----------
function doBuy(i) {
  if (phase.value !== 'prep') return
  const res = reduce(state.value, { type: 'buy', index: i })
  if (!res.ok) { pushToast(res.toast); return }
  state.value = res.state
  if (res.addedUid) {
    const slot = state.value.bench.findIndex((u) => u && u.uid === res.addedUid)
    sel.value = slot >= 0 ? { zone: 'bench', index: slot } : null
  } else if (sel.value && !selUnit.value) {
    sel.value = null
  }
  pushToast(res.toast)
}

function doRefresh() {
  if (phase.value !== 'prep') return
  const res = reduce(state.value, { type: 'refresh' })
  if (!res.ok) { pushToast(res.toast); return }
  state.value = res.state
  pushToast(res.toast)
}

function doBuyExp() {
  if (phase.value !== 'prep') return
  const res = reduce(state.value, { type: 'buyExp' })
  if (!res.ok) { pushToast(res.toast); return }
  state.value = res.state
  pushToast(res.toast)
}

function doMove(from, to) {
  const res = reduce(state.value, { type: 'move', from, to })
  if (!res.ok) { pushToast(res.toast); return }
  state.value = res.state
  sel.value = to
}

function tapCell(i) {
  if (phase.value !== 'prep') return
  const cur = sel.value
  if (!cur) {
    if (state.value.board[i]) sel.value = { zone: 'board', index: i }
    return
  }
  if (cur.zone === 'board' && cur.index === i) { sel.value = null; return }
  doMove(cur, { zone: 'board', index: i })
}

function tapBench(i) {
  if (phase.value !== 'prep') return
  const cur = sel.value
  const unit = state.value.bench[i]
  if (!cur) {
    if (unit) sel.value = { zone: 'bench', index: i }
    return
  }
  if (cur.zone === 'bench' && cur.index === i) { sel.value = null; return }
  doMove(cur, { zone: 'bench', index: i })
}

function toggleDeploy() {
  const cur = sel.value
  if (!cur || !selUnit.value) return
  if (cur.zone === 'bench') {
    if (deployedCount(state.value) >= state.value.level) {
      pushToast(`人口已满（${state.value.level}），先升人口或下场一人`)
      return
    }
    const slot = state.value.board.findIndex((u) => !u)
    if (slot < 0) { pushToast('棋盘已经站满了'); return }
    doMove(cur, { zone: 'board', index: slot })
  } else {
    const slot = state.value.bench.findIndex((u) => !u)
    if (slot < 0) { pushToast('备战席已满'); return }
    doMove(cur, { zone: 'bench', index: slot })
  }
}

function doSell() {
  const cur = sel.value
  if (!cur || !selUnit.value) return
  const res = reduce(state.value, { type: 'sell', zone: cur.zone, index: cur.index })
  if (!res.ok) { pushToast(res.toast); return }
  state.value = res.state
  sel.value = null
  pushToast(res.toast)
}

// ---------- 战斗 ----------
function buildBattle(sim) {
  const hp = {}
  const maxHp = {}
  const sh = {}
  const dead = {}
  sim.units.forEach((u) => {
    hp[u.uid] = u.maxHp
    maxHp[u.uid] = u.maxHp
    sh[u.uid] = u.startShield || 0
  })
  return { events: sim.events, idx: -1, hp, maxHp, sh, dead, summary: sim, done: false }
}

function startBattle() {
  if (phase.value !== 'prep') return
  if (!deployed.value) { pushToast('先上场至少 1 名探员再开战'); return }
  clearTimeout(battleTimer)
  const sim = simulate(state.value.board, state.value.enemy.units, state.value.seed + state.value.round * 131, { round: state.value.round })
  battle.value = buildBattle(sim)
  floats.value = {}
  logLine.value = ''
  lastSide.value = 'p'
  sel.value = null
  showSyn.value = false
  phase.value = 'battle'

  const delay = () => (speed.value >= 4 ? 70 : 240)
  const step = () => {
    const b = battle.value
    if (!b || b.done) return
    if (b.idx + 1 >= b.events.length) { finishBattle(); return }
    b.idx += 1
    applyEvent(b.events[b.idx])
    battleTimer = setTimeout(step, delay())
  }
  battleTimer = setTimeout(step, 380)
}

function applyEvent(ev) {
  const b = battle.value
  if (!b) return
  b.hp[ev.to] = ev.toHp
  b.sh[ev.to] = ev.toShield
  if (ev.killed) b.dead[ev.to] = true
  addFloat(ev.to, `-${ev.dmg}`, ev.crit ? 'crit' : 'hit')
  let text = `${ev.fromName} ${ROLE_VERB[ev.fromRole] || '攻击'} ${ev.toName} -${ev.dmg}${ev.crit ? ' 暴击' : ''}`
  if (ev.splash) {
    b.hp[ev.splash.to] = ev.splash.toHp
    b.sh[ev.splash.to] = ev.splash.toShield
    if (ev.splash.killed) b.dead[ev.splash.to] = true
    addFloat(ev.splash.to, `-${ev.splash.dmg}`, 'splash')
    text += ` · 溅射 ${ev.splash.dmg}`
  }
  if (ev.heal) {
    b.hp[ev.heal.to] = ev.heal.toHp
    addFloat(ev.heal.to, `+${ev.heal.amount}`, 'heal')
    text += ` · 治疗 +${ev.heal.amount}`
  }
  if (ev.killed) text += ' · 击倒'
  logLine.value = text
  lastSide.value = ev.from.startsWith('p') ? 'p' : 'e'
}

function finishBattle() {
  const b = battle.value
  if (!b || b.done) return
  clearTimeout(battleTimer)
  b.done = true
  b.summary.units.forEach((u) => {
    b.hp[u.uid] = u.alive ? u.hp : 0
    b.sh[u.uid] = u.alive ? u.shield : 0
    if (!u.alive) b.dead[u.uid] = true
  })
  const res = reduce(state.value, { type: 'finish', summary: b.summary })
  state.value = res.state
  outcome.value = res.outcome
  phase.value = 'overlay'
  const out = res.outcome
  if (out.phase === 'victory' || out.phase === 'defeat') {
    const prev = best.value
    const record = {
      phase: out.phase,
      round: out.round,
      wins: state.value.wins,
      losses: state.value.losses,
      maxStreak: state.value.maxStreak,
      kills: state.value.totalKills,
      dealt: state.value.totalDealt,
    }
    const better = !prev
      || (out.phase === 'victory' && prev.phase !== 'victory')
      || (out.phase === prev.phase && out.round > prev.round)
      || (out.phase === 'victory' && prev.phase === 'victory' && record.dealt > (prev.dealt || 0))
    if (better) {
      best.value = record
      saveBest(record)
    }
  }
  pushToast(res.outcome.win ? '本回合拿下！' : `本回合失利，生命 -${res.outcome.damage}`)
}

function skipBattle() {
  const b = battle.value
  if (!b || b.done) return
  clearTimeout(battleTimer)
  finishBattle()
}

function closeResult() {
  const out = outcome.value
  if (!out) return
  if (out.phase === 'victory' || out.phase === 'defeat') return
  phase.value = 'prep'
  battle.value = null
  outcome.value = null
  logLine.value = ''
  floats.value = {}
}

function restart() {
  clearTimeout(battleTimer)
  showRestart.value = false
  showHelp.value = false
  state.value = createGame()
  sel.value = null
  phase.value = 'prep'
  battle.value = null
  outcome.value = null
  floats.value = {}
  logLine.value = ''
  showSyn.value = false
  speed.value = 1
  pushToast('新的一局开始')
}

function askRestart() {
  if (phase.value === 'overlay' && outcome.value && (outcome.value.phase === 'victory' || outcome.value.phase === 'defeat')) {
    restart()
    return
  }
  showRestart.value = true
}

function goHome() {
  nav('/pages/index/index')
}

const traitHelp = TRAIT_KEYS.map((key) => ({
  key,
  label: TRAIT_META[key].label,
  kind: TRAIT_META[key].kind,
  tiers: TRAIT_META[key].tiers,
}))
const roleHelp = Object.keys(ROLES).map((key) => ({ key, label: ROLES[key].label, desc: ROLES[key].desc }))

onUnmounted(() => {
  clearTimeout(battleTimer)
})
</script>

<template>
  <view class="page ac-page" :class="{ 'is-prep': phase === 'prep' }">
    <PageHeader title="炙热沙城自走棋" :subtitle="`第 ${state.round}/${MAX_ROUND} 关 · 撑过 15 关拿下沙城`">
      <template #right>
        <button class="icon-btn" type="button" aria-label="玩法说明" @click="showHelp = true">
          <AppIcon name="info" :size="18" />
        </button>
        <button class="icon-btn" type="button" aria-label="重新开始" @click="askRestart">
          <AppIcon name="refresh" :size="17" />
        </button>
      </template>
    </PageHeader>

    <!-- 状态栏 -->
    <view class="ac-hud">
      <div class="hud-row">
        <div class="hud-hp">
          <div class="hud-hp-top">
            <span class="hud-k">生命</span>
            <b class="hud-v">{{ state.hp }}</b>
          </div>
          <div class="hud-bar hp-bar"><i :style="{ width: hpPct + '%' }" :class="{ low: state.hp <= 30 }"></i></div>
        </div>
        <div class="hud-stat">
          <span class="hud-k">关卡</span>
          <b class="hud-v">{{ state.round }}<small>/{{ MAX_ROUND }}</small></b>
        </div>
        <div class="hud-stat gold">
          <span class="hud-k">金币</span>
          <b class="hud-v">{{ state.gold }}</b>
        </div>
        <div class="hud-stat">
          <span class="hud-k">人口</span>
          <b class="hud-v">{{ deployed }}<small>/{{ state.level }}</small></b>
        </div>
      </div>
      <div class="hud-row sub">
        <div class="hud-level">
          <span class="lvl-badge">Lv.{{ state.level }}</span>
          <div class="hud-bar exp-bar"><i :style="{ width: expPct + '%' }"></i></div>
          <span class="exp-text">{{ expText }}</span>
        </div>
        <span v-if="streakBadge" class="streak-chip" :class="streakBadge.cls">
          <AppIcon :name="streakBadge.cls === 'win' ? 'fire' : 'bolt'" :size="11" />{{ streakBadge.text }}
        </span>
        <span v-if="phase !== 'prep'" class="alive-chip">我方 {{ aliveP }} · 敌方 {{ aliveE }}</span>
      </div>
    </view>

    <!-- 羁绊 -->
    <view class="syn-wrap">
      <button class="syn-strip" type="button" @click="showSyn = !showSyn">
        <span v-if="!synChips.length" class="syn-empty">上场棋子后自动激活职业 / 阵营羁绊</span>
        <span v-for="t in synChips" :key="t.key" class="syn-chip" :class="{ on: t.active }">
          <AppIcon :name="t.icon" :size="10" />{{ t.label }}<b>{{ t.count }}</b><i v-if="t.next">/{{ t.next.need }}</i>
        </span>
        <span class="syn-toggle"><AppIcon :name="showSyn ? 'chevron-down' : 'chevron-right'" :size="12" /></span>
      </button>
      <view v-if="showSyn" class="syn-panel">
        <div v-for="item in traitHelp" :key="item.key" class="syn-line" :class="{ on: activeTraits.some((t) => t.key === item.key) }">
          <b>{{ item.label }}</b>
          <span><template v-for="(tier, i) in item.tiers" :key="i">{{ i ? '；' : '' }}{{ tier.need }} 人：{{ tier.text }}</template></span>
        </div>
      </view>
    </view>

    <!-- 敌方棋盘 -->
    <view class="side-head enemy">
      <span class="side-name"><i class="side-dot"></i>第 {{ state.round }} 关对手 · {{ state.enemy.name }}</span>
      <span class="side-meta">{{ state.enemy.units.length }} 人 · 战力 {{ state.enemy.power }}</span>
    </view>
    <div class="ac-board enemy-board">
      <div
        v-for="cell in enemyCells"
        :key="cell.uid"
        class="ac-cell e"
        :class="{ occupied: !!cell.unit }"
      >
        <template v-if="cell.unit">
          <div class="cell-card">
            <div class="cell-avatar">
              <AcUnit
                :def="cell.def"
                :star="cell.unit.star"
                :hp="hpOf(cell.uid)"
                :max-hp="maxHpOf(cell.uid)"
                :shield="shieldOf(cell.uid)"
                :dead="deadOf(cell.uid)"
              />
            </div>
            <div class="cell-meta">
              <b class="cell-name">{{ cell.def.alias }}</b>
              <small class="cell-sub">{{ cell.def.faction }} · {{ ROLES[cell.def.role].label }}</small>
            </div>
          </div>
          <span v-if="floatOf(cell.uid)" :key="floatOf(cell.uid).key" class="ac-float" :class="floatOf(cell.uid).cls">
            {{ floatOf(cell.uid).text }}
          </span>
        </template>
      </div>
    </div>

    <!-- 玩家棋盘 -->
    <view class="side-head player">
      <span class="side-name"><i class="side-dot"></i>我方阵地</span>
      <span class="side-meta">上排前排 · 下排后排 · 最多 {{ state.level }} 人</span>
    </view>
    <div class="ac-board player-board">
      <div
        v-for="cell in playerCells"
        :key="cell.uid"
        class="ac-cell p"
        :class="{ occupied: !!cell.unit, sel: isSel('board', cell.index) }"
        @click="tapCell(cell.index)"
      >
        <template v-if="cell.unit">
          <div class="cell-card">
            <div class="cell-avatar">
              <AcUnit
                :def="cell.def"
                :star="cell.unit.star"
                :hp="hpOf(cell.uid)"
                :max-hp="maxHpOf(cell.uid)"
                :shield="shieldOf(cell.uid)"
                :dead="deadOf(cell.uid)"
                :selected="isSel('board', cell.index)"
              />
            </div>
            <div class="cell-meta">
              <b class="cell-name">{{ cell.def.alias }}</b>
              <small class="cell-sub">{{ cell.def.faction }} · {{ ROLES[cell.def.role].label }}</small>
            </div>
          </div>
          <span v-if="floatOf(cell.uid)" :key="floatOf(cell.uid).key" class="ac-float" :class="floatOf(cell.uid).cls">
            {{ floatOf(cell.uid).text }}
          </span>
        </template>
        <span v-else class="cell-plus">+</span>
      </div>
    </div>

    <!-- 开战 / 战斗播报 -->
    <view class="ac-action">
      <template v-if="phase === 'prep'">
        <div class="ac-hint">
          <AppIcon name="info" :size="12" />
          <span>{{ actionHint }}</span>
        </div>
        <button class="ac-fight" type="button" :class="{ ready: deployed > 0 }" @click="startBattle">
          <AppIcon name="play-fill" :size="15" /> 开战 · 第 {{ state.round }} 关
        </button>
      </template>
      <template v-else>
        <div class="ac-ticker" :class="lastSide">
          <i class="tk-dot"></i>
          <span class="tk-text">{{ logLine || '双方列队，准备交火…' }}</span>
        </div>
        <div v-if="phase === 'battle'" class="ac-battle-btns">
          <button class="mini-btn" type="button" @click="speed = speed === 1 ? 4 : 1">
            <AppIcon name="bolt" :size="12" /> 速度 ×{{ speed }}
          </button>
          <button class="mini-btn" type="button" @click="skipBattle">
            <AppIcon name="play-fill" :size="11" /> 跳过结算
          </button>
        </div>
      </template>
    </view>

    <!-- 备战席 -->
    <view class="bench-wrap">
      <div class="bench-head">
        <span>备战席</span>
        <span class="bench-hint">{{ selDef ? '点棋盘格上场 / 点空位换位' : '点棋子选中' }}</span>
      </div>
      <div class="bench-grid">
        <div
          v-for="(unit, i) in state.bench"
          :key="i"
          class="bench-cell"
          :class="{ occupied: !!unit, sel: isSel('bench', i) }"
          @click="tapBench(i)"
        >
          <template v-if="unit">
            <AcUnit
              :def="UNITS_BY_ID[unit.unitId]"
              :star="unit.star"
              :selected="isSel('bench', i)"
              compact
            />
          </template>
          <span v-else class="bench-plus"></span>
        </div>
      </div>
    </view>

    <!-- 选中操作条 -->
    <view v-if="selDef" class="sel-bar">
      <div class="sel-avatar">
        <AcUnit :def="selDef" :star="selUnit.star" compact />
      </div>
      <div class="sel-info">
        <b>{{ selDef.alias }} <i>{{ '★'.repeat(selUnit.star) }}</i></b>
        <small>{{ COST_CN[selDef.cost] }} · {{ selDef.faction }} · {{ ROLES[selDef.role].label }}</small>
      </div>
      <button class="sel-btn" type="button" @click="toggleDeploy">
        {{ sel.zone === 'bench' ? '上场' : '下场' }}
      </button>
      <button class="sel-btn danger" type="button" @click="doSell">出售 +{{ selSell }}</button>
      <button class="sel-btn ghost" type="button" aria-label="取消选中" @click="sel = null">
        <AppIcon name="close" :size="14" />
      </button>
    </view>

    <!-- 招募台 -->
    <view class="shop-wrap" v-if="phase === 'prep'">
      <div class="shop-head">
        <div class="shop-title">
          <b>招募台</b>
          <small>当前等级 {{ state.level }} 的出货概率</small>
        </div>
        <div class="shop-actions">
          <button class="mini-btn" type="button" @click="doRefresh">
            <AppIcon name="refresh" :size="12" /> 刷新 {{ REFRESH_COST }}
          </button>
          <button class="mini-btn" type="button" @click="doBuyExp">
            <AppIcon name="star" :size="12" /> 经验 {{ EXP_COST }}
          </button>
        </div>
      </div>
      <div class="shop-row">
        <button
          v-for="(offer, i) in shopOffers"
          :key="i"
          class="shop-card"
          :class="offer ? `c${offer.cost}` : 'sold'"
          type="button"
          :disabled="!offer"
          @click="doBuy(i)"
        >
          <template v-if="offer">
            <div class="sc-avatar">
              <AcUnit :def="offer" :star="1" show-cost />
            </div>
            <b class="sc-name">{{ offer.alias }}</b>
            <small class="sc-role">{{ ROLES[offer.role].label }}</small>
            <span class="sc-price"><i>{{ offer.cost }}</i> 金</span>
          </template>
          <span v-else class="sc-sold">已招募</span>
        </button>
      </div>
    </view>

    <!-- 玩法说明 -->
    <view v-if="showHelp" class="ac-mask" @click.self="showHelp = false">
      <view class="ac-sheet">
        <div class="sheet-head">
          <b>怎么下这盘棋</b>
          <button class="icon-btn" type="button" aria-label="关闭说明" @click="showHelp = false">
            <AppIcon name="close" :size="16" />
          </button>
        </div>
        <div class="sheet-body">
          <h4>目标</h4>
          <p>带着你的探员阵容撑过 15 关（最后两关是「半决赛对手」和「沙城之王」）。生命 100，每输一阵按对方存活棋子的星级扣血，归零即出局。</p>
          <h4>每回合做什么</h4>
          <p>① 在招募台点卡片买人（进备战席）；② 点备战席棋子选中，再点棋盘格上场，最多上 {{ state.level }} 人，点已有棋子的格子可换位；③ 摆好后点「开战」自动打完。棋盘上排是前排：突破手、步枪手、指挥适合顶前面；下排是后排：狙击手、自由人、辅助放后面。</p>
          <h4>经济</h4>
          <p>每回合结算：基础 5 金 + 利息（每存 10 金 +1，最多 +5）+ 连胜 / 连败奖励（2 连 +1、3 连 +2、5 连 +3）。刷新招募台 2 金；买经验 5 金 +4 经验，升一级人口 +1（最高 8 级）。出售按投入金币全额返还（2★ 返 3 倍、3★ 返 9 倍）。</p>
          <h4>升星</h4>
          <p>拥有 3 个同名同星探员会自动合成高一星（3★ 上限）。2★ 生命与攻击 ×1.85，3★ ×3.4。</p>
          <h4>羁绊（上阵同名只计一次）</h4>
          <div v-for="item in traitHelp" :key="item.key" class="help-trait">
            <b>{{ item.label }}</b>
            <span><template v-for="(tier, i) in item.tiers" :key="i">{{ i ? '；' : '' }}{{ tier.need }} 人：{{ tier.text }}</template></span>
          </div>
          <h4>职业定位</h4>
          <div v-for="item in roleHelp" :key="item.key" class="help-trait">
            <b>{{ item.label }}</b><span>{{ item.desc }}</span>
          </div>
          <p class="help-note">战斗为全自动：步枪手 / 突破手 / 自由人 / 辅助每 2 回合出手一次，狙击手与指挥每 3 回合一次；狙击手优先点当前血量最低的敌人并可能暴击，突破手攻击会溅射同排，自由人优先切后排，辅助每次出手顺便治疗最残血的队友。</p>
        </div>
      </view>
    </view>

    <!-- 重新开始确认 -->
    <view v-if="showRestart" class="ac-mask" @click.self="showRestart = false">
      <view class="ac-confirm">
        <b>重新开始这一局？</b>
        <p>当前第 {{ state.round }} 关、生命 {{ state.hp }}，重开后进度清空。</p>
        <div class="rs-actions">
          <button class="ac-btn primary" type="button" @click="restart">重新开始</button>
          <button class="ac-btn ghost" type="button" @click="showRestart = false">继续这局</button>
        </div>
      </view>
    </view>

    <!-- 回合 / 终局结算 -->
    <view v-if="phase === 'overlay' && outcome" class="ac-mask">
      <view class="ac-result" :class="[outcome.win ? 'win' : 'lose', outcome.phase || 'playing']">
        <template v-if="outcome.phase === 'victory' || outcome.phase === 'defeat'">
          <div class="rs-kicker">{{ outcome.phase === 'victory' ? '15 关全部通过' : `止步第 ${outcome.round} 关` }}</div>
          <h2 class="rs-title">{{ outcome.phase === 'victory' ? '拿下沙城' : '倒在沙城' }}</h2>
          <p class="rs-sub">
            {{ outcome.phase === 'victory' ? '你带着这套阵容撑过了全部 15 关，炙热沙城归你了。' : '生命归零。换个羁绊思路、早点升星，再来一把。' }}
          </p>
          <div class="rs-grid">
            <div><span>回合战绩</span><b>{{ state.wins }} 胜 {{ state.losses }} 负</b></div>
            <div><span>最高连胜</span><b>{{ state.maxStreak }}</b></div>
            <div><span>累计击倒</span><b>{{ state.totalKills }}</b></div>
            <div><span>累计伤害</span><b>{{ state.totalDealt }}</b></div>
          </div>
          <p v-if="best" class="rs-best">
            历史最佳：第 {{ best.round }} 关{{ best.phase === 'victory' ? ' · 已通关' : '' }}
          </p>
          <div class="rs-actions">
            <button class="ac-btn primary" type="button" @click="restart">再来一局</button>
            <button class="ac-btn ghost" type="button" @click="goHome">回到首页</button>
          </div>
        </template>
        <template v-else>
          <div class="rs-kicker">第 {{ outcome.round }} 关 · {{ outcome.win ? '回合胜利' : '回合失利' }}</div>
          <h2 class="rs-title">{{ outcome.win ? '拿下这一关' : '这关没打过' }}</h2>
          <div class="rs-grid">
            <div><span>剩余生命</span><b :class="{ danger: outcome.hp <= 30 }">{{ outcome.hp }} / 100</b></div>
            <div><span>本回合扣血</span><b :class="{ danger: !outcome.win }">{{ outcome.win ? '0' : '-' + outcome.damage }}</b></div>
            <div><span>击倒敌方</span><b>{{ outcome.kills }}</b></div>
            <div><span>造成伤害</span><b>{{ outcome.dealt }}</b></div>
          </div>
          <div class="rs-econ">
            <span class="rs-income">收入 +{{ outcome.income }} 金</span>
            <span>基础 5</span>
            <span>利息 +{{ outcome.interest }}</span>
            <span>连胜/连败 +{{ outcome.streakGold }}</span>
            <span v-if="outcome.expGain">经验 +{{ outcome.expGain }}</span>
          </div>
          <p v-if="outcome.levelUp" class="rs-level">
            <AppIcon name="star" :size="12" /> 升到 {{ outcome.level }} 级，人口上限 +1
          </p>
          <p class="rs-next">下一关：{{ state.enemy.name }}（{{ state.enemy.units.length }} 人 · 战力 {{ state.enemy.power }}）</p>
          <button class="ac-btn primary block" type="button" @click="closeResult">进入第 {{ outcome.nextRound }} 关</button>
        </template>
      </view>
    </view>
  </view>
</template>

<style scoped>
.ac-page { padding-bottom: 22px; }

/* ---------- HUD ---------- */
.ac-hud {
  margin-top: 8px;
  padding: 10px 11px 9px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.hud-row { display: flex; align-items: stretch; gap: 8px; }
.hud-row.sub { align-items: center; gap: 8px; }
.hud-hp { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; justify-content: center; }
.hud-hp-top { display: flex; align-items: baseline; justify-content: space-between; }
.hud-k { font-size: 9px; color: var(--faint); letter-spacing: 0.04em; }
.hud-v { font-family: var(--font-num); font-size: 19px; font-weight: 800; line-height: 1; color: var(--text); }
.hud-v small { font-size: 10px; font-weight: 600; color: var(--muted); margin-left: 1px; }
.hud-stat {
  flex: 0 0 auto;
  min-width: 52px;
  padding: 5px 8px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 3px;
  align-items: flex-start;
}
.hud-stat.gold .hud-v { color: var(--amber); }
.hud-stat .hud-v { font-size: 16px; }
.hud-bar { height: 5px; border-radius: 3px; background: rgba(255, 255, 255, 0.08); overflow: hidden; }
.hud-bar i { display: block; height: 100%; border-radius: 3px; transition: width 0.3s ease; }
.hp-bar i { background: var(--green); }
.hp-bar i.low { background: var(--red); }
.exp-bar { flex: 1; height: 4px; }
.exp-bar i { background: var(--accent-2); }
.hud-level { flex: 1; display: flex; align-items: center; gap: 6px; min-width: 0; }
.lvl-badge {
  flex: 0 0 auto;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid rgba(143, 169, 189, 0.45);
  color: var(--accent-2);
  font-family: var(--font-num);
  font-size: 10px;
  font-weight: 700;
}
.exp-text { font-family: var(--font-num); font-size: 9px; color: var(--faint); flex: 0 0 auto; }
.streak-chip {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 9.5px;
  font-weight: 750;
}
.streak-chip.win { color: var(--accent); background: rgba(255, 90, 31, 0.13); }
.streak-chip.lose { color: var(--accent-2); background: rgba(143, 169, 189, 0.13); }
.alive-chip { flex: 0 0 auto; font-size: 9.5px; color: var(--muted); font-family: var(--font-num); }

/* ---------- 羁绊 ---------- */
.syn-wrap { margin-top: 8px; }
.syn-strip {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 6px 8px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.02);
  overflow-x: auto;
  text-align: left;
}
.syn-empty { font-size: 9.5px; color: var(--faint); flex: 1; white-space: nowrap; }
.syn-chip {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px 6px;
  border-radius: 5px;
  border: 1px solid var(--line);
  color: var(--muted);
  font-size: 9.5px;
  font-weight: 650;
  white-space: nowrap;
}
.syn-chip b { font-family: var(--font-num); font-size: 10.5px; font-weight: 800; color: var(--text-2); }
.syn-chip i { font-style: normal; font-size: 8.5px; color: var(--faint); }
.syn-chip.on { border-color: rgba(219, 162, 63, 0.5); background: rgba(219, 162, 63, 0.1); color: var(--amber); }
.syn-chip.on b { color: var(--amber); }
.syn-chip.on i { color: rgba(219, 162, 63, 0.65); }
.syn-toggle { margin-left: auto; flex: 0 0 auto; color: var(--faint); display: inline-flex; }
.syn-panel {
  margin-top: 6px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--panel);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.syn-line { display: flex; gap: 8px; font-size: 9.5px; line-height: 1.45; color: var(--faint); }
.syn-line b { flex: 0 0 52px; color: var(--muted); font-weight: 700; }
.syn-line.on { color: var(--text-2); }
.syn-line.on b { color: var(--amber); }

/* ---------- 棋盘 ---------- */
.side-head { display: flex; align-items: center; justify-content: space-between; margin: 10px 1px 5px; }
.side-name { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 750; color: var(--text-2); }
.side-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--red); display: inline-block; }
.side-head.player .side-dot { background: var(--accent); }
.side-meta { font-size: 9px; color: var(--faint); font-family: var(--font-num); letter-spacing: 0.02em; }
.ac-board { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; }
.ac-cell {
  position: relative;
  height: 56px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.022);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: visible;
}
.ac-cell.e.occupied { border-color: rgba(229, 72, 77, 0.22); background: rgba(229, 72, 77, 0.05); }
.ac-cell.p { cursor: pointer; transition: border-color 0.15s ease, transform 0.12s ease, background 0.15s ease; }
.ac-cell.p.occupied { border-color: var(--line-strong); background: rgba(255, 255, 255, 0.035); }
.is-prep .ac-cell.p:active { transform: scale(0.97); }
.ac-cell.p.sel { border-color: var(--amber); background: rgba(219, 162, 63, 0.1); }
.cell-plus { font-family: var(--font-num); font-size: 16px; color: var(--faint); opacity: 0.7; }
.cell-card { display: flex; align-items: center; gap: 5px; width: 100%; height: 100%; padding: 4px 5px; min-width: 0; }
.cell-avatar { width: 38px; height: 38px; flex: 0 0 auto; }
.cell-meta { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.cell-name { font-size: 10px; font-weight: 750; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 1.2; }
.cell-sub { font-size: 8px; color: var(--faint); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 1.2; }

.ac-float {
  position: absolute;
  left: 50%;
  top: -4px;
  transform: translateX(-50%);
  font-family: var(--font-num);
  font-size: 12.5px;
  font-weight: 900;
  pointer-events: none;
  z-index: 6;
  white-space: nowrap;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.95);
  animation: ac-float-up 0.72s ease-out forwards;
}
.ac-float.hit { color: #ffd9c7; }
.ac-float.crit { color: var(--amber); font-size: 15px; }
.ac-float.splash { color: #ff9b78; font-size: 11px; }
.ac-float.heal { color: #8fe3ad; }
@keyframes ac-float-up {
  0% { opacity: 0; transform: translate(-50%, 6px) scale(0.9); }
  25% { opacity: 1; transform: translate(-50%, -2px) scale(1.04); }
  100% { opacity: 0; transform: translate(-50%, -22px) scale(1); }
}

/* ---------- 开战 / 播报 ---------- */
.ac-action { margin-top: 9px; display: flex; flex-direction: column; gap: 7px; }
.ac-hint { display: flex; align-items: center; gap: 5px; font-size: 9.5px; color: var(--muted); padding: 0 2px; min-height: 14px; }
.ac-fight {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 42px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.04);
  color: var(--muted);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.04em;
  transition: transform 0.14s ease, background 0.16s ease, color 0.16s ease;
}
.ac-fight.ready { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.ac-fight:active { transform: translateY(1px); }
.ac-ticker {
  display: flex;
  align-items: center;
  gap: 7px;
  min-height: 38px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent-2);
  background: rgba(255, 255, 255, 0.03);
}
.ac-ticker.p { border-left-color: var(--accent); }
.tk-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); flex: 0 0 auto; }
.ac-ticker.e .tk-dot { background: var(--red); }
.tk-text { font-size: 11px; font-weight: 650; color: var(--text-2); line-height: 1.35; }
.ac-battle-btns { display: flex; gap: 8px; }

/* ---------- 按钮 ---------- */
.mini-btn {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 30px;
  padding: 0 9px;
  border-radius: 7px;
  border: 1px solid var(--line-strong);
  background: rgba(255, 255, 255, 0.03);
  color: var(--text-2);
  font-size: 10.5px;
  font-weight: 700;
  white-space: nowrap;
  transition: transform 0.12s ease, border-color 0.15s ease, color 0.15s ease;
}
.mini-btn:active { transform: translateY(1px); border-color: rgba(255, 90, 31, 0.45); color: var(--text); }

/* ---------- 备战席 ---------- */
.bench-wrap { margin-top: 9px; }
.bench-head { display: flex; align-items: center; justify-content: space-between; margin: 0 1px 5px; font-size: 11px; font-weight: 750; color: var(--text-2); }
.bench-hint { font-size: 9px; font-weight: 500; color: var(--faint); }
.bench-grid { display: grid; grid-template-columns: repeat(8, 1fr); gap: 5px; }
.bench-cell {
  position: relative;
  aspect-ratio: 1 / 1;
  min-height: 38px;
  border-radius: 8px;
  border: 1px dashed var(--line-strong);
  background: rgba(255, 255, 255, 0.02);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: transform 0.12s ease, border-color 0.15s ease;
}
.bench-cell.occupied { border-style: solid; border-color: var(--line); }
.bench-cell.sel { border-color: var(--amber); }
.is-prep .bench-cell:active { transform: scale(0.95); }
.bench-plus { width: 4px; height: 4px; border-radius: 50%; background: var(--faint); opacity: 0.55; }

/* ---------- 选中条 ---------- */
.sel-bar {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 8px;
  border-radius: 10px;
  background: linear-gradient(120deg, rgba(219, 162, 63, 0.12), rgba(255, 255, 255, 0.03) 60%);
  border: 1px solid rgba(219, 162, 63, 0.34);
}
.sel-avatar { width: 34px; height: 34px; flex: 0 0 auto; }
.sel-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.sel-info b { font-size: 11.5px; font-weight: 800; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sel-info b i { font-style: normal; color: var(--amber); font-size: 9.5px; }
.sel-info small { font-size: 9px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sel-btn {
  flex: 0 0 auto;
  height: 30px;
  padding: 0 9px;
  border-radius: 7px;
  border: 1px solid var(--line-strong);
  background: rgba(255, 255, 255, 0.04);
  color: var(--text);
  font-size: 10.5px;
  font-weight: 750;
  white-space: nowrap;
  transition: transform 0.12s ease;
}
.sel-btn:active { transform: translateY(1px); }
.sel-btn.danger { border-color: rgba(229, 72, 77, 0.5); color: #ff9d94; background: rgba(229, 72, 77, 0.1); }
.sel-btn.ghost { padding: 0 7px; color: var(--muted); }

/* ---------- 招募台 ---------- */
.shop-wrap {
  margin-top: 10px;
  padding: 9px 9px 10px;
  border-radius: var(--radius);
  background: var(--panel);
  border: 1px solid var(--line);
}
.shop-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
.shop-title { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.shop-title b { font-size: 12px; font-weight: 800; color: var(--text); letter-spacing: 0.03em; }
.shop-title small { font-size: 8.5px; color: var(--faint); }
.shop-actions { display: flex; gap: 6px; flex: 0 0 auto; }
.shop-actions .mini-btn { flex: 0 0 auto; height: 28px; font-size: 10px; padding: 0 8px; }
.shop-row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; }
.shop-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 5px 4px 6px;
  border-radius: 9px;
  border: 1px solid var(--line);
  border-bottom-width: 2px;
  background: #1b1918;
  text-align: center;
  transition: transform 0.12s ease, border-color 0.15s ease, background 0.15s ease;
}
.shop-card:active { transform: translateY(1px) scale(0.98); background: #221e1b; }
.shop-card.c1 { border-bottom-color: #8d887c; }
.shop-card.c2 { border-bottom-color: #62a67c; }
.shop-card.c3 { border-bottom-color: #5b93b8; }
.shop-card.c4 { border-bottom-color: #a17cc4; }
.shop-card.c5 { border-bottom-color: var(--amber); }
.shop-card.sold { align-items: center; justify-content: center; min-height: 104px; background: rgba(255, 255, 255, 0.015); border-style: dashed; border-bottom-width: 1px; opacity: 0.6; }
.sc-sold { font-size: 9px; color: var(--faint); }
.sc-avatar { width: 100%; aspect-ratio: 1 / 0.82; border-radius: 7px; overflow: hidden; }
.sc-name { font-size: 9.5px; font-weight: 750; color: var(--text); line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.sc-role { font-size: 8px; color: var(--muted); line-height: 1.1; }
.sc-price { display: inline-flex; align-items: baseline; gap: 1px; font-size: 8px; color: var(--faint); }
.sc-price i { font-style: normal; font-family: var(--font-num); font-size: 11px; font-weight: 800; color: var(--amber); }

/* ---------- 弹层 ---------- */
.ac-mask {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(6, 6, 7, 0.74);
  backdrop-filter: blur(3px);
  animation: ac-fade 0.18s ease-out;
}
@keyframes ac-fade { from { opacity: 0; } to { opacity: 1; } }
.ac-result {
  width: 100%;
  max-width: 330px;
  padding: 18px 16px 15px;
  border-radius: 16px;
  background: #1a1817;
  border: 1px solid var(--line-strong);
  box-shadow: 0 22px 50px rgba(0, 0, 0, 0.55);
  animation: ac-pop 0.22s cubic-bezier(0.2, 0.9, 0.3, 1.2);
}
@keyframes ac-pop { from { opacity: 0; transform: translateY(10px) scale(0.96); } to { opacity: 1; transform: translateY(0) scale(1); } }
.ac-result.win { border-color: rgba(219, 162, 63, 0.45); }
.ac-result.lose { border-color: rgba(229, 72, 77, 0.42); }
.rs-kicker { font-size: 9.5px; font-weight: 700; letter-spacing: 0.1em; color: var(--amber); }
.ac-result.lose .rs-kicker { color: #ff9d94; }
.rs-title { margin: 5px 0 0; font-size: 24px; font-weight: 850; letter-spacing: 0.03em; color: #fbf6ec; line-height: 1.15; }
.rs-sub { margin: 6px 0 0; font-size: 10.5px; line-height: 1.55; color: var(--muted); }
.rs-grid {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 7px;
}
.rs-grid > div {
  padding: 7px 9px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.rs-grid span { font-size: 8.5px; color: var(--faint); }
.rs-grid b { font-family: var(--font-num); font-size: 14px; font-weight: 800; color: var(--text); }
.rs-grid b.danger { color: #ff8f84; }
.rs-econ {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  font-size: 9px;
  color: var(--muted);
}
.rs-econ span { padding: 2px 6px; border-radius: 4px; background: rgba(255, 255, 255, 0.04); }
.rs-econ .rs-income { color: var(--amber); background: rgba(219, 162, 63, 0.12); font-weight: 750; }
.rs-level {
  margin: 8px 0 0;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  font-weight: 700;
  color: var(--amber);
}
.rs-next { margin: 9px 0 0; font-size: 10px; color: var(--muted); line-height: 1.5; }
.rs-best { margin: 10px 0 0; font-size: 9.5px; color: var(--faint); }
.rs-actions { display: flex; gap: 8px; margin-top: 12px; }
.ac-btn {
  flex: 1;
  height: 42px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.03em;
  transition: transform 0.13s ease, background 0.15s ease;
}
.ac-btn:active { transform: translateY(1px); }
.ac-btn.block { width: 100%; margin-top: 13px; }
.ac-btn.primary { background: var(--accent); color: var(--accent-ink); }
.ac-btn.ghost { border: 1px solid var(--line-strong); color: var(--text-2); background: rgba(255, 255, 255, 0.03); }

.ac-confirm {
  width: 100%;
  max-width: 300px;
  padding: 17px 16px 14px;
  border-radius: 15px;
  background: #1a1817;
  border: 1px solid var(--line-strong);
  animation: ac-pop 0.2s ease-out;
}
.ac-confirm b { font-size: 15px; font-weight: 800; color: var(--text); }
.ac-confirm p { margin: 6px 0 0; font-size: 10.5px; line-height: 1.5; color: var(--muted); }

.ac-sheet {
  width: 100%;
  max-width: 350px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  background: #1a1817;
  border: 1px solid var(--line-strong);
  overflow: hidden;
  animation: ac-pop 0.22s ease-out;
}
.sheet-head { display: flex; align-items: center; justify-content: space-between; padding: 13px 14px 10px; border-bottom: 1px solid var(--line); }
.sheet-head b { font-size: 15px; font-weight: 800; color: var(--text); letter-spacing: 0.02em; }
.sheet-body { padding: 10px 14px 16px; overflow-y: auto; }
.sheet-body h4 { margin: 10px 0 4px; font-size: 11px; font-weight: 800; color: var(--amber); letter-spacing: 0.04em; }
.sheet-body h4:first-child { margin-top: 0; }
.sheet-body p { margin: 0; font-size: 10.5px; line-height: 1.65; color: var(--text-2); }
.help-trait { display: flex; gap: 8px; padding: 4px 0; border-bottom: 1px dashed var(--line); font-size: 10px; line-height: 1.5; color: var(--muted); }
.help-trait:last-of-type { border-bottom: 0; }
.help-trait b { flex: 0 0 62px; color: var(--text); font-weight: 750; }
.help-trait span { flex: 1; }
.help-note { margin-top: 8px !important; color: var(--muted) !important; }
</style>
