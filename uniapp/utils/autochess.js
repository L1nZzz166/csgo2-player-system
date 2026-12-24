// 炙热沙城自走棋 · 纯逻辑引擎（不依赖 DOM，可在浏览器与 Node 中直接运行）
// 玩法：每回合用金币在招募台买探员、摆到 2×4 棋盘上，凑职业 / 阵营羁绊，自动开打；
//       撑过 15 关即通关，生命归零则失败。

export const MAX_ROUND = 15
export const MAX_LEVEL = 8
export const BOARD_SIZE = 8
export const BENCH_SIZE = 8
export const SHOP_SIZE = 5
export const REFRESH_COST = 2
export const EXP_COST = 5
export const EXP_GAIN = 4
export const START_GOLD = 10
export const START_HP = 100
export const START_LEVEL = 3

// 升到下一级所需经验（等级 3~7；8 级封顶）
export const EXP_NEED = { 3: 6, 4: 8, 5: 10, 6: 12, 7: 14 }

// 各等级招募台抽到 1~5 费探员的概率（百分比，合计 100）
export const SHOP_ODDS = {
  3: [55, 30, 12, 3, 0],
  4: [45, 33, 17, 5, 0],
  5: [35, 33, 22, 8, 2],
  6: [25, 30, 28, 13, 4],
  7: [18, 25, 30, 19, 8],
  8: [12, 20, 30, 24, 14],
}

export const ROLES = {
  rifler: { key: 'rifler', label: '步枪手', icon: 'crosshair', interval: 2, hp: 500, hpCost: 100, atk: 48, atkCost: 12, desc: '攻守均衡的中坚火力' },
  entry: { key: 'entry', label: '突破手', icon: 'bolt', interval: 2, hp: 640, hpCost: 110, atk: 44, atkCost: 11, desc: '血厚，攻击会溅射同排敌人' },
  awper: { key: 'awper', label: '狙击手', icon: 'crosshair', interval: 3, hp: 360, hpCost: 60, atk: 92, atkCost: 26, desc: '出手慢但单发极高，专点残血' },
  igl: { key: 'igl', label: '指挥', icon: 'shield', interval: 3, hp: 530, hpCost: 85, atk: 38, atkCost: 8, desc: '为全队提供生命光环' },
  lurker: { key: 'lurker', label: '自由人', icon: 'eye', interval: 2, hp: 430, hpCost: 75, atk: 56, atkCost: 14, desc: '绕后切敌方后排' },
  support: { key: 'support', label: '辅助', icon: 'heart', interval: 2, hp: 460, hpCost: 70, atk: 34, atkCost: 7, desc: '边打边治疗最残血的队友' },
}

// 羁绊定义：need 为激活人数，text 为对应效果文案
export const TRAIT_META = {
  rifler: {
    label: '步枪手', kind: 'role', icon: 'crosshair',
    tiers: [{ need: 2, text: '步枪手攻击 +12%' }, { need: 4, text: '步枪手攻击 +28%' }],
  },
  entry: {
    label: '突破手', kind: 'role', icon: 'bolt',
    tiers: [{ need: 2, text: '突破手攻击溅射同排另一名敌人 25% 伤害' }, { need: 4, text: '溅射提升至 45%' }],
  },
  awper: {
    label: '狙击手', kind: 'role', icon: 'crosshair',
    tiers: [{ need: 2, text: '狙击手 35% 概率暴击（×1.8）' }, { need: 4, text: '暴击率 60%，暴击伤害 ×2.2' }],
  },
  igl: {
    label: '指挥', kind: 'role', icon: 'shield',
    tiers: [{ need: 2, text: '全队最大生命 +15%' }, { need: 3, text: '全队最大生命 +28%' }],
  },
  lurker: {
    label: '自由人', kind: 'role', icon: 'eye',
    tiers: [{ need: 2, text: '自由人优先切后排，对后排伤害 +20%' }, { need: 3, text: '对后排伤害 +35%' }],
  },
  support: {
    label: '辅助', kind: 'role', icon: 'heart',
    tiers: [{ need: 2, text: '辅助每次行动治疗最残血的队友（30% 攻击力）' }],
  },
  CT: {
    label: 'CT 阵营', kind: 'faction', icon: 'shield',
    tiers: [{ need: 2, text: 'CT 探员开局获得 10% 最大生命护盾' }, { need: 4, text: '护盾提升至 20%' }, { need: 6, text: '护盾提升至 32%' }],
  },
  T: {
    label: 'T 阵营', kind: 'faction', icon: 'fire',
    tiers: [{ need: 2, text: 'T 探员攻击 +10%' }, { need: 4, text: '攻击 +20%' }, { need: 6, text: '攻击 +32%' }],
  },
}

export const TRAIT_KEYS = Object.keys(TRAIT_META)

