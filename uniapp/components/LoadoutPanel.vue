<script setup>
import { computed, inject, onMounted, reactive, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import TeamMark from './TeamMark.vue'
import { assetUrl, getAgents, getWeaponOptions } from '../api/request'
import { cny, withAlpha } from '../utils/weapons'
import { getNickname } from '../utils/ui'

const toast = inject('toast')

// 自定义橱窗：搭配一套自己的探员 + 3 把武器（主武器 / 副武器 / 匕首）与皮肤，自动保存在 localStorage
const STORE_KEY = 'csgo_loadout_v1'
const SLOT_KEYS = ['primary', 'secondary', 'melee']
const SLOT_FALLBACK = {
  primary: { label: '主武器', hint: '步枪 / 狙击枪 / 冲锋枪 / 霰弹枪 / 机枪', categories: ['rifle', 'sniper', 'smg', 'shotgun', 'machinegun'], icon: 'weapon' },
  secondary: { label: '副武器', hint: '手枪', categories: ['pistol'], icon: 'shield' },
  melee: { label: '匕首', hint: '近战武器', categories: ['knife'], icon: 'edit' },
}

const nickname = ref(getNickname())
const loading = ref(true)
const error = ref('')
const options = ref(null)
const agents = ref([])
const sheet = ref('')
const sheetWeapon = ref('')
const sheetRarity = ref('')
const agentFaction = ref('')
const loadout = reactive({
  agent: '',
  slots: {
    primary: { weapon: '', skin: '' },
    secondary: { weapon: '', skin: '' },
    melee: { weapon: '', skin: '' },
  },
})

const weaponsBySlug = computed(() => {
  const map = new Map()
  for (const weapon of options.value?.weapons || []) map.set(weapon.slug, weapon)
  return map
})
const agentsBySlug = computed(() => {
  const map = new Map()
  for (const agent of agents.value) map.set(agent.slug, agent)
  return map
})
const slotMetaMap = computed(() => {
  const map = {}
  for (const key of SLOT_KEYS) {
    const fromApi = (options.value?.slots || []).find((item) => item.key === key) || {}
    map[key] = { ...SLOT_FALLBACK[key], ...fromApi }
  }
  return map
})
const currentAgent = computed(() => agentsBySlug.value.get(loadout.agent) || agents.value[0] || null)

const sheetSlotCfg = computed(() => (sheet.value && sheet.value !== 'agent' ? slotMetaMap.value[sheet.value] : null))
const slotWeapons = computed(() => {
  const cfg = sheetSlotCfg.value
  if (!cfg || !options.value) return []
  return options.value.weapons.filter((weapon) => cfg.categories.includes(weapon.category))
})
const sheetWeaponObj = computed(() => weaponsBySlug.value.get(sheetWeapon.value) || null)
const sheetRarities = computed(() => {
  const weapon = sheetWeaponObj.value
  if (!weapon) return []
  const map = new Map()
  for (const skin of weapon.skins) {
    if (!map.has(skin.rarity)) {
      map.set(skin.rarity, { name: skin.rarity, color: skin.rarity_color, rank: skin.rarity_rank, count: 0 })
    }
    map.get(skin.rarity).count += 1
  }
  return [...map.values()].sort((a, b) => b.rank - a.rank)
})
const sheetSkins = computed(() => {
  const weapon = sheetWeaponObj.value
  if (!weapon) return []
  if (!sheetRarity.value) return weapon.skins
  return weapon.skins.filter((skin) => skin.rarity === sheetRarity.value)
})
const filteredAgents = computed(() => {
  if (!agentFaction.value) return agents.value
  return agents.value.filter((agent) => agent.faction === agentFaction.value)
})

const pickedCount = computed(() => SLOT_KEYS.filter((key) => slotView(key).skin).length)
const totalValue = computed(() => SLOT_KEYS.reduce((sum, key) => sum + Number(slotView(key).price || 0), 0))
const rarityCount = computed(() => {
  const set = new Set()
  for (const key of SLOT_KEYS) {
    const skin = slotView(key).skin
    if (skin) set.add(skin.rarity)
  }
  return set.size
})

function slotView(key) {
  const slot = loadout.slots[key]
  const weapon = weaponsBySlug.value.get(slot?.weapon)
  if (!weapon) {
    return { image: '', title: '未装备', sub: '点击选择武器与皮肤', price: 0, weapon: null, skin: null }
  }
  const skin = slot.skin ? weapon.skins.find((item) => item.id === slot.skin) : null
  if (skin) {
    return {
      image: skin.image,
      title: skin.pattern || skin.name.replace(/^.*\|\s*/, '').trim(),
      sub: `${weapon.name} · ${skin.rarity}`,
      price: Number(skin.price || 0),
      weapon,
      skin,
    }
  }
  return {
    image: weapon.image,
    title: `${weapon.name} · 原皮`,
    sub: `${weapon.name_en} · 未装备皮肤`,
    price: 0,
    weapon,
    skin: null,
  }
}

function defaultSkinFor(weaponSlug, keywords) {
  const weapon = weaponsBySlug.value.get(weaponSlug)
  if (!weapon || !weapon.skins.length) return ''
  for (const keyword of keywords) {
    const hit = weapon.skins.find((skin) => skin.name.includes(keyword) || (skin.pattern || '').includes(keyword))
    if (hit) return hit.id
  }
  return weapon.skins[0].id
}

function defaultLoadout() {
  const agent =
    agents.value.find((item) => item.slug === 'getaway-sally-the-professionals') ||
    agents.value.find((item) => item.slug.includes('sally')) ||
    agents.value[0]
  return {
    agent: agent?.slug || '',
    slots: {
      primary: { weapon: 'ak-47', skin: defaultSkinFor('ak-47', ['火神', '二西莫夫', '红线', '霓虹革命', '传承']) },
      secondary: { weapon: 'usp-s', skin: defaultSkinFor('usp-s', ['印花集', '脑洞大开', '守护者', '枪响人亡']) },
      melee: { weapon: 'karambit', skin: defaultSkinFor('karambit', ['渐变之色', '多普勒', '虎牙', '表面淬火']) },
    },
  }
}

function loadSaved() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORE_KEY) || 'null')
    return raw && typeof raw === 'object' ? raw : null
  } catch {
    return null
  }
}

