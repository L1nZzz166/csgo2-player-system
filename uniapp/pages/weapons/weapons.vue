<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import LoadoutPanel from '../../components/LoadoutPanel.vue'
import { assetUrl, getAgents, getWeapons } from '../../api/request'
import { SIDE_LABELS, SORT_OPTIONS, cny, money, pct, tierClass, withAlpha } from '../../utils/weapons'
import { syncQuery } from '../../utils/route'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const mode = ref(['agents', 'custom'].includes(props.query.mode) ? props.query.mode : 'weapons')

// ---------- 武器 ----------
const loading = ref(true)
const error = ref('')
const all = ref([])
const categories = ref([])
const meta = ref({})
const category = ref(props.query.category || '')
const sort = ref(SORT_OPTIONS.some((item) => item.value === props.query.sort) ? props.query.sort : 'default')
const sortOpen = ref(false)
const customKey = ref(0)

// ---------- 探员 ----------
const agents = ref([])
const agentMeta = ref({})
const agentFactions = ref([])
const agentRarities = ref([])
const agentLoaded = ref(false)
const agentsLoading = ref(false)
const agentsError = ref('')
const faction = ref(['T', 'CT'].includes(props.query.faction) ? props.query.faction : '')
const rarity = ref('')

const sortLabel = computed(() => SORT_OPTIONS.find((item) => item.value === sort.value)?.label || '默认')
const topUsage = computed(() => Math.max(0.1, ...all.value.map((item) => Number(item.usage) || 0)))

const headerTitle = computed(() => (mode.value === 'agents' ? '探员' : mode.value === 'custom' ? '自定义橱窗' : '武器库'))
const headerSub = computed(() => {
  if (mode.value === 'agents') {
    return `CS2 全部 ${agentMeta.value.all_total || 63} 位探员 · T 阵营 ${agentMeta.value.t_count ?? 34} / CT 阵营 ${agentMeta.value.ct_count ?? 29}`
  }
  if (mode.value === 'custom') {
    return '自由搭配探员、武器与皮肤，生成自己的游戏橱窗'
  }
  return `CS2 全部 ${meta.value.all_total || 55} 把武器（含 ${meta.value.knife_total || 20} 把匕首）· ${meta.value.skin_total || 2152} 款皮肤`
})

const list = computed(() => {
  let rows = all.value.slice()
  if (category.value) rows = rows.filter((item) => item.category === category.value)
  const byUsage = (a, b) => Number(b.usage) - Number(a.usage)
  if (sort.value === 'price') rows.sort((a, b) => Number(a.price <= 0) - Number(b.price <= 0) || Number(a.price) - Number(b.price) || byUsage(a, b))
  else if (sort.value === 'damage') rows.sort((a, b) => Number(b.damage) - Number(a.damage) || byUsage(a, b))
  else if (sort.value === 'rpm') rows.sort((a, b) => Number(b.rpm) - Number(a.rpm) || byUsage(a, b))
  else rows.sort(byUsage)
  return rows
})

const agentList = computed(() => {
  let rows = agents.value.slice()
  if (faction.value) rows = rows.filter((item) => item.faction === faction.value)
  if (rarity.value) rows = rows.filter((item) => item.rarity === rarity.value)
  return rows
})

const activeCategoryLabel = computed(() => categories.value.find((item) => item.key === category.value)?.label || '全部')
const activeFactionLabel = computed(() => (faction.value === 'T' ? 'T 阵营' : faction.value === 'CT' ? 'CT 阵营' : '全部探员'))

function open(weapon) {
  nav(`/pages/weapon/weapon?slug=${weapon.slug}`)
}

function openAgent(agent) {
  nav(`/pages/agent/agent?slug=${agent.slug}`)
}

function pickSort(value) {
  sort.value = value
  sortOpen.value = false
}