// 20 位 CS2 探员棋子：10 位 CT、10 位 T，覆盖 6 个职业与 1~5 费
// alias 为棋盘上显示的短名，name 为全名，image 复用探员真实头像
export const UNITS = [
  // ---------- CT ----------
  { id: 'ct-blueberry', alias: '蓝莓', name: '蓝莓 · 铅弹', role: 'rifler', faction: 'CT', cost: 1, image: '/media/agents/blueberries-buckshot-nswc-seal.webp' },
  { id: 'ct-bompson', alias: '炸弹森', name: '军士长炸弹森', role: 'entry', faction: 'CT', cost: 1, image: '/media/agents/sergeant-bombson-swat.webp' },
  { id: 'ct-ava', alias: '爱娃', name: '爱娃特工', role: 'lurker', faction: 'CT', cost: 1, image: '/media/agents/special-agent-ava-fbi.webp' },
  { id: 'ct-operator', alias: '特种兵', name: '联邦特种兵', role: 'rifler', faction: 'CT', cost: 2, image: '/media/agents/operator-fbi-swat.webp' },
  { id: 'ct-medic', alias: '军医少尉', name: '军医少尉', role: 'support', faction: 'CT', cost: 2, image: '/media/agents/sous-lieutenant-medic-gendarmerie-nationale.webp' },
  { id: 'ct-mccoy', alias: '麦考伊', name: '两次 · 麦考伊', role: 'awper', faction: 'CT', cost: 2, image: '/media/agents/two-times-mccoy-tacp-cavalry.webp' },
  { id: 'ct-jamison', alias: '贾米森', name: '指挥官 梅 · 贾米森', role: 'igl', faction: 'CT', cost: 3, image: '/media/agents/cmdr-mae-dead-cold-jamison-swat.webp' },
  { id: 'ct-syfers', alias: '赛弗斯', name: '迈克 · 赛弗斯', role: 'awper', faction: 'CT', cost: 3, image: '/media/agents/michael-syfers-fbi-sniper.webp' },
  { id: 'ct-ricksaw', alias: '里克索尔', name: '海军上尉里克索尔', role: 'entry', faction: 'CT', cost: 4, image: '/media/agents/lt-commander-ricksaw-nswc-seal.webp' },
  { id: 'ct-rouchard', alias: '勒库托', name: '中队长鲁沙尔 · 勒库托', role: 'igl', faction: 'CT', cost: 5, image: '/media/agents/chef-d-escadron-rouchard-gendarmerie-nationale.webp' },
  // ---------- T ----------
  { id: 't-soldier', alias: '枪手', name: '凤凰枪手', role: 'rifler', faction: 'T', cost: 1, image: '/media/agents/soldier-phoenix.webp' },
  { id: 't-street', alias: '街头士兵', name: '街头士兵', role: 'entry', faction: 'T', cost: 1, image: '/media/agents/street-soldier-phoenix.webp' },
  { id: 't-kev', alias: '小凯夫', name: '小凯夫', role: 'lurker', faction: 'T', cost: 1, image: '/media/agents/little-kev-the-professionals.webp' },
  { id: 't-numberk', alias: '老K', name: '老K', role: 'rifler', faction: 'T', cost: 2, image: '/media/agents/number-k-the-professionals.webp' },
  { id: 't-sally', alias: '萨莉', name: '出逃的萨莉', role: 'support', faction: 'T', cost: 2, image: '/media/agents/getaway-sally-the-professionals.webp' },
  { id: 't-trapper', alias: '捕兽者', name: '捕兽者', role: 'awper', faction: 'T', cost: 2, image: '/media/agents/trapper-guerrilla-warfare.webp' },
  { id: 't-shahmat', alias: '沙哈马特', name: '沙哈马特教授', role: 'igl', faction: 'T', cost: 3, image: '/media/agents/prof-shahmat-elite-crew.webp' },
  { id: 't-blackwolf', alias: '黑狼', name: '黑狼', role: 'lurker', faction: 'T', cost: 3, image: '/media/agents/blackwolf-sabre.webp' },
  { id: 't-dragomir', alias: '德拉戈米尔', name: '德拉戈米尔', role: 'awper', faction: 'T', cost: 4, image: '/media/agents/dragomir-sabre.webp' },
  { id: 't-miami', alias: '迈阿密', name: '残酷的达里尔爵士（迈阿密）', role: 'entry', faction: 'T', cost: 5, image: '/media/agents/sir-bloody-miami-darryl-the-professionals.webp' },
]

export const UNITS_BY_ID = {}
UNITS.forEach((u) => { UNITS_BY_ID[u.id] = u })

export const COST_LABEL = { 1: '1 费', 2: '2 费', 3: '3 费', 4: '4 费', 5: '5 费' }
export const FACTIONS = { CT: '反恐精英', T: '恐怖分子' }