function restore(raw) {
  const def = defaultLoadout()
  const result = {
    agent: def.agent,
    slots: {
      primary: { ...def.slots.primary },
      secondary: { ...def.slots.secondary },
      melee: { ...def.slots.melee },
    },
  }
  if (!raw || typeof raw !== 'object') return result
  if (raw.agent && agentsBySlug.value.has(raw.agent)) result.agent = raw.agent
  for (const key of SLOT_KEYS) {
    const savedSlot = raw.slots?.[key]
    if (!savedSlot || !savedSlot.weapon) continue
    const weapon = weaponsBySlug.value.get(savedSlot.weapon)
    if (!weapon || !slotMetaMap.value[key].categories.includes(weapon.category)) continue
    const skin = savedSlot.skin && weapon.skins.some((item) => item.id === savedSlot.skin) ? savedSlot.skin : ''
    result.slots[key] = { weapon: savedSlot.weapon, skin }
  }
  return result
}

function persist() {
  try {
    localStorage.setItem(
      STORE_KEY,
      JSON.stringify({ agent: loadout.agent, slots: loadout.slots, savedAt: new Date().toISOString() }),
    )
  } catch {
    /* 隐私模式下忽略存档失败 */
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [optionsData, agentData] = await Promise.all([getWeaponOptions(), getAgents({ sort: 'default' })])
    options.value = optionsData
    agents.value = agentData?.list || []
    const restored = restore(loadSaved())
    loadout.agent = restored.agent
    loadout.slots = restored.slots
  } catch (err) {
    error.value = err?.message || '自定义数据加载失败'
  } finally {
    loading.value = false
  }
}