function usageWidth(weapon) {
  const top = topUsage.value || 1
  return `${Math.max(4, Math.round((Number(weapon.usage) / top) * 100))}%`
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await getWeapons({ sort: 'usage' })
    all.value = data.list || []
    categories.value = data.categories || []
    meta.value = { ...data }
    if (category.value && !categories.value.some((item) => item.key === category.value)) category.value = ''
  } catch (err) {
    error.value = err?.message || '武器数据加载失败'
    all.value = []
  } finally {
    loading.value = false
  }
}

async function loadAgents() {
  agentsLoading.value = true
  agentsError.value = ''
  try {
    const data = await getAgents({ sort: 'default' })
    agents.value = data.list || []
    agentFactions.value = data.factions || []
    agentRarities.value = data.rarities || []
    agentMeta.value = { ...data }
    agentLoaded.value = true
    if (rarity.value && !agentRarities.value.some((item) => item.name === rarity.value)) rarity.value = ''
  } catch (err) {
    agentsError.value = err?.message || '探员数据加载失败'
    agents.value = []
  } finally {
    agentsLoading.value = false
  }
}

function switchMode(next) {
  if (mode.value === next) return
  mode.value = next
  sortOpen.value = false
  if (next === 'agents' && !agentLoaded.value) loadAgents()
}

function refresh() {
  sortOpen.value = false
  if (mode.value === 'agents') loadAgents()
  else if (mode.value === 'custom') customKey.value += 1
  else load()
}

// 标签 / 筛选同步到地址栏：进入武器、探员详情再返回仍停在原来的分栏
function syncUrl() {
  syncQuery('/pages/weapons/weapons', {
    mode: mode.value === 'weapons' ? '' : mode.value,
    category: category.value,
    sort: sort.value === 'default' ? '' : sort.value,
    faction: faction.value,
    rarity: rarity.value,
  })
}
watch([mode, category, sort, faction, rarity], syncUrl)

onMounted(() => {
  syncUrl()
  load()
  if (mode.value === 'agents') loadAgents()
})
</script>