// 15 关对手：手工排好的固定阵容 [unitId, 星级, row(0前排/1后排), col]，越往后星级、羁绊越完整
export const ENEMY_LINEUPS = [
  { name: 'A 大散兵', units: [['t-street', 1, 0, 0], ['t-soldier', 1, 0, 1]] },
  { name: 'A 坡摸哨队', units: [['t-street', 1, 0, 0], ['t-soldier', 1, 0, 1], ['t-kev', 1, 1, 0]] },
  { name: '中门对狙组', units: [['ct-bompson', 1, 0, 0], ['ct-blueberry', 1, 0, 1], ['ct-mccoy', 1, 1, 0], ['ct-ava', 1, 1, 1]] },
  { name: 'B 洞伏击队', units: [['t-street', 1, 0, 0], ['t-soldier', 1, 0, 1], ['t-sally', 1, 0, 2], ['t-trapper', 1, 1, 0], ['t-kev', 1, 1, 1]] },
  { name: '小道 Rush 团', units: [['ct-bompson', 2, 0, 0], ['ct-blueberry', 1, 0, 1], ['ct-operator', 1, 0, 2], ['ct-mccoy', 1, 1, 0], ['ct-medic', 1, 1, 1]] },
  { name: '警家回防队', units: [['t-street', 2, 0, 0], ['t-numberk', 1, 0, 1], ['t-soldier', 1, 0, 2], ['t-trapper', 1, 1, 0], ['t-sally', 1, 1, 1]] },
  { name: '长枪局车队', units: [['ct-jamison', 1, 0, 0], ['ct-bompson', 1, 0, 1], ['ct-operator', 1, 0, 2], ['ct-blueberry', 1, 0, 3], ['ct-syfers', 1, 1, 0], ['t-kev', 1, 1, 1], ['t-numberk', 1, 1, 2]] },
  { name: '野区游走人', units: [['t-shahmat', 1, 0, 0], ['t-street', 1, 0, 1], ['t-numberk', 1, 0, 2], ['t-trapper', 2, 1, 0], ['t-sally', 1, 1, 1], ['ct-ava', 1, 1, 2]] },
  { name: '烟雾弹大师', units: [['ct-ricksaw', 1, 0, 0], ['ct-operator', 1, 0, 1], ['ct-jamison', 1, 0, 2], ['ct-syfers', 1, 1, 0], ['ct-mccoy', 1, 1, 1], ['t-kev', 1, 1, 2], ['t-sally', 1, 1, 3]] },
  { name: 'ECO 奇迹队', units: [['t-street', 2, 0, 0], ['t-numberk', 2, 0, 1], ['t-shahmat', 1, 0, 2], ['t-dragomir', 1, 1, 0], ['t-trapper', 1, 1, 1], ['ct-medic', 1, 1, 2], ['ct-ava', 1, 1, 3]] },
  { name: '上半场冠军', units: [['ct-rouchard', 1, 0, 0], ['ct-ricksaw', 1, 0, 1], ['ct-bompson', 1, 0, 2], ['ct-operator', 1, 0, 3], ['ct-syfers', 1, 1, 0], ['ct-mccoy', 1, 1, 1], ['ct-medic', 1, 1, 2], ['ct-ava', 1, 1, 3]] },
  { name: '赛点猎手', units: [['t-miami', 1, 0, 0], ['t-street', 2, 0, 1], ['t-numberk', 2, 0, 2], ['t-shahmat', 1, 0, 3], ['t-dragomir', 1, 1, 0], ['t-trapper', 1, 1, 1], ['t-sally', 1, 1, 2], ['t-kev', 1, 1, 3]] },
  { name: '沙城狙神', units: [['ct-jamison', 1, 0, 0], ['ct-ricksaw', 1, 0, 1], ['ct-operator', 1, 0, 2], ['ct-bompson', 2, 0, 3], ['ct-syfers', 2, 1, 0], ['ct-mccoy', 2, 1, 1], ['ct-medic', 1, 1, 2], ['ct-ava', 1, 1, 3]] },
  { name: '半决赛对手', units: [['t-miami', 1, 0, 0], ['t-street', 2, 0, 1], ['t-numberk', 2, 0, 2], ['t-shahmat', 1, 0, 3], ['t-dragomir', 2, 1, 0], ['t-trapper', 2, 1, 1], ['t-sally', 1, 1, 2], ['t-kev', 1, 1, 3]] },
  { name: '沙城之王', units: [['ct-rouchard', 1, 0, 0], ['ct-ricksaw', 2, 0, 1], ['ct-bompson', 2, 0, 2], ['ct-jamison', 1, 0, 3], ['ct-syfers', 2, 1, 0], ['ct-mccoy', 2, 1, 1], ['ct-medic', 1, 1, 2], ['ct-ava', 1, 1, 3]] },
]