function openSlot(key) {
  sheet.value = key
  sheetWeapon.value = loadout.slots[key]?.weapon || ''
  sheetRarity.value = ''
}

function openAgentSheet() {
  sheet.value = 'agent'
  agentFaction.value = ''
}

function closeSheet() {
  sheet.value = ''
}

function pickWeapon(slug) {
  sheetWeapon.value = slug
  sheetRarity.value = ''
}

function pickRarity(name) {
  sheetRarity.value = name
}

function isEquipped(skinId) {
  const key = sheet.value
  if (!key || key === 'agent') return false
  return loadout.slots[key]?.weapon === sheetWeapon.value && loadout.slots[key]?.skin === skinId
}

function equipSkin(skinId) {
  const key = sheet.value
  const weapon = sheetWeaponObj.value
  if (!key || key === 'agent' || !weapon) return
  if (skinId && !weapon.skins.some((item) => item.id === skinId)) return
  loadout.slots[key] = { weapon: weapon.slug, skin: skinId || '' }
  persist()
  const skin = skinId ? weapon.skins.find((item) => item.id === skinId) : null
  toast(skin ? `已换上 ${skin.pattern || skin.name.replace(/^.*\|\s*/, '')}` : `已更换为 ${weapon.name} · 原皮`)
  sheet.value = ''
}

function pickAgent(slug) {
  const agent = agentsBySlug.value.get(slug)
  if (!agent) return
  loadout.agent = slug
  persist()
  sheet.value = ''
  toast(`探员已更换为 ${agent.name}`)
}

function randomize() {
  if (!options.value?.weapons?.length || !agents.value.length) return
  const pick = (list) => list[Math.floor(Math.random() * list.length)]
  for (const key of SLOT_KEYS) {
    const cfg = slotMetaMap.value[key]
    const pool = options.value.weapons.filter((weapon) => cfg.categories.includes(weapon.category) && weapon.skins.length)
    const weapon = pick(pool)
    const skin = Math.random() < 0.88 ? pick(weapon.skins) : null
    loadout.slots[key] = { weapon: weapon.slug, skin: skin ? skin.id : '' }
  }
  loadout.agent = pick(agents.value).slug
  persist()
  toast('已随机搭配一套橱窗')
}

function resetDefault() {
  const def = defaultLoadout()
  loadout.agent = def.agent
  loadout.slots = def.slots
  persist()
  toast('已恢复默认搭配')
}

function skinStyle(skin) {
  return {
    borderColor: withAlpha(skin.rarity_color, 0.28),
    background: `linear-gradient(165deg, ${withAlpha(skin.rarity_color, 0.12)}, #211d1a 62%)`,
  }
}

onMounted(load)
</script>

