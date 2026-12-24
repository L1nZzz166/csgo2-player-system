<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import RelatedBar from '../../components/RelatedBar.vue'
import { assetUrl, getWeapon } from '../../api/request'
import { SIDE_LABELS, cny, floatText, money, pct, tierClass, trim, withAlpha } from '../../utils/weapons'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const slug = computed(() => props.query.slug || 'ak-47')
const loading = ref(true)
const error = ref('')
const weapon = ref(null)
const rarity = ref('')
const selectedSkin = ref(null)
const related = computed(() => {
  const w = weapon.value
  const items = [{ label: '拿去自定义橱窗搭配', desc: '把这把武器放进你的展示橱窗', icon: 'sparkles', to: '/pages/weapons/weapons?mode=custom', hot: true }]
  if (w?.category) items.push({ label: `同类${w.category_label || '武器'}`, desc: '对比同类别武器的伤害、射速与价格', icon: 'weapon', to: `/pages/weapons/weapons?category=${w.category}` })
  items.push({ label: '全部武器库', desc: '55 把武器与全部皮肤', icon: 'list', to: '/pages/weapons/weapons' })
  return items
})

const RING_CIRCUMFERENCE = 2 * Math.PI * 34

const isKnife = computed(() => weapon.value?.category === 'knife')
const avgPrice = computed(() => {
  const list = weapon.value?.skins || []
  if (!list.length) return 0
  return Math.round(list.reduce((sum, skin) => sum + Number(skin.price || 0), 0) / list.length)
})

const skins = computed(() => {
  const list = weapon.value?.skins || []
  if (!rarity.value) return list
  return list.filter((skin) => skin.rarity === rarity.value)
})

const ringArc = computed(() => {
  const usage = Number(weapon.value?.usage || 0)
  return (RING_CIRCUMFERENCE * Math.min(1, usage / 50)).toFixed(1)
})

const statBars = computed(() => {
  const w = weapon.value
  if (!w) return []
  return [
    { label: '基础伤害', value: w.damage, max: 115, text: String(w.damage), color: '#ee846a' },
    { label: '爆头伤害', value: w.headshot, max: 460, text: String(w.headshot), color: '#d9ad62' },
    { label: '射速 RPM', value: w.rpm, max: 870, text: w.rpm ? String(w.rpm) : '—', color: '#80a3c0' },
    { label: '护甲穿透', value: w.armor_pen, max: 100, text: `${trim(w.armor_pen)}%`, color: '#c9410b' },
    { label: '弹匣容量', value: w.magazine, max: 100, text: `${w.magazine} 发`, color: '#dec5a7' },
    { label: '移动速度', value: w.move_speed, max: 250, text: `${w.move_speed} u/s`, color: '#d16a41' },
  ]
})

const extraStats = computed(() => {
  const w = weapon.value
  if (!w) return []
  return [
    { label: '爆头倍率', value: `×${trim(w.headshot_mult)}` },
    { label: '换弹时间', value: w.reload ? `${trim(w.reload)}s` : '—' },
    { label: '备弹', value: String(w.reserve ?? 0) },
    { label: '击杀奖励', value: money(w.kill_reward) },
    { label: '阵营', value: w.side_label },
    { label: '等级', value: `${w.tier} 级` },
  ]
})

function barPct(value, max) {
  const number = Number(value || 0)
  if (!number) return 3
  return Math.max(4, Math.min(100, Math.round((number / max) * 100)))
}

function usageWidth(value) {
  const top = Number(weapon.value?.usage_top?.[0]?.usage || 1)
  return `${Math.max(4, Math.round((Number(value) / top) * 100))}%`
}

function goWeapon(item) {
  if (!item || item.slug === slug.value) return
  selectedSkin.value = null
  nav(`/pages/weapon/weapon?slug=${item.slug}`)
}

function openSkin(skin) {
  selectedSkin.value = skin
}

function closeSkin() {
  selectedSkin.value = null
}

function rarityStyle(skin) {
  return {
    '--rc': skin.rarity_color,
    borderColor: withAlpha(skin.rarity_color, 0.4),
    background: `linear-gradient(165deg, ${withAlpha(skin.rarity_color, 0.16)}, #201c19 58%)`,
  }
}