<template>
  <view class="page weapons-page">
    <header class="page-head">
      <div class="page-head-text">
        <h1>{{ headerTitle }}</h1>
        <p>{{ headerSub }}</p>
      </div>
      <div class="page-head-extra">
        <button class="icon-btn" type="button" aria-label="刷新" @click="refresh">
          <AppIcon name="refresh" :size="17" />
        </button>
      </div>
    </header>

    <div class="segmented mode-seg">
      <button type="button" :class="{ on: mode === 'weapons' }" @click="switchMode('weapons')">
        <AppIcon name="weapon" :size="13" /> 武器 <small>{{ meta.all_total || 55 }}</small>
      </button>
      <button type="button" :class="{ on: mode === 'agents' }" @click="switchMode('agents')">
        <AppIcon name="user" :size="14" /> 探员 <small>{{ agentMeta.all_total || 63 }}</small>
      </button>
      <button type="button" :class="{ on: mode === 'custom' }" @click="switchMode('custom')">
        <AppIcon name="star" :size="13" /> 自定义
      </button>
    </div>

    <!-- ================= 武器 ================= -->
    <template v-if="mode === 'weapons'">
      <view class="wp-hero">
        <div class="wp-hero-glow"></div>
        <div class="wp-hero-kicker">WEAPON DATABASE · CS2</div>
        <h2>CS2 武器</h2>
        <p>并列对比 35 把枪械的价格、射速、弹匣和伤害，同时收录 20 把匕首与全部皮肤。点进任意武器查看详细数值、使用率与皮肤，或切到「自定义」搭配自己的橱窗。</p>
        <div class="wp-hero-meta">
          <span><b>{{ meta.all_total || 55 }}</b> 把武器</span>
          <i></i>
          <span><b>{{ meta.skin_total || 2152 }}</b> 款皮肤</span>
          <i></i>
          <span>更新于 {{ meta.updated || '—' }}</span>
        </div>
      </view>

      <template v-if="loading">
        <view class="skeleton tool-skeleton"></view>
        <view v-for="n in 6" :key="n" class="skeleton row-skeleton"></view>
      </template>

      <view v-else-if="error" class="state error">
        <AppIcon name="info" :size="24" />
        <view style="margin-top: 6px">{{ error }}</view>
        <button class="btn primary small" type="button" @click="load">重试</button>
      </view>

      <template v-else>
        <!-- 排序 -->
        <div class="wp-toolbar">
          <div class="sort-wrap">
            <button class="sort-btn" :class="{ open: sortOpen }" type="button" @click="sortOpen = !sortOpen">
              <span>{{ sortLabel }}</span>
              <AppIcon name="chevron-down" :size="14" />
            </button>
            <view v-if="sortOpen" class="sort-menu">
              <button
                v-for="item in SORT_OPTIONS"
                :key="item.value"
                class="sort-option"
                :class="{ on: sort === item.value }"
                type="button"
                @click="pickSort(item.value)"
              >
                {{ item.label }}
                <AppIcon v-if="sort === item.value" name="check" :size="14" />
              </button>
            </view>
          </div>
          <span class="wp-count">共 <b>{{ list.length }}</b> 把 · {{ activeCategoryLabel }}</span>
        </div>

        <!-- 分类 -->
        <div class="chips wp-cats">
          <button
            v-for="item in categories"
            :key="item.key"
            class="chip"
            :class="{ on: category === item.key }"
            type="button"
            @click="category = item.key"
          >
            {{ item.label }}<small>{{ item.count }}</small>
          </button>
        </div>

        <!-- 武器列表（含匕首） -->
        <view v-if="list.length" class="w-list">
          <button
            v-for="weapon in list"
            :key="weapon.slug"
            class="w-row"
            :class="{ knife: weapon.category === 'knife' }"
            type="button"
            @click="open(weapon)"
          >
            <span class="w-thumb">
              <img :src="assetUrl(weapon.image)" :alt="weapon.name" loading="lazy" />
            </span>
            <span class="w-mid">
              <span class="w-name-line">
                <b>{{ weapon.name }}</b>
                <em v-if="weapon.category === 'knife'" class="tier-pill knife-pill">匕首</em>
                <em v-else class="tier-pill" :class="tierClass(weapon.tier)">{{ weapon.tier }}</em>
              </span>
              <span class="w-sub">{{ weapon.name_en }} · {{ weapon.category === 'knife' ? '近战武器 · 双方通用' : (SIDE_LABELS[weapon.side] || weapon.side_label) }}</span>
              <span v-if="weapon.category === 'knife'" class="w-usage knife-meta">
                <small>皮肤 {{ weapon.skin_count }} 款 · 参考估价 {{ cny(weapon.price_min) }} 起</small>
              </span>
              <span v-else class="w-usage">
                <i class="w-usage-track"><em :style="{ width: usageWidth(weapon) }"></em></i>
                <small>使用率 {{ pct(weapon.usage) }}</small>
              </span>
            </span>
            <span v-if="weapon.category === 'knife'" class="w-stats">
              <span class="w-stat"><small>皮肤</small><b>{{ weapon.skin_count }} 款</b></span>
              <span class="w-stat"><small>估价</small><b>{{ cny(weapon.price_min) }}</b></span>
              <span class="w-stat"><small>最高</small><b>{{ cny(weapon.price_max) }}</b></span>
            </span>
            <span v-else class="w-stats">
              <span class="w-stat"><small>价格</small><b>{{ money(weapon.price) }}</b></span>
              <span class="w-stat"><small>射速</small><b>{{ weapon.rpm || '—' }}</b></span>
              <span class="w-stat"><small>头部</small><b>{{ weapon.headshot }}</b></span>
            </span>
          </button>
        </view>
        <view v-else class="state">该分类下暂无武器</view>

        <div class="wp-foot">
          <div>点进武器可查看数值、使用率与皮肤；射速单位为 RPM，头部为无护甲爆头伤害。匕首（20 把）为近战武器，没有购买价格与枪械数值，按人气顺序排在枪械之后。</div>
          <div class="wp-foot-src">武器 / 皮肤数据：ByMykel/CSGO-API · 数值：GameGrids CS2 · 使用率为职业赛场公开统计整理（演示口径）· 皮肤参考估价（人民币）为演示口径，非实时市场价</div>
        </div>
      </template>
    </template>

    <!-- ================= 探员 ================= -->
    <template v-else-if="mode === 'agents'">
      <view class="wp-hero agent-hero">
        <div class="wp-hero-glow agent-glow"></div>
        <div class="wp-hero-kicker">AGENT COLLECTION · T / CT</div>
        <h2>CS2 探员</h2>
        <p>按 T 与 CT 两大阵营浏览全部探员，点进查看所属组织、稀有度与背景故事。</p>
        <div class="wp-hero-meta">
          <span><b>{{ agentMeta.all_total || 63 }}</b> 位探员</span>
          <i></i>
          <span class="meta-t">T 阵营 <b>{{ agentMeta.t_count ?? 34 }}</b></span>
          <i></i>
          <span class="meta-ct">CT 阵营 <b>{{ agentMeta.ct_count ?? 29 }}</b></span>
        </div>
      </view>

      <view v-if="agentsLoading && !agentLoaded" class="agent-grid">
        <view v-for="n in 4" :key="n" class="skeleton agent-skeleton"></view>
      </view>

      <view v-else-if="agentsError" class="state error">
        <AppIcon name="info" :size="24" />
        <view style="margin-top: 6px">{{ agentsError }}</view>
        <button class="btn primary small" type="button" @click="loadAgents">重试</button>
      </view>

      <template v-else>
        <!-- 阵营切换：全部 / T / CT -->
        <div class="faction-tabs">
          <button
            v-for="item in agentFactions"
            :key="item.key"
            class="faction-tab"
            :class="[{ on: faction === item.key }, item.key ? `f-${item.key}` : 'f-all']"
            type="button"
            @click="faction = item.key"
          >
            <span class="ft-label">{{ item.key ? `${item.key} 阵营` : '全部' }}</span>
            <span class="ft-name">{{ item.key === 'T' ? '恐怖分子' : item.key === 'CT' ? '反恐精英' : 'T / CT' }}</span>
            <span class="ft-count">{{ item.count }} 位</span>
          </button>
        </div>

        <div class="agent-toolbar">
          <span class="wp-count">共 <b>{{ agentList.length }}</b> 位 · {{ activeFactionLabel }}</span>
        </div>

        <div class="chips agent-rarities">
          <button class="chip rarity-chip" :class="{ on: rarity === '' }" type="button" @click="rarity = ''">
            全部稀有度
          </button>
          <button
            v-for="item in agentRarities"
            :key="item.name"
            class="chip rarity-chip"
            :class="{ on: rarity === item.name }"
            type="button"
            @click="rarity = item.name"
          >
            <i class="rarity-dot" :style="{ background: item.color }"></i>{{ item.name }}<small>{{ item.count }}</small>
          </button>
        </div>

        <!-- 探员网格 -->
        <view v-if="agentList.length" class="agent-grid">
          <button
            v-for="agent in agentList"
            :key="agent.slug"
            class="agent-card"
            :class="`f-${agent.faction}`"
            type="button"
            @click="openAgent(agent)"
          >
            <span class="agent-stage">
              <span class="agent-faction">{{ agent.faction }}</span>
              <img :src="assetUrl(agent.image)" :alt="agent.name" loading="lazy" />
            </span>
            <span class="agent-body">
              <b class="agent-name">{{ agent.name }}</b>
              <span class="agent-group">{{ agent.group }}</span>
              <span class="agent-foot">
                <span class="agent-rarity" :style="{ color: agent.rarity_color, background: withAlpha(agent.rarity_color, 0.14) }">{{ agent.rarity }}</span>
                <span class="agent-faction-name">{{ agent.faction_name }}</span>
              </span>
            </span>
          </button>
        </view>
        <view v-else class="state">该筛选下暂无探员</view>

        <div class="wp-foot">
          <div>点击探员可查看所属阵营、组织、稀有度与背景故事。</div>
          <div class="wp-foot-src">探员名称、中文描述与头像：ByMykel/CSGO-API · T 阵营（恐怖分子）{{ agentMeta.t_count ?? 34 }} 位 / CT 阵营（反恐精英）{{ agentMeta.ct_count ?? 29 }} 位</div>
        </div>
      </template>
    </template>

    <!-- ================= 自定义橱窗 ================= -->
    <LoadoutPanel v-else :key="customKey" />
  </view>