<template>
  <view class="loadout-panel">
    <template v-if="loading">
      <view class="skeleton lo-hero-skel"></view>
      <view class="skeleton lo-row-skel"></view>
      <view class="skeleton lo-row-skel"></view>
      <view class="skeleton lo-row-skel"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">自定义数据加载失败：{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else-if="options && currentAgent">
      <view class="lo-top">
        <view class="lo-user">
          <TeamMark :name="nickname" :size="36" ring />
          <view class="lo-user-text">
            <b>{{ nickname }}</b>
            <small>我的配装橱窗 · 已选 {{ pickedCount }}/3 件皮肤</small>
          </view>
        </view>
        <view class="lo-actions">
          <button type="button" class="lo-act" @click="randomize"><AppIcon name="refresh" :size="12" /> 随机</button>
          <button type="button" class="lo-act" @click="resetDefault">默认</button>
        </view>
      </view>

      <!-- 橱窗主卡：左探员立绘 + 右三件武器皮肤 + 底部统计 -->
      <view class="showcase">
        <div class="showcase-glow"></div>
        <div class="showcase-top">
          <span class="showcase-tab">橱窗</span>
          <span class="showcase-brand">SHOWCASE · CUSTOM LOADOUT</span>
        </div>
        <div class="showcase-body">
          <button type="button" class="agent-slot" :class="`f-${currentAgent.faction}`" @click="openAgentSheet">
            <span class="agent-slot-glow"></span>
            <img class="agent-slot-img" :src="assetUrl(currentAgent.image)" :alt="currentAgent.name" />
            <span class="agent-slot-edit"><AppIcon name="edit" :size="10" /> 更换</span>
            <span class="agent-slot-info">
              <b>{{ currentAgent.name }}</b>
              <small>{{ currentAgent.faction }} 阵营 · {{ currentAgent.rarity }} · {{ currentAgent.group }}</small>
            </span>
          </button>

          <div class="gear-list">
            <button
              v-for="key in SLOT_KEYS"
              :key="key"
              type="button"
              class="gear-item"
              @click="openSlot(key)"
            >
              <span class="gear-stage">
                <img v-if="slotView(key).image" :src="assetUrl(slotView(key).image)" :alt="slotView(key).title" />
                <span v-else class="gear-empty">未装备</span>
              </span>
              <span class="gear-line"><i>◆</i><b>{{ slotView(key).title }}</b><i>◆</i></span>
              <span class="gear-sub">{{ slotView(key).sub }}</span>
              <span class="gear-edit"><AppIcon name="edit" :size="10" /> {{ slotMetaMap[key].label }}</span>
            </button>
          </div>
        </div>
        <div class="showcase-stats">
          <div class="showcase-stat">
            <b>{{ pickedCount }}</b>
            <small>已选皮肤</small>
          </div>
          <i></i>
          <div class="showcase-stat accent">
            <b>{{ cny(totalValue) }}</b>
            <small>参考总价值</small>
          </div>
          <i></i>
          <div class="showcase-stat">
            <b>{{ rarityCount }}</b>
            <small>稀有度档位</small>
          </div>
        </div>
      </view>

      <view class="lo-note">
        <AppIcon name="info" :size="11" />
        <span>{{ options.price_note || '皮肤参考估价为演示口径，非实时市场价。' }} 点击探员卡或任意武器槽即可更换，搭配自动保存在本机。</span>
      </view>

      <!-- 已选清单 -->
      <view class="lo-list">
        <div class="lo-list-head">
          <b>当前配装</b>
          <small>可选 {{ options.total_weapons }} 把武器 / {{ options.total_skins }} 款皮肤</small>
        </div>
        <button v-for="key in SLOT_KEYS" :key="key" type="button" class="lo-row" @click="openSlot(key)">
          <span class="lo-row-ic"><AppIcon :name="slotMetaMap[key].icon" :size="15" /></span>
          <span class="lo-row-text">
            <small>{{ slotMetaMap[key].label }}</small>
            <b>{{ slotView(key).title }}</b>
            <em>{{ slotView(key).sub }}</em>
          </span>
          <span v-if="slotView(key).price" class="lo-row-price">{{ cny(slotView(key).price) }}</span>
          <AppIcon name="chevron-right" :size="15" />
        </button>
      </view>
    </template>

    <!-- 选择弹层：探员 / 槽位武器与皮肤 -->
    <view v-if="sheet" class="lo-mask" @click.self="closeSheet">
      <view class="lo-sheet">
        <div class="lo-sheet-head">
          <div class="grow">
            <b>{{ sheet === 'agent' ? '选择探员' : `更换${slotMetaMap[sheet]?.label || ''}` }}</b>
            <small v-if="sheet === 'agent'">共 {{ agents.length }} 位探员，点选即换上</small>
            <small v-else>先挑武器，再挑一款皮肤；也可以保持原皮</small>
          </div>
          <button class="icon-btn" type="button" aria-label="关闭" @click="closeSheet">
            <AppIcon name="close" :size="17" />
          </button>
        </div>

        <template v-if="sheet === 'agent'">
          <div class="chips lo-chips">
            <button class="chip" :class="{ on: agentFaction === '' }" type="button" @click="agentFaction = ''">
              全部 {{ agents.length }}
            </button>
            <button class="chip" :class="{ on: agentFaction === 'T' }" type="button" @click="agentFaction = 'T'">
              T 阵营
            </button>
            <button class="chip" :class="{ on: agentFaction === 'CT' }" type="button" @click="agentFaction = 'CT'">
              CT 阵营
            </button>
          </div>
          <div class="lo-agent-grid">
            <button
              v-for="agent in filteredAgents"
              :key="agent.slug"
              type="button"
              class="lo-agent-card"
              :class="[{ on: agent.slug === loadout.agent }, `f-${agent.faction}`]"
              @click="pickAgent(agent.slug)"
            >
              <span class="lo-agent-img"><img :src="assetUrl(agent.image)" :alt="agent.name" loading="lazy" /></span>
              <b>{{ agent.name }}</b>
              <small><i :style="{ background: agent.rarity_color }"></i>{{ agent.faction }} · {{ agent.rarity }}</small>
            </button>
          </div>
        </template>

        <template v-else-if="sheetSlotCfg">
          <div class="chips lo-weapon-chips">
            <button
              v-for="weapon in slotWeapons"
              :key="weapon.slug"
              type="button"
              class="chip"
              :class="{ on: sheetWeapon === weapon.slug }"
              @click="pickWeapon(weapon.slug)"
            >
              {{ weapon.name }}<small>{{ weapon.skin_count }}</small>
            </button>
          </div>
          <template v-if="sheetWeaponObj">
            <div class="lo-picked">
              <span class="lo-picked-name">{{ sheetWeaponObj.name }} · {{ sheetWeaponObj.skin_count }} 款皮肤</span>
              <button type="button" class="lo-plain-btn" @click="equipSkin('')">
                <AppIcon name="check" :size="12" /> 保持原皮
              </button>
            </div>
            <div class="chips lo-rarity-chips">
              <button type="button" class="chip" :class="{ on: sheetRarity === '' }" @click="pickRarity('')">
                全部 {{ sheetWeaponObj.skin_count }}
              </button>
              <button
                v-for="item in sheetRarities"
                :key="item.name"
                type="button"
                class="chip"
                :class="{ on: sheetRarity === item.name }"
                @click="pickRarity(item.name)"
              >
                <i class="lo-dot" :style="{ background: item.color }"></i>{{ item.name }}<small>{{ item.count }}</small>
              </button>
            </div>
            <div v-if="sheetSkins.length" class="lo-skin-grid">
              <button
                v-for="skin in sheetSkins"
                :key="skin.id"
                type="button"
                class="lo-skin-card"
                :class="{ on: isEquipped(skin.id) }"
                :style="skinStyle(skin)"
                @click="equipSkin(skin.id)"
              >
                <span class="lo-skin-img"><img :src="assetUrl(skin.image)" :alt="skin.name" loading="lazy" /></span>
                <b>{{ skin.pattern || skin.name.replace(/^.*\|\s*/, '') }}</b>
                <span class="lo-skin-meta">
                  <i :style="{ background: skin.rarity_color }"></i>{{ skin.rarity }}
                  <small>{{ cny(skin.price) }}</small>
                </span>
              </button>
            </div>
            <view v-else class="state">该稀有度下暂无皮肤</view>
          </template>
        </template>
      </view>
    </view>
  </view>