function rarityTag(skin) {
  return { color: skin.rarity_color, background: withAlpha(skin.rarity_color, 0.14) }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    weapon.value = await getWeapon(slug.value)
    selectedSkin.value = null
    if (rarity.value && !weapon.value.rarities?.some((item) => item.name === rarity.value)) rarity.value = ''
  } catch (err) {
    error.value = err?.message || '武器详情加载失败'
    weapon.value = null
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <view class="page inner weapon-page">
    <PageHeader
      :title="weapon ? weapon.name : '武器详情'"
      :subtitle="weapon ? `${weapon.name_en} · ${weapon.category_label}` : '正在加载'"
    >
      <template #right>
        <span v-if="weapon" class="rank-chip">{{ isKnife ? '近战武器' : `使用率 #${weapon.usage_rank}` }}</span>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton hero-skeleton"></view>
      <view class="skeleton kpi-skeleton"></view>
      <view class="skeleton block-skeleton"></view>
      <view class="skeleton block-skeleton"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else-if="weapon">
      <!-- 武器主视觉 -->
      <view class="w-hero">
        <div class="hero-glow" :style="{ background: `radial-gradient(circle, ${withAlpha('#c9410b', 0.2)}, transparent 68%)` }"></div>
        <div class="hero-top">
          <span class="tag" :class="weapon.side === 'T' ? 'amber' : weapon.side === 'CT' ? 'blue' : 'gray'">
            {{ SIDE_LABELS[weapon.side] || weapon.side_label }}
          </span>
          <span v-if="weapon.tier" class="tier-pill" :class="tierClass(weapon.tier)">{{ weapon.tier }} 级</span>
          <span v-if="isKnife" class="tier-pill knife-pill">近战</span>
          <span class="hero-cat">{{ weapon.category_label }}</span>
          <span class="hero-en">{{ weapon.name_en }}</span>
        </div>
        <div class="hero-stage">
          <img class="hero-img" :src="assetUrl(weapon.image)" :alt="weapon.name" />
        </div>
        <div class="hero-title">
          <h2>{{ weapon.name }}</h2>
          <span>{{ weapon.skin_count }} 款皮肤</span>
        </div>
        <p class="hero-desc">{{ weapon.description || '暂无武器描述。' }}</p>
      </view>

      <!-- 核心数值 -->
      <div v-if="!isKnife" class="kpi-grid">
        <div class="kpi">
          <small>价格</small>
          <b>{{ money(weapon.price) }}</b>
        </div>
        <div class="kpi">
          <small>基础伤害</small>
          <b>{{ weapon.damage }}</b>
        </div>
        <div class="kpi">
          <small>爆头伤害</small>
          <b>{{ weapon.headshot }}</b>
        </div>
        <div class="kpi accent">
          <small>射速 RPM</small>
          <b>{{ weapon.rpm || '—' }}</b>
        </div>
      </div>
      <div v-else class="kpi-grid knife-kpi">
        <div class="kpi">
          <small>皮肤</small>
          <b>{{ weapon.skin_count }} 款</b>
        </div>
        <div class="kpi">
          <small>稀有度</small>
          <b>{{ weapon.rarities.length }} 档</b>
        </div>
        <div class="kpi accent">
          <small>估价起</small>
          <b>{{ cny(weapon.price_min) }}</b>
        </div>
        <div class="kpi">
          <small>估价顶</small>
          <b>{{ cny(weapon.price_max) }}</b>
        </div>
      </div>

      <!-- 使用率（仅枪械） -->
      <template v-if="!isKnife">
      <div class="section-head">
        <div>
          <h3 class="section-title">使用率</h3>
          <div class="section-sub">职业赛场武器击杀占比 · 全武器第 {{ weapon.usage_rank }} / {{ weapon.usage_total }}</div>
        </div>
      </div>
      <view class="usage-card">
        <div class="usage-head">
          <div class="usage-main">
            <span class="usage-big">{{ pct(weapon.usage) }}</span>
            <span class="usage-label">{{ weapon.name }} · 职业赛场使用率</span>
            <span class="usage-delta">
              <AppIcon name="fire" :size="12" />
              全武器排名第 {{ weapon.usage_rank }} 位
            </span>
          </div>
          <svg class="usage-ring" viewBox="0 0 84 84" role="img" :aria-label="`使用率排名第 ${weapon.usage_rank}`">
            <circle cx="42" cy="42" r="34" class="ring-bg" />
            <circle
              cx="42"
              cy="42"
              r="34"
              class="ring-fg"
              :stroke-dasharray="`${ringArc} ${RING_CIRCUMFERENCE.toFixed(1)}`"
              transform="rotate(-90 42 42)"
            />
            <text x="42" y="40" text-anchor="middle" class="ring-num">#{{ weapon.usage_rank }}</text>
            <text x="42" y="54" text-anchor="middle" class="ring-cap">使用率排名</text>
          </svg>
        </div>

        <div class="usage-list">
          <button
            v-for="item in weapon.usage_top"
            :key="item.slug"
            class="usage-row"
            :class="{ on: item.slug === weapon.slug, linked: item.slug !== weapon.slug }"
            type="button"
            @click="goWeapon(item)"
          >
            <span class="u-rank" :class="{ top: item.rank <= 3 }">{{ item.rank }}</span>
            <span class="u-name">{{ item.name }}</span>
            <span class="u-track"><i :style="{ width: usageWidth(item.usage) }"></i></span>
            <span class="u-val">{{ pct(item.usage) }}</span>
          </button>
        </div>
        <div class="usage-note">
          <AppIcon name="info" :size="12" />
          {{ weapon.usage_note || '使用率为演示口径，仅供参考。' }}
        </div>
      </view>

      </template>

      <!-- 武器数值（仅枪械） -->
      <template v-if="!isKnife">
      <div class="section-head">
        <div>
          <h3 class="section-title">武器数值</h3>
          <div class="section-sub">价格、伤害、射速、弹匣与护甲穿透等核心属性</div>
        </div>
      </div>
      <view class="stat-card">
        <div v-for="bar in statBars" :key="bar.label" class="stat-row">
          <span class="stat-label">{{ bar.label }}</span>
          <span class="stat-track"><i :style="{ width: `${barPct(bar.value, bar.max)}%`, background: bar.color }"></i></span>
          <span class="stat-val">{{ bar.text }}</span>
        </div>
        <div class="stat-grid">
          <div v-for="item in extraStats" :key="item.label" class="stat-cell">
            <small>{{ item.label }}</small>
            <b>{{ item.value }}</b>
          </div>
        </div>
        <div class="stat-foot">
          射速约 {{ weapon.fire_rate }} 发/秒 · 弹匣 {{ weapon.magazine }} 发 / 备弹 {{ weapon.reserve }} 发 · 击杀奖励 {{ money(weapon.kill_reward) }}
        </div>
      </view>

      </template>

      <!-- 匕首档案（近战武器没有伤害 / 射速 / 弹匣等枪械数值） -->
      <template v-else>
        <div class="section-head">
          <div>
            <h3 class="section-title">匕首档案</h3>
            <div class="section-sub">近战武器 · 无购买价格与枪械数值</div>
          </div>
        </div>
        <view class="stat-card knife-card">
          <div class="stat-grid knife-grid">
            <div class="stat-cell"><small>武器类型</small><b>近战匕首</b></div>
            <div class="stat-cell"><small>装备阵营</small><b>双方通用</b></div>
            <div class="stat-cell"><small>皮肤数量</small><b>{{ weapon.skin_count }} 款</b></div>
          </div>
          <div class="stat-grid knife-grid">
            <div class="stat-cell"><small>稀有度</small><b>{{ weapon.rarities.map((item) => item.name).join(' / ') || '—' }}</b></div>
            <div class="stat-cell"><small>平均估价</small><b>{{ cny(avgPrice) }}</b></div>
            <div class="stat-cell"><small>最高估价</small><b>{{ cny(weapon.price_max) }}</b></div>
          </div>
          <div class="stat-grid knife-grid knife-grid-wide">
            <div class="stat-cell"><small>参考估价区间（演示口径，人民币）</small><b>{{ cny(weapon.price_min) }} ~ {{ cny(weapon.price_max) }}</b></div>
          </div>
          <div class="stat-foot">
            匕首为近战武器，T / CT 双方均可装备，没有购买价格、伤害、射速与弹匣等枪械数值；皮肤参考估价按刀型与皮肤系列推算，仅供展示。
          </div>
        </view>
      </template>

      <!-- 同类武器 -->
      <template v-if="weapon.related?.length">
        <div class="section-head">
          <div>
            <h3 class="section-title">同类武器</h3>
            <div class="section-sub">{{ weapon.category_label }}共 {{ weapon.related.length + 1 }} 把，点击对比</div>
          </div>
        </div>
        <div class="related-row">
          <button
            v-for="item in weapon.related"
            :key="item.slug"
            class="related-card"
            type="button"
            @click="goWeapon(item)"
          >
            <span class="related-img"><img :src="assetUrl(item.image)" :alt="item.name" loading="lazy" /></span>
            <b>{{ item.name }}</b>
            <small v-if="item.category === 'knife'">{{ item.skin_count }} 款皮肤 · {{ cny(item.price_min) }} 起</small>
            <small v-else>{{ money(item.price) }} · 使用率 {{ pct(item.usage) }}</small>
          </button>
        </div>
      </template>

      <!-- 皮肤 -->
      <RelatedBar title="继续逛" :items="related" />

      <div class="section-head skins-head">
        <div>
          <h3 class="section-title">{{ weapon.name }} 皮肤</h3>
          <div class="section-sub">共 {{ weapon.skin_count }} 款 · 当前显示 {{ skins.length }} 款</div>
        </div>
        <span class="section-note">ByMykel/CSGO-API</span>
      </div>

      <div class="chips rarity-chips">
        <button class="chip rarity-chip" :class="{ on: rarity === '' }" type="button" @click="rarity = ''">
          全部<small>{{ weapon.skin_count }}</small>
        </button>
        <button
          v-for="item in weapon.rarities"
          :key="item.name"
          class="chip rarity-chip"
          :class="{ on: rarity === item.name }"
          type="button"
          @click="rarity = item.name"
        >
          <i class="rarity-dot" :style="{ background: item.color }"></i>{{ item.name }}<small>{{ item.count }}</small>
        </button>
      </div>

      <view v-if="skins.length" class="skin-grid">
        <button
          v-for="skin in skins"
          :key="skin.id"
          class="skin-card"
          :style="rarityStyle(skin)"
          type="button"
          @click="openSkin(skin)"
        >
          <span class="skin-img"><img :src="assetUrl(skin.image)" :alt="skin.name" loading="lazy" /></span>
          <span class="skin-body">
            <b class="skin-pattern">{{ skin.pattern || skin.name }}</b>
            <span class="skin-sub">{{ skin.name.split(' | ')[0] }} · {{ skin.source || '—' }}</span>
            <span class="skin-tags">
              <span class="skin-rarity" :style="rarityTag(skin)">{{ skin.rarity }}</span>
              <span v-if="skin.stattrak" class="skin-flag st">ST</span>
              <span v-if="skin.souvenir" class="skin-flag sv">纪念</span>
            </span>
            <span class="skin-foot">
              <span class="skin-float">磨损 {{ floatText(skin) }}</span>
              <b class="skin-price">{{ cny(skin.price) }}</b>
            </span>
          </span>
        </button>
      </view>
      <view v-else class="state">该稀有度下暂无皮肤</view>

      <div class="wp-foot">
        皮肤图片、名称与分类来自 ByMykel/CSGO-API（中文）；磨损区间与是否支持 StatTrak / 纪念品来自 API。皮肤「参考估价」为按稀有度 / 类别 / 皮肤系列推算的演示口径（人民币，非实时市场价）。
      </div>
    </template>

    <!-- 皮肤详情弹层 -->
    <view v-if="selectedSkin" class="sheet-mask" @click.self="closeSkin">
      <view class="skin-sheet">
        <div class="sheet-head">
          <div class="grow">
            <b>{{ selectedSkin.name }}</b>
            <small>{{ selectedSkin.rarity }} · {{ selectedSkin.source || '—' }}</small>
          </div>
          <button class="icon-btn" type="button" aria-label="关闭" @click="closeSkin">
            <AppIcon name="close" :size="18" />
          </button>
        </div>
        <div class="sheet-stage" :style="{ background: `radial-gradient(ellipse at 50% 60%, ${withAlpha(selectedSkin.rarity_color, 0.26)}, transparent 72%)` }">
          <img :src="assetUrl(selectedSkin.image)" :alt="selectedSkin.name" />
        </div>
        <div class="sheet-tags">
          <span class="sheet-tag" :style="rarityTag(selectedSkin)">{{ selectedSkin.rarity }}</span>
          <span v-if="selectedSkin.stattrak" class="tag amber">StatTrak™</span>
          <span v-if="selectedSkin.souvenir" class="tag blue">纪念品</span>
          <span class="tag gray">磨损 {{ floatText(selectedSkin) }}</span>
        </div>
        <p class="sheet-desc">{{ selectedSkin.description || '暂无皮肤描述。' }}</p>
        <div class="sheet-wears">
          <span v-for="wear in selectedSkin.wears" :key="wear">{{ wear }}</span>
        </div>
        <div class="sheet-meta">
          <div><small>皮肤系列</small><b>{{ selectedSkin.pattern || '—' }}</b></div>
          <div><small>获取来源</small><b>{{ selectedSkin.source || '—' }}</b></div>
          <div><small>磨损区间</small><b>{{ floatText(selectedSkin) }}</b></div>
          <div><small>参考估价</small><b>{{ cny(selectedSkin.price) }}</b></div>
          <div><small>皮肤 ID</small><b>{{ selectedSkin.id }}</b></div>
        </div>
      </view>
    </view>
  </view>
</template>

<style scoped>
.weapon-page { padding-top: env(safe-area-inset-top); }
.weapon-page .page-head { margin-bottom: 10px; }
.rank-chip { display: inline-flex; align-items: center; padding: 5px 10px; border-radius: 5px; font-size: 10px; font-weight: 700; color: var(--accent); background: rgba(201, 65, 11, 0.12); border: 1px solid rgba(201, 65, 11, 0.22); white-space: nowrap; }

.hero-skeleton { height: 258px; border-radius: 14px; }
.kpi-skeleton { height: 74px; margin-top: 10px; border-radius: 14px; }
.block-skeleton { height: 190px; margin-top: 16px; border-radius: 14px; }

/* 主视觉 */
.w-hero { position: relative; overflow: hidden; padding: 12px 14px 15px; border-radius: 14px; background: linear-gradient(160deg, #2e2924 0%, #1f1b18 55%, #181513 100%); border: 1px solid var(--line); }
.hero-glow { position: absolute; right: -50px; top: -70px; width: 200px; height: 200px; border-radius: 50%; pointer-events: none; }
.hero-top { position: relative; display: flex; align-items: center; gap: 6px; font-size: 10px; color: var(--muted); }
.hero-top .tag { font-size: 9.5px; }
.tier-pill { display: inline-flex; align-items: center; justify-content: center; min-width: 30px; height: 18px; padding: 0 6px; border-radius: 6px; font-size: 9.5px; font-weight: 850; color: #1a1715; background: #90a1af; }
.tier-pill.tier-s { background: #ebcf9e; }
.tier-pill.tier-a { background: #eaa184; }
.tier-pill.tier-b { background: #c5d5e3; }
.tier-pill.knife-pill { padding: 0 7px; background: #ebcf9e; color: #171208; }
.hero-cat { padding: 2px 7px; border-radius: 6px; background: rgba(255, 255, 255, 0.06); color: var(--text-2); }
.hero-en { margin-left: auto; font-size: 9.5px; letter-spacing: 0.04em; color: #5f7383; text-transform: uppercase; }
.hero-stage { position: relative; display: flex; align-items: center; justify-content: center; height: 150px; margin: 6px 0 2px; }
.hero-stage::before { content: ""; position: absolute; left: 6%; right: 6%; bottom: 12px; height: 28px; border-radius: 50%; background: radial-gradient(ellipse, rgba(0, 0, 0, 0.55), transparent 70%); filter: blur(4px); }
.hero-img { position: relative; max-width: 92%; max-height: 146px; object-fit: contain; filter: drop-shadow(0 12px 18px rgba(0, 0, 0, 0.5)); }
.hero-title { position: relative; display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.hero-title h2 { margin: 0; font-size: 23px; font-weight: 850; letter-spacing: -0.01em; }
.hero-title span { flex: 0 0 auto; font-size: 10px; color: var(--muted); }
.hero-desc { position: relative; margin: 6px 0 0; font-size: 11.5px; line-height: 1.65; color: var(--text-2); }

/* 核心数值 */
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 10px; }
.kpi { display: flex; flex-direction: column; gap: 3px; padding: 10px 8px 9px; border-radius: 14px; background: linear-gradient(165deg, #2a2622, #1e1b18); border: 1px solid var(--line); text-align: center; }
.kpi small { font-size: 9px; color: var(--muted); white-space: nowrap; }
.kpi b { font-size: 15px; font-weight: 820; font-variant-numeric: tabular-nums; line-height: 1.15; }
.kpi.accent b { color: var(--accent); }
.kpi.accent { border-color: rgba(201, 65, 11, 0.26); background: linear-gradient(165deg, rgba(201, 65, 11, 0.12), #1e1b18 70%); }

/* 使用率 */
.usage-card { padding: 14px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1c1917); border: 1px solid var(--line); }
.usage-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.usage-main { display: flex; flex-direction: column; min-width: 0; }
.usage-big { font-size: 34px; font-weight: 880; line-height: 1; letter-spacing: -0.02em; color: var(--accent); font-variant-numeric: tabular-nums; }
.usage-label { margin-top: 5px; font-size: 11px; color: var(--text-2); }
.usage-delta { display: inline-flex; align-items: center; gap: 4px; margin-top: 7px; font-size: 10px; color: var(--amber); }
.usage-ring { flex: 0 0 auto; width: 82px; height: 82px; }
.ring-bg { fill: none; stroke: rgba(255, 255, 255, 0.08); stroke-width: 7; }
.ring-fg { fill: none; stroke: #e26736; stroke-width: 7; stroke-linecap: round; }
.ring-num { fill: #f0f3f6; font-size: 15px; font-weight: 800; }
.ring-cap { fill: #7c90a0; font-size: 7px; }
.usage-list { margin-top: 12px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.06); }
.usage-row { display: flex; align-items: center; gap: 7px; width: 100%; padding: 5px 0; text-align: left; }
.usage-row.linked:active { opacity: 0.7; }
.u-rank { width: 14px; flex: 0 0 auto; text-align: center; font-size: 10px; font-weight: 800; font-style: italic; color: var(--muted); }
.u-rank.top { color: #deb266; }
.u-name { flex: 0 0 auto; width: 76px; font-size: 10.5px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.usage-row.on .u-name { color: var(--accent); font-weight: 750; }
.u-track { flex: 1; height: 4px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.u-track i { display: block; height: 100%; border-radius: 5px; background: linear-gradient(90deg, #3e5263, #627c91); }
.usage-row.on .u-track i { background: #933915; }
.u-val { flex: 0 0 auto; width: 38px; text-align: right; font-size: 10px; color: var(--muted); font-variant-numeric: tabular-nums; }
.usage-row.on .u-val { color: var(--accent); font-weight: 750; }
.usage-note { display: flex; align-items: flex-start; gap: 5px; margin-top: 9px; font-size: 9px; line-height: 1.5; color: #5c7080; }

/* 数值 */
.stat-card { padding: 14px 14px 12px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1c1917); border: 1px solid var(--line); }
.stat-row { display: flex; align-items: center; gap: 9px; padding: 6px 0; }
.stat-label { flex: 0 0 auto; width: 62px; font-size: 10.5px; color: var(--text-2); }
.stat-track { flex: 1; height: 6px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.stat-track i { display: block; height: 100%; border-radius: 5px; }
.stat-val { flex: 0 0 auto; width: 58px; text-align: right; font-size: 11.5px; font-weight: 750; font-variant-numeric: tabular-nums; }
.stat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 11px; padding-top: 11px; border-top: 1px solid rgba(255, 255, 255, 0.06); }
.stat-cell { display: flex; flex-direction: column; gap: 2px; padding: 8px 9px; border-radius: 11px; background: rgba(255, 255, 255, 0.035); }
.stat-cell small { font-size: 9px; color: var(--muted); }
.stat-cell b { font-size: 12px; font-weight: 750; font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stat-foot { margin-top: 11px; font-size: 9px; line-height: 1.5; color: #5c7080; }

/* 同类 */
.related-row { display: flex; gap: 9px; overflow-x: auto; padding-bottom: 2px; }
.related-card { display: flex; flex-direction: column; align-items: center; flex: 0 0 auto; width: 116px; padding: 9px 8px 10px; border-radius: 14px; background: linear-gradient(165deg, #2b2723, #1e1b18); border: 1px solid var(--line); text-align: center; }
.related-card:active { border-color: rgba(201, 65, 11, 0.32); }
.related-img { display: flex; align-items: center; justify-content: center; width: 100%; height: 56px; margin-bottom: 5px; }
.related-img img { max-width: 100%; max-height: 100%; object-fit: contain; filter: drop-shadow(0 3px 5px rgba(0, 0, 0, 0.4)); }
.related-card b { font-size: 11.5px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.related-card small { margin-top: 2px; font-size: 8.5px; color: var(--muted); white-space: nowrap; }

/* 皮肤 */
.skins-head { margin-bottom: 9px; }
.section-note { flex: 0 0 auto; font-size: 9px; color: #5c7080; padding-bottom: 2px; }
.rarity-chips { margin-bottom: 11px; }
.rarity-chip { display: inline-flex; align-items: center; gap: 4px; padding: 5px 10px; font-size: 10.5px; }
.rarity-chip small { font-size: 8.5px; opacity: 0.6; font-weight: 600; }
.rarity-dot { width: 6px; height: 6px; border-radius: 50%; }
.skin-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.skin-card { display: flex; flex-direction: column; overflow: hidden; padding: 0; border-radius: 14px; border: 1px solid var(--line); background: linear-gradient(165deg, #2a2622, #1e1b18); text-align: left; transition: transform 0.15s; }
.skin-card:active { transform: scale(0.975); }
.skin-img { display: flex; align-items: center; justify-content: center; height: 112px; padding: 8px 8px 2px; }
.skin-img img { max-width: 100%; max-height: 100%; object-fit: contain; filter: drop-shadow(0 6px 8px rgba(0, 0, 0, 0.45)); }
.skin-body { display: flex; flex-direction: column; gap: 3px; padding: 6px 9px 9px; }
.skin-pattern { font-size: 12px; font-weight: 760; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.skin-sub { font-size: 8.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.skin-tags { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; margin-top: 2px; }
.skin-rarity { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 5px; font-size: 8.5px; font-weight: 700; }
.skin-flag { display: inline-flex; align-items: center; padding: 1px 5px; border-radius: 5px; font-size: 8px; font-weight: 750; }
.skin-flag.st { color: #d9ad62; background: rgba(217, 173, 98, 0.14); }
.skin-flag.sv { color: #a7c0d4; background: rgba(128, 163, 192, 0.14); }
.skin-foot { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; margin-top: 1px; }
.skin-float { font-size: 8.5px; color: #627788; font-variant-numeric: tabular-nums; }
.skin-price { flex: 0 0 auto; font-size: 10px; font-weight: 780; color: #f9b195; font-variant-numeric: tabular-nums; }
.knife-kpi .kpi b { font-size: 13.5px; }
.knife-card .knife-grid + .knife-grid { margin-top: 8px; padding-top: 0; border-top: none; }
.knife-card .knife-grid-wide { grid-template-columns: 1fr; }

.wp-foot { padding: 16px 6px 4px; font-size: 9px; line-height: 1.6; color: #596c7b; text-align: center; }

/* 皮肤弹层 */
.sheet-mask { position: fixed; inset: 0; z-index: 90; display: flex; align-items: flex-end; justify-content: center; background: rgba(8, 7, 6, 0.72); backdrop-filter: blur(4px); }
.skin-sheet { width: 100%; max-width: 480px; max-height: 86vh; overflow-y: auto; padding: 14px 14px calc(18px + env(safe-area-inset-bottom)); border-radius: 14px 14px 0 0; background: linear-gradient(175deg, #2d2823 0%, #1c1917 46%, #141210 100%); border-top: 1px solid rgba(255, 255, 255, 0.12); box-shadow: 0 -20px 50px rgba(0, 0, 0, 0.6); }
.sheet-head { display: flex; align-items: flex-start; gap: 10px; }
.sheet-head b { display: block; font-size: 16px; font-weight: 800; line-height: 1.3; }
.sheet-head small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); }
.sheet-stage { display: flex; align-items: center; justify-content: center; height: 170px; margin: 10px 0 8px; border-radius: 14px; background: rgba(14, 12, 11, 0.4); }
.sheet-stage img { max-width: 88%; max-height: 150px; object-fit: contain; filter: drop-shadow(0 10px 16px rgba(0, 0, 0, 0.5)); }
.sheet-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.sheet-tag { display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 6px; font-size: 10px; font-weight: 700; }
.sheet-desc { margin: 10px 0 0; font-size: 11.5px; line-height: 1.65; color: var(--text-2); }
.sheet-wears { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 10px; }
.sheet-wears span { padding: 4px 8px; border-radius: 8px; font-size: 9.5px; color: var(--text-2); background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.05); }
.sheet-meta { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-top: 11px; }
.sheet-meta div { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px; border-radius: 11px; background: rgba(255, 255, 255, 0.035); }
.sheet-meta small { font-size: 9px; color: var(--muted); }
.sheet-meta b { font-size: 11px; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
</style>