</template>

<style scoped>
.weapons-page { padding-top: env(safe-area-inset-top); }
.weapons-page .page-head { margin-bottom: 10px; }

.mode-seg { margin-bottom: 12px; padding: 4px; }
.mode-seg button { display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 34px; font-size: 12px; font-weight: 650; }
.mode-seg button small { font-size: 9.5px; opacity: 0.6; font-weight: 600; }
.mode-seg button.on { color: var(--accent); background: rgba(201, 65, 11, 0.13); box-shadow: none; font-weight: 700; }
.mode-seg button.on small { opacity: 0.75; }

.wp-hero { position: relative; overflow: hidden; padding: 16px 16px 14px; margin-bottom: 12px; border-radius: 14px; background: linear-gradient(155deg, #2d2823 0%, #1c1917 62%, #171513 100%); border: 1px solid var(--line); }
.wp-hero-glow { position: absolute; right: -40px; top: -60px; width: 180px; height: 180px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.22), transparent 68%); pointer-events: none; }
.wp-hero-kicker { position: relative; font-size: 9.5px; font-weight: 700; letter-spacing: 0.16em; color: var(--accent); }
.wp-hero h2 { position: relative; margin: 5px 0 0; font-size: 26px; font-weight: 850; letter-spacing: -0.01em; line-height: 1.1; background: linear-gradient(100deg, #ffffff 10%, #fbcebd 62%, #e09a7e 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
.wp-hero p { position: relative; margin: 8px 0 0; max-width: 300px; font-size: 12px; line-height: 1.6; color: var(--text-2); }
.wp-hero-meta { position: relative; display: flex; align-items: center; gap: 8px; margin-top: 11px; font-size: 10.5px; color: var(--muted); }
.wp-hero-meta b { color: var(--text); font-weight: 750; font-variant-numeric: tabular-nums; }
.wp-hero-meta i { width: 3px; height: 3px; border-radius: 50%; background: #4b5b68; }
.wp-hero-meta .meta-t b { color: #d8ab5d; }
.wp-hero-meta .meta-ct b { color: #9bb7ce; }

.agent-hero { background: linear-gradient(155deg, #2d2926 0%, #221e1b 55%, #181614 100%); }
.agent-glow { background: radial-gradient(circle, rgba(216, 171, 93, 0.22), transparent 68%); }
.agent-hero .wp-hero-kicker { color: #d8ab5d; }
.agent-hero h2 { background: linear-gradient(100deg, #ffffff 8%, #f0dab5 55%, #e3bc78 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }

.wp-toolbar { position: relative; z-index: 20; display: flex; align-items: center; justify-content: space-between; margin: 2px 0 4px; }
.sort-wrap { position: relative; }
.sort-btn { display: inline-flex; align-items: center; gap: 7px; height: 34px; padding: 0 12px; border-radius: 11px; font-size: 12.5px; font-weight: 650; color: var(--text); background: var(--panel-2); border: 1px solid var(--line-strong); transition: border-color 0.16s, background 0.16s; }
.sort-btn.open { border-color: rgba(201, 65, 11, 0.5); background: rgba(201, 65, 11, 0.1); color: var(--accent); }
.sort-btn .app-icon { transition: transform 0.18s; }
.sort-btn.open .app-icon { transform: rotate(180deg); }
.sort-menu { position: absolute; left: 0; top: 40px; z-index: 30; min-width: 176px; padding: 6px; border-radius: 14px; background: rgba(36, 32, 29, 0.98); border: 1px solid var(--line-strong); box-shadow: 0 18px 40px rgba(0, 0, 0, 0.5); backdrop-filter: blur(16px); }
.sort-option { display: flex; align-items: center; justify-content: space-between; gap: 10px; width: 100%; padding: 9px 10px; border-radius: 9px; font-size: 12px; color: var(--text-2); text-align: left; }
.sort-option.on { color: var(--accent); background: rgba(201, 65, 11, 0.1); font-weight: 700; }
.sort-option:active { background: rgba(255, 255, 255, 0.06); }
.wp-count { font-size: 11px; color: var(--muted); white-space: nowrap; }
.wp-count b { color: var(--text); font-weight: 750; }

.wp-cats { margin: 8px 0 11px; }
.wp-cats .chip { display: inline-flex; align-items: center; gap: 4px; padding: 6px 11px; font-size: 11.5px; }
.wp-cats .chip small { font-size: 9px; opacity: 0.65; font-weight: 600; }
.wp-cats .chip.on small { opacity: 0.8; }

.w-list { display: flex; flex-direction: column; gap: 9px; }
.w-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 11px 10px 10px;
  border-radius: 14px;
  background: linear-gradient(150deg, #2b2723 0%, #1f1c19 70%, #1c1916 100%);
  border: 1px solid var(--line);
  text-align: left;
  transition: transform 0.15s, border-color 0.15s;
}
.w-row:active { transform: scale(0.985); border-color: rgba(201, 65, 11, 0.32); }
.w-thumb { display: flex; align-items: center; justify-content: center; flex: 0 0 auto; width: 94px; height: 66px; padding: 5px 4px; border-radius: 12px; background: radial-gradient(ellipse at 50% 62%, rgba(100, 122, 140, 0.22), rgba(14, 12, 11, 0.5) 74%); border: 1px solid rgba(255, 255, 255, 0.045); }
.w-thumb img { max-width: 100%; max-height: 100%; object-fit: contain; filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.45)); }
.w-mid { display: flex; flex-direction: column; flex: 1; min-width: 0; }
.w-name-line { display: flex; align-items: center; gap: 6px; }
.w-name-line b { font-size: 14.5px; font-weight: 780; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tier-pill { display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto; min-width: 18px; height: 16px; padding: 0 4px; border-radius: 5px; font-size: 9px; font-weight: 850; font-style: normal; color: #1a1715; background: #90a1af; }
.tier-pill.tier-s { background: #ebcf9e; }
.tier-pill.tier-a { background: #eaa184; }
.tier-pill.tier-b { background: #c5d5e3; }
.tier-pill.tier-c { background: #718799; color: #12100f; }
.tier-pill.knife-pill { padding: 0 6px; background: #ebcf9e; }
.w-row.knife { background: linear-gradient(150deg, #2f2b28 0%, #231f1c 62%, #1a1816 100%); }
.knife-meta { margin-top: 7px; }
.knife-meta small { flex: 1; font-size: 9px; color: #acbbc7; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-variant-numeric: tabular-nums; }
.w-sub { margin-top: 2px; font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.w-usage { display: flex; align-items: center; gap: 6px; margin-top: 7px; }
.w-usage-track { flex: 1; height: 3px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.w-usage-track em { display: block; height: 100%; border-radius: 5px; background: #933915; }
.w-usage small { flex: 0 0 auto; font-size: 9px; color: #95a5b2; font-variant-numeric: tabular-nums; }
.w-stats { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; flex: 0 0 auto; min-width: 66px; }
.w-stat { display: flex; align-items: baseline; justify-content: flex-end; gap: 5px; white-space: nowrap; }
.w-stat small { font-size: 9px; color: var(--muted); }
.w-stat b { font-size: 11px; font-weight: 750; color: var(--text); font-variant-numeric: tabular-nums; }
.w-stat:first-child b { color: var(--accent); }

/* 探员：阵营切换 */
.faction-tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 10px; }
.faction-tab { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 9px 10px 8px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); text-align: left; transition: all 0.16s; }
.faction-tab:active { transform: scale(0.97); }
.ft-label { font-size: 12px; font-weight: 760; }
.ft-name { font-size: 9px; color: var(--muted); }
.ft-count { margin-top: 3px; font-size: 9.5px; color: #7b8fa0; font-variant-numeric: tabular-nums; }
.faction-tab.on { border-color: rgba(201, 65, 11, 0.45); background: linear-gradient(165deg, rgba(201, 65, 11, 0.14), #1d1a17 75%); }
.faction-tab.on .ft-label { color: var(--accent); }
.faction-tab.f-T.on { border-color: rgba(216, 171, 93, 0.52); background: linear-gradient(165deg, rgba(216, 171, 93, 0.17), #201c19 75%); box-shadow: 0 6px 16px rgba(216, 171, 93, 0.1); }
.faction-tab.f-T.on .ft-label { color: #d8ab5d; }
.faction-tab.f-CT.on { border-color: rgba(144, 175, 201, 0.52); background: linear-gradient(165deg, rgba(144, 175, 201, 0.17), #201c19 75%); box-shadow: 0 6px 16px rgba(144, 175, 201, 0.1); }
.faction-tab.f-CT.on .ft-label { color: #9bb7ce; }

.agent-toolbar { display: flex; align-items: center; justify-content: flex-end; margin: -2px 1px 8px; }
.agent-rarities { flex-wrap: wrap; overflow: visible; row-gap: 6px; margin-bottom: 11px; }
.agent-rarities .rarity-chip { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; font-size: 10px; }
.agent-rarities .rarity-chip small { font-size: 8.5px; opacity: 0.6; font-weight: 600; }
.rarity-dot { width: 6px; height: 6px; border-radius: 50%; }

/* 探员网格 */
.agent-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.agent-card { display: flex; flex-direction: column; overflow: hidden; padding: 0; border-radius: 14px; border: 1px solid var(--line); background: linear-gradient(165deg, #2b2723, #1e1b18); text-align: left; transition: transform 0.15s, border-color 0.15s; }
.agent-card:active { transform: scale(0.975); }
.agent-card.f-T { border-color: rgba(216, 171, 93, 0.2); }
.agent-card.f-CT { border-color: rgba(144, 175, 201, 0.2); }
.agent-card.f-T:active { border-color: rgba(216, 171, 93, 0.55); }
.agent-card.f-CT:active { border-color: rgba(144, 175, 201, 0.55); }
.agent-stage { position: relative; display: flex; align-items: flex-end; justify-content: center; height: 128px; padding: 8px 8px 0; background: radial-gradient(ellipse at 50% 84%, rgba(144, 175, 201, 0.2), transparent 72%); }
.agent-card.f-T .agent-stage { background: radial-gradient(ellipse at 50% 84%, rgba(216, 171, 93, 0.2), transparent 72%); }
.agent-stage img { max-width: 100%; max-height: 120px; object-fit: contain; filter: drop-shadow(0 8px 10px rgba(0, 0, 0, 0.45)); }
.agent-faction { position: absolute; left: 8px; top: 8px; z-index: 2; display: inline-flex; align-items: center; justify-content: center; height: 18px; padding: 0 7px; border-radius: 6px; font-size: 9.5px; font-weight: 850; letter-spacing: 0.04em; color: #1a1715; background: #9bb7ce; }
.agent-card.f-T .agent-faction { background: #d8ab5d; }
.agent-body { display: flex; flex-direction: column; gap: 2px; padding: 7px 10px 10px; }
.agent-name { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 32px; font-size: 12.5px; font-weight: 760; line-height: 1.3; }
.agent-group { font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.agent-foot { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-top: 4px; }
.agent-rarity { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 5px; font-size: 8.5px; font-weight: 700; }
.agent-faction-name { font-size: 8.5px; color: #627788; white-space: nowrap; }
.agent-skeleton { height: 200px; border-radius: 14px; }

.tool-skeleton { height: 34px; width: 120px; border-radius: 11px; margin-bottom: 10px; }
.row-skeleton { height: 88px; margin-bottom: 9px; border-radius: 14px; }

.wp-foot { padding: 16px 4px 6px; font-size: 9.5px; line-height: 1.65; color: #627788; text-align: center; }
.wp-foot-src { margin-top: 4px; color: #516270; }
</style>