</template>

<style scoped>
.loadout-panel { display: flex; flex-direction: column; gap: 11px; }
.lo-hero-skel { height: 300px; border-radius: 14px; }
.lo-row-skel { height: 64px; border-radius: 14px; }

.lo-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.lo-user { display: flex; align-items: center; gap: 9px; min-width: 0; }
.lo-user-text { display: flex; flex-direction: column; min-width: 0; }
.lo-user-text b { font-size: 14px; font-weight: 780; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; }
.lo-user-text small { margin-top: 2px; font-size: 9.5px; color: var(--muted); }
.lo-actions { display: flex; gap: 6px; flex: 0 0 auto; }
.lo-act { display: inline-flex; align-items: center; gap: 4px; height: 28px; padding: 0 10px; border-radius: 5px; font-size: 10.5px; font-weight: 650; color: var(--text-2); background: rgba(255, 255, 255, 0.05); border: 1px solid var(--line); }
.lo-act:active { transform: scale(0.95); background: rgba(201, 65, 11, 0.12); color: var(--accent); }

.showcase { position: relative; overflow: hidden; padding: 12px 12px; border-radius: 14px; background: linear-gradient(165deg, #342e29 0%, #231f1b 46%, #191614 100%); border: 1px solid rgba(167, 192, 212, 0.2); box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35); }
.showcase-glow { position: absolute; left: -50px; top: -70px; width: 200px; height: 200px; border-radius: 50%; background: radial-gradient(circle, rgba(159, 186, 208, 0.22), transparent 68%); pointer-events: none; }
.showcase::after { content: ""; position: absolute; right: -30px; bottom: -50px; width: 170px; height: 170px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.14), transparent 70%); pointer-events: none; }
.showcase-top { position: relative; display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.showcase-tab { display: inline-flex; align-items: center; height: 24px; padding: 0 14px; border-radius: 4px 12px 4px 12px; font-size: 11px; font-weight: 800; letter-spacing: 0.08em; color: #161311; background: #e4ecf2; }
.showcase-brand { font-size: 8px; letter-spacing: 0.16em; color: #8a9caa; }

.showcase-body { position: relative; display: flex; gap: 10px; align-items: stretch; }
.agent-slot { position: relative; flex: 0 0 120px; height: 242px; overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end; padding: 0; border-radius: 14px; text-align: left; background: linear-gradient(180deg, #343f48 0%, #2e2925 52%, #201d1a 100%); border: 1px solid rgba(178, 199, 217, 0.24); }
.agent-slot.f-T { background: linear-gradient(180deg, #392c2b 0%, #232120 52%, #171514 100%); border-color: rgba(216, 171, 93, 0.3); }
.agent-slot:active { transform: scale(0.985); }
.agent-slot-glow { position: absolute; left: 50%; top: 18px; width: 140px; height: 140px; transform: translateX(-50%); border-radius: 50%; background: radial-gradient(circle, rgba(165, 190, 210, 0.3), transparent 68%); }
.agent-slot.f-T .agent-slot-glow { background: radial-gradient(circle, rgba(216, 171, 93, 0.3), transparent 68%); }
.agent-slot-img { position: absolute; left: 50%; top: 22px; width: 172%; max-width: none; transform: translateX(-50%); filter: drop-shadow(0 8px 12px rgba(0, 0, 0, 0.5)); }
.agent-slot-edit { position: absolute; right: 6px; top: 6px; display: inline-flex; align-items: center; gap: 2px; padding: 2px 6px; border-radius: 5px; font-size: 8.5px; font-weight: 650; color: #d5e1eb; background: rgba(16, 14, 12, 0.6); border: 1px solid rgba(255, 255, 255, 0.12); }
.agent-slot-info { position: relative; display: flex; flex-direction: column; gap: 2px; padding: 28px 8px 8px; background: linear-gradient(180deg, transparent, rgba(14, 12, 11, 0.92) 44%); }
.agent-slot-info b { font-size: 11.5px; font-weight: 780; line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.agent-slot-info small { font-size: 8px; color: #9eadb9; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.gear-list { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 7px; }
.gear-item { position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px; flex: 1; padding: 4px 6px; border-radius: 13px; background: linear-gradient(160deg, rgba(255, 255, 255, 0.055), rgba(255, 255, 255, 0.015)); border: 1px solid rgba(255, 255, 255, 0.07); text-align: center; }
.gear-item:active { border-color: rgba(201, 65, 11, 0.4); background: rgba(201, 65, 11, 0.07); }
.gear-stage { display: flex; align-items: center; justify-content: center; width: 100%; height: 38px; }
.gear-stage img { max-width: 88%; max-height: 38px; object-fit: contain; filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.5)); }
.gear-empty { font-size: 9px; color: var(--muted); }
.gear-line { display: inline-flex; align-items: center; gap: 4px; max-width: 100%; }
.gear-line i { font-size: 6px; font-style: normal; color: #b1c4d4; opacity: 0.85; }
.gear-line b { font-size: 10.5px; font-weight: 760; color: #f6f8fa; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.gear-sub { font-size: 8px; color: #93a3b1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.gear-edit { position: absolute; right: 5px; top: 5px; display: inline-flex; align-items: center; gap: 2px; padding: 1px 5px; border-radius: 5px; font-size: 7.5px; color: #c5d3de; background: rgba(16, 14, 12, 0.55); border: 1px solid rgba(255, 255, 255, 0.1); }

.showcase-stats { position: relative; display: flex; align-items: center; justify-content: space-around; margin-top: 12px; padding-top: 11px; border-top: 1px solid rgba(255, 255, 255, 0.08); }
.showcase-stat { display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 0; flex: 1; }
.showcase-stat b { font-size: 18px; font-weight: 850; line-height: 1.1; letter-spacing: -0.01em; font-variant-numeric: tabular-nums; color: #f4f7f9; }
.showcase-stat.accent b { color: #f9b195; font-size: 17px; }
.showcase-stat small { font-size: 8.5px; color: #93a3b1; }
.showcase-stats > i { width: 1px; height: 26px; background: rgba(255, 255, 255, 0.09); flex: 0 0 auto; }

.lo-note { display: flex; align-items: flex-start; gap: 5px; padding: 0 3px; font-size: 9px; line-height: 1.55; color: #64798a; }

.lo-list { display: flex; flex-direction: column; gap: 7px; }
.lo-list-head { display: flex; align-items: baseline; justify-content: space-between; padding: 0 2px; }
.lo-list-head b { font-size: 12.5px; font-weight: 760; }
.lo-list-head small { font-size: 9px; color: var(--muted); }
.lo-row { display: flex; align-items: center; gap: 9px; width: 100%; padding: 9px 10px; border-radius: 14px; background: linear-gradient(160deg, #2a2622, #1e1b18); border: 1px solid var(--line); text-align: left; }
.lo-row:active { border-color: rgba(201, 65, 11, 0.34); }
.lo-row-ic { display: flex; align-items: center; justify-content: center; flex: 0 0 auto; width: 32px; height: 32px; border-radius: 10px; background: rgba(201, 65, 11, 0.1); color: var(--accent); }
.lo-row-text { display: flex; flex-direction: column; gap: 1px; flex: 1; min-width: 0; }
.lo-row-text small { font-size: 8.5px; color: var(--muted); }
.lo-row-text b { font-size: 12px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lo-row-text em { font-style: normal; font-size: 9px; color: #93a3b1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lo-row-price { flex: 0 0 auto; font-size: 11px; font-weight: 760; color: #f9b195; font-variant-numeric: tabular-nums; }

.lo-mask { position: fixed; inset: 0; z-index: 95; display: flex; align-items: flex-end; justify-content: center; background: rgba(8, 7, 6, 0.74); backdrop-filter: blur(4px); }
.lo-sheet { width: 100%; max-width: 480px; max-height: 84vh; overflow-y: auto; padding: 14px 14px calc(18px + env(safe-area-inset-bottom)); border-radius: 14px 14px 0 0; background: linear-gradient(175deg, #2d2823 0%, #1c1917 46%, #141210 100%); border-top: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 -20px 50px rgba(0, 0, 0, 0.6); }
.lo-sheet-head { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 10px; }
.lo-sheet-head b { display: block; font-size: 15px; font-weight: 800; }
.lo-sheet-head small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); }

.lo-chips { margin-bottom: 9px; }
.lo-chips .chip { flex: 0 0 auto; }
.lo-weapon-chips { margin-bottom: 9px; }
.lo-weapon-chips .chip { display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; padding: 6px 10px; font-size: 11px; }
.lo-weapon-chips .chip small { font-size: 8.5px; opacity: 0.6; }
.lo-picked { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; padding: 8px 10px; border-radius: 12px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.05); }
.lo-picked-name { font-size: 11px; font-weight: 700; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lo-plain-btn { display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; height: 28px; padding: 0 10px; border-radius: 5px; font-size: 10.5px; font-weight: 700; color: var(--accent); background: rgba(201, 65, 11, 0.12); border: 1px solid rgba(201, 65, 11, 0.28); }
.lo-rarity-chips { flex-wrap: wrap; overflow: visible; row-gap: 5px; margin-bottom: 10px; }
.lo-rarity-chips .chip { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; font-size: 10px; }
.lo-dot { width: 6px; height: 6px; border-radius: 50%; }
.lo-skin-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; }
.lo-skin-card { display: flex; flex-direction: column; gap: 2px; padding: 6px 7px 8px; border-radius: 14px; border: 1px solid var(--line); text-align: left; }
.lo-skin-card.on { box-shadow: 0 0 0 1.5px var(--accent) inset; border-color: var(--accent); }
.lo-skin-card:active { transform: scale(0.98); }
.lo-skin-img { display: flex; align-items: center; justify-content: center; height: 74px; margin-bottom: 2px; }
.lo-skin-img img { max-width: 100%; max-height: 72px; object-fit: contain; filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.5)); }
.lo-skin-card b { font-size: 11px; font-weight: 740; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lo-skin-meta { display: flex; align-items: center; gap: 4px; font-size: 8.5px; color: var(--muted); }
.lo-skin-meta i { width: 6px; height: 6px; border-radius: 50%; flex: 0 0 auto; }
.lo-skin-meta small { margin-left: auto; font-size: 9.5px; font-weight: 750; color: #f9b195; font-variant-numeric: tabular-nums; }

.lo-agent-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
.lo-agent-card { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 6px; border-radius: 13px; background: linear-gradient(165deg, #2b2622, #1e1b18); border: 1px solid var(--line); text-align: left; }
.lo-agent-card.f-T { border-color: rgba(216, 171, 93, 0.18); }
.lo-agent-card.f-CT { border-color: rgba(144, 175, 201, 0.18); }
.lo-agent-card.on { border-color: var(--accent); box-shadow: none; }
.lo-agent-card:active { transform: scale(0.98); }
.lo-agent-img { display: flex; align-items: flex-end; justify-content: center; width: 100%; height: 74px; margin-bottom: 3px; border-radius: 9px; background: radial-gradient(ellipse at 50% 86%, rgba(144, 175, 201, 0.18), transparent 72%); }
.lo-agent-card.f-T .lo-agent-img { background: radial-gradient(ellipse at 50% 86%, rgba(216, 171, 93, 0.18), transparent 72%); }
.lo-agent-img img { max-width: 100%; max-height: 70px; object-fit: contain; }
.lo-agent-card b { font-size: 10.5px; font-weight: 720; line-height: 1.25; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 26px; }
.lo-agent-card small { display: inline-flex; align-items: center; gap: 3px; font-size: 8px; color: var(--muted); }
.lo-agent-card small i { width: 5px; height: 5px; border-radius: 50%; }
</style>