const FRONT_ROLES = ['entry', 'rifler', 'igl']

// ---------- 随机数 ----------
export function mulberry32(seed) {
  let a = (seed >>> 0) || 1
  return function rand() {
    a |= 0
    a = (a + 0x6D2B79F5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function pickCost(odds, rand) {
  const total = odds.reduce((sum, n) => sum + n, 0)
  let roll = rand() * total
  for (let i = 0; i < odds.length; i += 1) {
    roll -= odds[i]
    if (roll < 0) return i + 1
  }
  return 1
}

function randomUnitByCost(cost, rand) {
  const pool = UNITS.filter((u) => u.cost === cost)
  return pool[Math.floor(rand() * pool.length) % pool.length]
}

// ---------- 基础换算 ----------
function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

export function expNeed(level) {
  return EXP_NEED[level] || 0
}

export function sellValue(unit) {
  const def = UNITS_BY_ID[unit.unitId]
  if (!def) return 0
  const mul = unit.star >= 3 ? 9 : unit.star === 2 ? 3 : 1
  return def.cost * mul
}

export function starMultiplier(star) {
  return star >= 3 ? 3.4 : star === 2 ? 1.85 : 1
}

export function unitPower(unit) {
  const def = UNITS_BY_ID[unit.unitId]
  if (!def) return 0
  return def.cost * (unit.star >= 3 ? 7 : unit.star === 2 ? 3.2 : 1)
}

// ---------- 羁绊 ----------
export function computeSynergy(units) {
  const counts = {}
  const seen = new Set()
  ;(units || []).forEach((u) => {
    if (!u) return
    const def = UNITS_BY_ID[u.unitId]
    if (!def || seen.has(def.id)) return
    seen.add(def.id)
    counts[def.role] = (counts[def.role] || 0) + 1
    counts[def.faction] = (counts[def.faction] || 0) + 1
  })

  const list = []
  TRAIT_KEYS.forEach((key) => {
    const meta = TRAIT_META[key]
    const count = counts[key] || 0
    let activeIdx = -1
    meta.tiers.forEach((tier, i) => { if (count >= tier.need) activeIdx = i })
    const active = activeIdx >= 0
    const current = active ? meta.tiers[activeIdx] : null
    const next = active ? (meta.tiers[activeIdx + 1] || null) : (meta.tiers[0] || null)
    list.push({
      key,
      label: meta.label,
      kind: meta.kind,
      icon: meta.icon,
      count,
      active,
      tier: current ? current.need : 0,
      effect: current ? current.text : '',
      next: next && next !== current ? next : null,
      tiers: meta.tiers,
    })
  })
  return { list, counts, effects: deriveEffects(counts) }
}

export function deriveEffects(counts) {
  const c = counts || {}
  const e = {
    riflerAtk: 0,
    entrySplash: 0,
    awpCrit: 0,
    awpCritMul: 1.8,
    iglHp: 0,
    lurkerBack: 0,
    supportHeal: 0,
    ctShield: 0,
    tAtk: 0,
  }
  if ((c.rifler || 0) >= 4) e.riflerAtk = 0.28
  else if ((c.rifler || 0) >= 2) e.riflerAtk = 0.12

  if ((c.entry || 0) >= 4) e.entrySplash = 0.45
  else if ((c.entry || 0) >= 2) e.entrySplash = 0.25

  if ((c.awper || 0) >= 4) { e.awpCrit = 0.6; e.awpCritMul = 2.2 }
  else if ((c.awper || 0) >= 2) { e.awpCrit = 0.35; e.awpCritMul = 1.8 }

  if ((c.igl || 0) >= 3) e.iglHp = 0.28
  else if ((c.igl || 0) >= 2) e.iglHp = 0.15

  if ((c.lurker || 0) >= 3) e.lurkerBack = 0.35
  else if ((c.lurker || 0) >= 2) e.lurkerBack = 0.2

  if ((c.support || 0) >= 2) e.supportHeal = 0.3

  if ((c.CT || 0) >= 6) e.ctShield = 0.32
  else if ((c.CT || 0) >= 4) e.ctShield = 0.2
  else if ((c.CT || 0) >= 2) e.ctShield = 0.1

  if ((c.T || 0) >= 6) e.tAtk = 0.32
  else if ((c.T || 0) >= 4) e.tAtk = 0.2
  else if ((c.T || 0) >= 2) e.tAtk = 0.1
  return e
}

// ---------- 战斗属性 ----------
export function combatStats(unitId, star, effects) {
  const def = UNITS_BY_ID[unitId]
  const role = ROLES[def.role]
  const e = effects || deriveEffects({})
  const mul = starMultiplier(star)
  const maxHp = Math.round((role.hp + def.cost * role.hpCost) * mul * (1 + e.iglHp))
  let atk = (role.atk + def.cost * role.atkCost) * mul
  if (def.role === 'rifler') atk *= 1 + e.riflerAtk
  if (def.faction === 'T') atk *= 1 + e.tAtk
  atk = Math.max(1, Math.round(atk))
  return {
    maxHp,
    hp: maxHp,
    atk,
    shield: def.faction === 'CT' ? Math.round(maxHp * e.ctShield) : 0,
    crit: def.role === 'awper' ? e.awpCrit : 0,
    critMul: e.awpCritMul || 1.8,
    splash: def.role === 'entry' ? e.entrySplash : 0,
    backBonus: def.role === 'lurker' ? e.lurkerBack : 0,
    heal: def.role === 'support' ? Math.round(atk * e.supportHeal) : 0,
    interval: role.interval,
  }
}

// 单卡预览（给图鉴/选中栏用）
export function unitPreview(unitId, star = 1) {
  const def = UNITS_BY_ID[unitId]
  const role = ROLES[def.role]
  const stats = combatStats(unitId, star, deriveEffects({}))
  return {
    def,
    role,
    hp: stats.maxHp,
    atk: stats.atk,
    interval: role.interval,
    desc: role.desc,
  }
}

// ---------- 招募台 ----------
export function rollShop(level, rand = Math.random) {
  const odds = SHOP_ODDS[level] || SHOP_ODDS[3]
  const offers = []
  while (offers.length < SHOP_SIZE) {
    const cost = pickCost(odds, rand)
    // 当前等级抽不到更高费时兜底到 1 费
    const unit = randomUnitByCost(cost, rand) || randomUnitByCost(1, rand)
    offers.push(unit.id)
  }
  return offers
}

// ---------- 对手生成（15 关固定阵容，同一关每次看到的对手一致） ----------
export function makeEnemy(round) {
  const idx = Math.max(0, Math.min(ENEMY_LINEUPS.length - 1, round - 1))
  const row = ENEMY_LINEUPS[idx]
  const units = row.units.map(([unitId, star, r, c]) => ({
    uid: 'e' + (r * 4 + c),
    unitId,
    star,
    row: r,
    col: c,
    slot: r * 4 + c,
  }))
  return {
    round,
    name: row.name,
    units,
    power: Math.round(units.reduce((sum, u) => sum + unitPower({ unitId: u.unitId, star: u.star }), 0) * 10) / 10,
  }
}

// ---------- 战斗模拟 ----------
function applyDamage(target, dmg) {
  let left = dmg
  if (target.shield > 0) {
    const absorbed = Math.min(target.shield, left)
    target.shield -= absorbed
    left -= absorbed
  }
  if (left > 0) target.hp = Math.max(0, target.hp - left)
  if (target.hp <= 0) target.alive = false
  return left
}

function pickNearest(actor, pool) {
  let best = pool[0]
  let bestDist = 99
  pool.forEach((u) => {
    const d = Math.abs(u.col - actor.col)
    if (d < bestDist) {
      bestDist = d
      best = u
    }
  })
  return best
}

function pickTarget(actor, foes) {
  const front = foes.filter((u) => u.row === 0)
  const back = foes.filter((u) => u.row === 1)
  if (actor.role === 'lurker' && back.length) return pickNearest(actor, back)
  if (actor.role === 'awper') {
    const sorted = foes.slice().sort((a, b) => (a.hp + a.shield) - (b.hp + b.shield) || a.col - b.col)
    return sorted[0]
  }
  if (front.length) return pickNearest(actor, front)
  return pickNearest(actor, back.length ? back : foes)
}

export function simulate(playerBoard, enemyUnits, seed = 1, opts = {}) {
  const rand = mulberry32(seed || 1)
  const roundNo = Math.max(1, Number(opts.round) || 1)
  const playerSlots = []
  ;(playerBoard || []).forEach((u, index) => {
    if (u) playerSlots.push({ slot: index, unitId: u.unitId, star: u.star || 1 })
  })
  const enemySlots = (enemyUnits || []).map((u) => ({
    slot: u.row * 4 + u.col,
    unitId: u.unitId,
    star: u.star || 1,
  }))

  const pSyn = computeSynergy(playerSlots)
  const eSyn = computeSynergy(enemySlots)

  const fighters = []
  function addSide(side, list, effects) {
    list.forEach((u) => {
      const def = UNITS_BY_ID[u.unitId]
      const stats = combatStats(u.unitId, u.star, effects)
      const slot = u.slot
      fighters.push({
        uid: side + '-' + slot,
        slot,
        side,
        row: Math.floor(slot / 4),
        col: slot % 4,
        unitId: u.unitId,
        star: u.star,
        name: def.alias,
        role: def.role,
        faction: def.faction,
        maxHp: stats.maxHp,
        hp: stats.hp,
        shield: stats.shield,
        initShield: stats.shield,
        atk: stats.atk,
        interval: stats.interval,
        crit: stats.crit,
        critMul: stats.critMul,
        splash: stats.splash,
        backBonus: stats.backBonus,
        heal: stats.heal,
        nextAt: 1 + Math.floor(rand() * 2),
        alive: true,
        dealt: 0,
      })
    })
  }
  addSide('p', playerSlots, pSyn.effects)
  addSide('e', enemySlots, eSyn.effects)

  const events = []
  let finished = false
  let turn = 1
  const MAX_TURN = 90
  while (turn <= MAX_TURN && !finished) {
    const actors = fighters
      .filter((u) => u.alive && u.nextAt <= turn)
      .sort((a, b) => a.nextAt - b.nextAt || (a.side === 'p' ? -1 : 1) || a.col - b.col)
    for (const actor of actors) {
      if (!actor.alive || finished) continue
      const foes = fighters.filter((u) => u.alive && u.side !== actor.side)
      if (!foes.length) { finished = true; break }
      const target = pickTarget(actor, foes)
      let dmg = actor.atk
      let crit = false
      if (actor.role === 'awper' && actor.crit > 0 && rand() < actor.crit) {
        crit = true
        dmg = Math.round(dmg * actor.critMul)
      }
      if (actor.role === 'lurker' && target.row === 1) dmg = Math.round(dmg * (1 + actor.backBonus))
      dmg = Math.max(1, dmg)
      applyDamage(target, dmg)
      actor.dealt += dmg
      const ev = {
        t: turn,
        from: actor.uid,
        fromName: actor.name,
        fromRole: actor.role,
        to: target.uid,
        toName: target.name,
        toStar: target.star,
        dmg,
        crit,
        killed: !target.alive,
        toHp: target.hp,
        toShield: Math.max(0, target.shield),
        splash: null,
        heal: null,
      }
      if (actor.role === 'entry' && actor.splash > 0) {
        const others = foes.filter((u) => u.alive && u.uid !== target.uid)
        const splashTarget = others.find((u) => u.row === target.row) || others[0]
        if (splashTarget) {
          const sdmg = Math.max(1, Math.round(dmg * actor.splash))
          applyDamage(splashTarget, sdmg)
          ev.splash = {
            to: splashTarget.uid,
            dmg: sdmg,
            killed: !splashTarget.alive,
            toHp: splashTarget.hp,
            toShield: Math.max(0, splashTarget.shield),
          }
        }
      }
      if (actor.role === 'support' && actor.heal > 0) {
        const allies = fighters
          .filter((u) => u.alive && u.side === actor.side && u.hp < u.maxHp)
          .sort((a, b) => a.hp / a.maxHp - b.hp / b.maxHp)
        const ally = allies[0]
        if (ally) {
          const amount = Math.min(actor.heal, ally.maxHp - ally.hp)
          ally.hp += amount
          ev.heal = { to: ally.uid, amount, toHp: ally.hp }
        }
      }
      events.push(ev)
      actor.nextAt = turn + actor.interval
      const pAlive = fighters.some((u) => u.side === 'p' && u.alive)
      const eAlive = fighters.some((u) => u.side === 'e' && u.alive)
      if (!pAlive || !eAlive) { finished = true; break }
    }
    turn += 1
  }

  const pAlive = fighters.filter((u) => u.side === 'p' && u.alive)
  const eAlive = fighters.filter((u) => u.side === 'e' && u.alive)
  let winner
  if (!pAlive.length && !eAlive.length) winner = 'e'
  else if (!eAlive.length) winner = 'p'
  else if (!pAlive.length) winner = 'e'
  else {
    const ratio = (list) => list.reduce((sum, u) => sum + u.hp + u.shield, 0) / Math.max(1, list.reduce((sum, u) => sum + u.maxHp, 0))
    winner = ratio(pAlive) >= ratio(eAlive) ? 'p' : 'e'
  }

  // 玩家落败：按敌方存活棋子的星级扣血
  let damage = 0
  if (winner === 'e') {
    const starWeight = (star) => (star >= 3 ? 3 : star === 2 ? 2 : 1)
    damage = Math.min(30, 2 + Math.floor(roundNo / 4) + eAlive.reduce((sum, u) => sum + starWeight(u.star), 0))
  }
  const kills = fighters.filter((u) => u.side === 'e' && !u.alive).length
  const dealt = fighters.filter((u) => u.side === 'p').reduce((sum, u) => sum + u.dealt, 0)

  const units = fighters.map((u) => ({
    uid: u.uid,
    slot: u.slot,
    side: u.side,
    row: u.row,
    col: u.col,
    unitId: u.unitId,
    star: u.star,
    maxHp: u.maxHp,
    hp: u.hp,
    shield: u.shield,
    startShield: u.initShield,
    alive: u.alive,
    atk: u.atk,
  }))

  return {
    winner,
    events,
    units,
    damage,
    kills,
    dealt,
    survivors: { p: pAlive.length, e: eAlive.length },
    synergy: { p: pSyn.list.filter((t) => t.active), e: eSyn.list.filter((t) => t.active) },
  }
}

// ---------- 对局状态 ----------
export function createGame(seed = 20261222, rand = Math.random) {
  const state = {
    round: 1,
    hp: START_HP,
    gold: START_GOLD,
    level: START_LEVEL,
    exp: 0,
    streak: 0,
    wins: 0,
    losses: 0,
    board: Array(BOARD_SIZE).fill(null),
    bench: Array(BENCH_SIZE).fill(null),
    shop: [],
    enemy: null,
    nextUid: 1,
    seed,
    phase: 'playing',
    totalKills: 0,
    totalDealt: 0,
    maxStreak: 0,
    lastOutcome: null,
  }
  state.enemy = makeEnemy(1)
  state.shop = rollShop(state.level, rand)
  return state
}

function cloneState(state) {
  return clone(state)
}

function syncSelectionState(state) {
  // 预留：可供扩展（目前无锁定等状态）
  return state
}

function mergeUnits(state, messages) {
  let changed = true
  while (changed) {
    changed = false
    for (const star of [1, 2]) {
      const groups = {}
      state.board.forEach((u, i) => {
        if (u && u.star === star) {
          if (!groups[u.unitId]) groups[u.unitId] = []
          groups[u.unitId].push({ zone: 'board', index: i, unit: u })
        }
      })
      state.bench.forEach((u, i) => {
        if (u && u.star === star) {
          if (!groups[u.unitId]) groups[u.unitId] = []
          groups[u.unitId].push({ zone: 'bench', index: i, unit: u })
        }
      })
      for (const unitId of Object.keys(groups)) {
        const list = groups[unitId]
        if (list.length < 3) continue
        // 优先保留场上的那颗（省得上场单位被合到备战席）
        list.sort((a, b) => (a.zone === 'board' ? 0 : 1) - (b.zone === 'board' ? 0 : 1) || a.index - b.index)
        const keep = list[0]
        const eat = list.slice(1, 3)
        eat.forEach((item) => {
          if (item.zone === 'board') state.board[item.index] = null
          else state.bench[item.index] = null
        })
        const merged = { uid: 'u' + state.nextUid, unitId, star: star + 1 }
        state.nextUid += 1
        if (keep.zone === 'board') state.board[keep.index] = merged
        else state.bench[keep.index] = merged
        messages.push(`升星成功：${UNITS_BY_ID[unitId].alias} → ${star + 1}★`)
        changed = true
        break
      }
      if (changed) break
    }
  }
}

function gainExp(state, amount, outcome) {
  if (!outcome) outcome = {}
  if (state.level >= MAX_LEVEL) return outcome
  state.exp += amount
  let leveled = false
  while (state.level < MAX_LEVEL && state.exp >= expNeed(state.level)) {
    state.exp -= expNeed(state.level)
    state.level += 1
    leveled = true
  }
  if (state.level >= MAX_LEVEL) state.exp = 0
  if (leveled) outcome.levelUp = true
  outcome.level = state.level
  return outcome
}

export function deployedCount(state) {
  return state.board.filter(Boolean).length
}

export function boardUnits(state) {
  return state.board.filter(Boolean)
}

// 统一动作入口：返回 { state, ok, toast, addedUid?, merged? }
export function reduce(state, action) {
  const s = cloneState(state)
  const res = { state: s, ok: true, toast: '' }
  if (!action || !action.type) return res

  if (action.type === 'buy') {
    const unitId = s.shop[action.index]
    if (!unitId) { res.ok = false; res.toast = '这张已经买走了'; return res }
    const def = UNITS_BY_ID[unitId]
    if (s.gold < def.cost) { res.ok = false; res.toast = `金币不足（还差 ${def.cost - s.gold}）`; return res }
    const slot = s.bench.findIndex((u) => !u)
    if (slot < 0) { res.ok = false; res.toast = '备战席已满，先上场或出售棋子'; return res }
    s.gold -= def.cost
    const unit = { uid: 'u' + s.nextUid, unitId, star: 1 }
    s.nextUid += 1
    s.bench[slot] = unit
    s.shop[action.index] = null
    res.addedUid = unit.uid
    res.toast = `已招募 ${def.alias}（放入备战席）`
    const messages = []
    mergeUnits(s, messages)
    if (messages.length) {
      res.toast = messages.join('，')
      res.merged = true
      res.addedUid = null
    }
    return res
  }

  if (action.type === 'refresh') {
    if (s.gold < REFRESH_COST) { res.ok = false; res.toast = '金币不足，刷新需要 2 金'; return res }
    s.gold -= REFRESH_COST
    s.shop = rollShop(s.level, action.rand || Math.random)
    res.toast = '招募台已刷新'
    return res
  }

  if (action.type === 'buyExp') {
    if (s.level >= MAX_LEVEL) { res.ok = false; res.toast = '已经满级了'; return res }
    if (s.gold < EXP_COST) { res.ok = false; res.toast = '金币不足，购买经验需要 5 金'; return res }
    s.gold -= EXP_COST
    const out = {}
    gainExp(s, EXP_GAIN, out)
    res.toast = out.levelUp ? `升级到 ${s.level} 级，人口上限 +1` : `经验 +${EXP_GAIN}`
    return res
  }

  if (action.type === 'move') {
    const from = action.from
    const to = action.to
    if (!from || !to) { res.ok = false; return res }
    const getUnit = (pos) => (pos.zone === 'board' ? s.board[pos.index] : s.bench[pos.index])
    const setUnit = (pos, unit) => {
      if (pos.zone === 'board') s.board[pos.index] = unit
      else s.bench[pos.index] = unit
    }
    if (from.zone === to.zone && from.index === to.index) return res
    const moving = getUnit(from)
    if (!moving) { res.ok = false; res.toast = '这里已经没有棋子了'; return res }
    const target = getUnit(to)
    if (from.zone === 'bench' && to.zone === 'board' && !target) {
      if (deployedCount(s) >= s.level) {
        res.ok = false
        res.toast = `人口已满（${s.level}/${s.level}），先升人口或下场一名探员`
        return res
      }
    }
    setUnit(from, target || null)
    setUnit(to, moving)
    return res
  }

  if (action.type === 'sell') {
    const zone = action.zone
    const arr = zone === 'board' ? s.board : s.bench
    const unit = arr[action.index]
    if (!unit) { res.ok = false; res.toast = '这里没有棋子'; return res }
    if (zone === 'board' && deployedCount(s) <= 1 && s.phase === 'playing' && !action.force) {
      // 允许卖，但不提醒；保留空场保护交给开战校验
    }
    const refund = sellValue(unit)
    arr[action.index] = null
    s.gold += refund
    res.toast = `已出售 ${UNITS_BY_ID[unit.unitId].alias}，回收 ${refund} 金`
    res.refund = refund
    res.sold = true
    return res
  }

  if (action.type === 'finish') {
    const summary = action.summary || {}
    const win = summary.winner === 'p'
    const prevGold = s.gold
    if (win) {
      s.wins += 1
      s.streak = s.streak > 0 ? s.streak + 1 : 1
    } else {
      s.losses += 1
      s.streak = s.streak < 0 ? s.streak - 1 : -1
      s.hp = Math.max(0, s.hp - (summary.damage || 0))
    }
    if (s.streak > 0) s.maxStreak = Math.max(s.maxStreak, s.streak)
    const interest = Math.min(5, Math.floor(prevGold / 10))
    const absStreak = Math.abs(s.streak)
    const streakGold = absStreak >= 5 ? 3 : absStreak >= 3 ? 2 : absStreak >= 2 ? 1 : 0
    const income = 5 + interest + streakGold
    s.gold += income
    s.totalKills += summary.kills || 0
    s.totalDealt += summary.dealt || 0

    const outcome = {
      win,
      round: s.round,
      damage: summary.damage || 0,
      kills: summary.kills || 0,
      dealt: summary.dealt || 0,
      income,
      base: 5,
      interest,
      streakGold,
      streak: s.streak,
      hp: s.hp,
      survivors: summary.survivors || { p: 0, e: 0 },
      levelUp: false,
      level: s.level,
      expGain: 0,
      nextRound: null,
      phase: s.phase,
    }
    if (s.hp <= 0) {
      s.phase = 'defeat'
      outcome.phase = 'defeat'
      outcome.nextRound = null
    } else if (s.round >= MAX_ROUND) {
      s.phase = 'victory'
      outcome.phase = 'victory'
      outcome.nextRound = null
    } else {
      s.round += 1
      outcome.nextRound = s.round
      outcome.expGain = 2
      gainExp(s, 2, outcome)
      s.enemy = makeEnemy(s.round)
      s.shop = rollShop(s.level, action.rand || Math.random)
    }
    s.lastOutcome = outcome
    res.outcome = outcome
    return res
  }

  res.ok = false
  res.toast = '未知操作'
  return res
}

// 把选中的棋子换算成棋盘 slot 索引（便于战斗高亮）
export function slotUid(side, slot) {
  return side + '-' + slot
}

export { cloneState, syncSelectionState }
