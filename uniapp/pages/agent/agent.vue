<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import { assetUrl, getAgent } from '../../api/request'
import { withAlpha } from '../../utils/weapons'

const props = defineProps({ query: { type: Object, default: () => ({}) } })
const nav = inject('nav')

const slug = computed(() => props.query.slug || '')
const loading = ref(true)
const error = ref('')
const agent = ref(null)

const accent = computed(() => (agent.value?.faction === 'T' ? '#d8ab5d' : '#9bb7ce'))
const heroStyle = computed(() => ({
  background: `linear-gradient(160deg, ${withAlpha(accent.value, 0.18)} 0%, #221f1c 48%, #181513 100%)`,
}))

const infoCells = computed(() => {
  const a = agent.value
  if (!a) return []
  return [
    { label: '所属组织', value: a.group, sub: a.group_en },
    { label: '稀有度', value: a.rarity, color: a.rarity_color },
    { label: '所属系列', value: a.collection },
    { label: '阵营', value: `${a.faction} 阵营`, sub: a.faction_name },
    { label: '英文名', value: a.name_en },
    { label: '探员编号', value: a.id },
  ]
})

function goAgent(item) {
  if (!item || item.slug === slug.value) return
  nav(`/pages/agent/agent?slug=${item.slug}`)
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    agent.value = await getAgent(slug.value)
  } catch (err) {
    error.value = err?.message || '探员详情加载失败'
    agent.value = null
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <view class="page inner agent-page">
    <PageHeader
      :title="agent ? agent.name : '探员详情'"
      :subtitle="agent ? `${agent.faction_label} · ${agent.group}` : '正在加载'"
    >
      <template #right>
        <span v-if="agent" class="faction-chip" :class="`f-${agent.faction}`">{{ agent.faction }} 阵营</span>
      </template>
    </PageHeader>

    <template v-if="loading">
      <view class="skeleton hero-skeleton"></view>
      <view class="skeleton block-skeleton"></view>
      <view class="skeleton block-skeleton"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重试</button>
    </view>

    <template v-else-if="agent">
      <!-- 主视觉 -->
      <view class="ag-hero" :style="heroStyle">
        <div class="ag-glow" :style="{ background: `radial-gradient(circle, ${withAlpha(accent, 0.26)}, transparent 68%)` }"></div>
        <div class="ag-top">
          <span class="faction-badge" :class="`f-${agent.faction}`">
            <AppIcon :name="agent.faction === 'T' ? 'fire' : 'shield'" :size="12" />
            {{ agent.faction }} 阵营 · {{ agent.faction_name }}
          </span>
          <span class="rarity-badge" :style="{ color: agent.rarity_color, background: withAlpha(agent.rarity_color, 0.16) }">{{ agent.rarity }}</span>
        </div>
        <div class="ag-stage">
          <img :src="assetUrl(agent.image)" :alt="agent.name" />
        </div>
        <h2>{{ agent.name }}</h2>
        <div class="ag-group">{{ agent.group }}<span v-if="agent.group_en && agent.group_en !== '—'"> · {{ agent.group_en }}</span></div>
        <div class="ag-en">{{ agent.name_en }}</div>
      </view>

      <!-- 阵营说明 -->
      <view class="faction-card" :class="`f-${agent.faction}`">
        <div class="fc-icon" :class="`f-${agent.faction}`">
          <AppIcon :name="agent.faction === 'T' ? 'fire' : 'shield'" :size="18" />
        </div>
        <div class="grow">
          <div class="fc-title">
            {{ agent.faction_info.name || agent.faction_name }}
            <small>{{ agent.faction_info.name_en }}</small>
          </div>
          <p class="fc-desc">{{ agent.faction_info.desc || '—' }}</p>
        </div>
      </view>

      <!-- 基本信息 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">探员档案</h3>
          <div class="section-sub">阵营、所属组织、稀有度与所属系列</div>
        </div>
      </div>
      <view class="info-grid">
        <div v-for="item in infoCells" :key="item.label" class="info-cell">
          <small>{{ item.label }}</small>
          <b :style="item.color ? { color: item.color } : null">{{ item.value }}</b>
          <span v-if="item.sub">{{ item.sub }}</span>
        </div>
      </view>

      <!-- 背景故事 -->
      <div class="section-head">
        <div>
          <h3 class="section-title">背景故事</h3>
          <div class="section-sub">来自 CS2 官方探员介绍（中文）</div>
        </div>
      </div>
      <view class="story-card">
        <div class="story-quote">“</div>
        <p>{{ agent.description || '暂无背景描述。' }}</p>
      </view>

      <!-- 同阵营探员 -->
      <template v-if="agent.related?.length">
        <div class="section-head">
          <div>
            <h3 class="section-title">同阵营探员</h3>
            <div class="section-sub">{{ agent.faction }} 阵营共 {{ agent.faction === 'T' ? 34 : 29 }} 位，点击查看</div>
          </div>
        </div>
        <div class="related-row">
          <button
            v-for="item in agent.related"
            :key="item.slug"
            class="related-card"
            :class="`f-${item.faction}`"
            type="button"
            @click="goAgent(item)"
          >
            <span class="related-stage"><img :src="assetUrl(item.image)" :alt="item.name" loading="lazy" /></span>
            <b>{{ item.name }}</b>
            <small :style="{ color: item.rarity_color }">{{ item.rarity }} · {{ item.group }}</small>
          </button>
        </div>
      </template>

      <div class="ag-foot">
        探员名称、中文描述与头像来自 ByMykel/CSGO-API；探员为纯外观装饰，不改变角色属性与碰撞体积。
      </div>
    </template>
  </view>
</template>

<style scoped>
.agent-page { padding-top: env(safe-area-inset-top); }
.agent-page .page-head { margin-bottom: 10px; }
.faction-chip { display: inline-flex; align-items: center; padding: 5px 10px; border-radius: 5px; font-size: 10px; font-weight: 750; white-space: nowrap; }
.faction-chip.f-T { color: #d8ab5d; background: rgba(216, 171, 93, 0.14); border: 1px solid rgba(216, 171, 93, 0.3); }
.faction-chip.f-CT { color: #9bb7ce; background: rgba(144, 175, 201, 0.14); border: 1px solid rgba(144, 175, 201, 0.3); }

.hero-skeleton { height: 318px; border-radius: 14px; }
.block-skeleton { height: 130px; margin-top: 14px; border-radius: 14px; }

.ag-hero { position: relative; overflow: hidden; padding: 12px 14px 16px; border-radius: 14px; border: 1px solid var(--line); text-align: center; }
.ag-glow { position: absolute; right: -50px; top: -70px; width: 200px; height: 200px; border-radius: 50%; pointer-events: none; }
.ag-top { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.faction-badge { display: inline-flex; align-items: center; gap: 4px; height: 24px; padding: 0 9px; border-radius: 8px; font-size: 10px; font-weight: 750; }
.faction-badge.f-T { color: #1a1715; background: #ebcf9e; }
.faction-badge.f-CT { color: #161311; background: #c5d5e3; }
.rarity-badge { display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 6px; font-size: 10px; font-weight: 700; }
.ag-stage { position: relative; display: flex; align-items: flex-end; justify-content: center; height: 188px; margin: 6px 0 4px; }
.ag-stage::before { content: ""; position: absolute; left: 12%; right: 12%; bottom: 6px; height: 26px; border-radius: 50%; background: radial-gradient(ellipse, rgba(0, 0, 0, 0.5), transparent 70%); filter: blur(4px); }
.ag-stage img { position: relative; max-width: 92%; max-height: 184px; object-fit: contain; filter: drop-shadow(0 12px 18px rgba(0, 0, 0, 0.5)); }
.ag-hero h2 { position: relative; margin: 0; font-size: 21px; font-weight: 850; line-height: 1.25; letter-spacing: -0.01em; }
.ag-group { position: relative; margin-top: 4px; font-size: 11.5px; color: var(--text-2); }
.ag-en { position: relative; margin-top: 3px; font-size: 9.5px; letter-spacing: 0.03em; color: #627788; text-transform: uppercase; }

.faction-card { display: flex; align-items: flex-start; gap: 10px; margin-top: 10px; padding: 12px 13px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1c1917); border: 1px solid var(--line); }
.faction-card.f-T { border-color: rgba(216, 171, 93, 0.24); }
.faction-card.f-CT { border-color: rgba(144, 175, 201, 0.24); }
.fc-icon { display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto; width: 36px; height: 36px; border-radius: 11px; }
.fc-icon.f-T { color: #d8ab5d; background: rgba(216, 171, 93, 0.14); }
.fc-icon.f-CT { color: #9bb7ce; background: rgba(144, 175, 201, 0.14); }
.fc-title { font-size: 12.5px; font-weight: 760; }
.fc-title small { margin-left: 5px; font-size: 9px; font-weight: 600; letter-spacing: 0.03em; color: #627788; text-transform: uppercase; }
.fc-desc { margin: 4px 0 0; font-size: 10.5px; line-height: 1.6; color: var(--muted); }

.info-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
.info-cell { display: flex; flex-direction: column; gap: 2px; padding: 10px 11px; border-radius: 14px; background: linear-gradient(165deg, #2a2622, #1e1b18); border: 1px solid var(--line); min-width: 0; }
.info-cell small { font-size: 9px; color: var(--muted); }
.info-cell b { font-size: 12px; font-weight: 750; line-height: 1.35; word-break: break-word; }
.info-cell span { font-size: 9px; color: #627788; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.story-card { position: relative; padding: 14px 14px 14px 16px; border-radius: 14px; background: linear-gradient(160deg, #292521, #1c1917); border: 1px solid var(--line); overflow: hidden; }
.story-card::before { content: ""; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px; border-radius: 4px; background: #d8ab5d; }
.story-quote { position: absolute; right: 12px; top: 2px; font-size: 44px; font-weight: 900; line-height: 1; color: rgba(255, 255, 255, 0.06); font-family: Georgia, serif; }
.story-card p { position: relative; margin: 0; font-size: 12px; line-height: 1.75; color: var(--text-2); }

.related-row { display: flex; gap: 9px; overflow-x: auto; padding-bottom: 2px; }
.related-card { display: flex; flex-direction: column; align-items: center; flex: 0 0 auto; width: 112px; padding: 8px 8px 10px; border-radius: 14px; background: linear-gradient(165deg, #2b2723, #1e1b18); border: 1px solid var(--line); text-align: center; }
.related-card:active { transform: scale(0.97); }
.related-card.f-T { border-color: rgba(216, 171, 93, 0.2); }
.related-card.f-CT { border-color: rgba(144, 175, 201, 0.2); }
.related-stage { display: flex; align-items: flex-end; justify-content: center; width: 100%; height: 78px; margin-bottom: 5px; padding: 4px 2px 0; border-radius: 11px; background: radial-gradient(ellipse at 50% 86%, rgba(255, 255, 255, 0.08), transparent 72%); }
.related-stage img { max-width: 100%; max-height: 72px; object-fit: contain; filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.4)); }
.related-card b { font-size: 10.5px; font-weight: 720; line-height: 1.3; max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.related-card small { margin-top: 2px; font-size: 8.5px; white-space: nowrap; max-width: 100%; overflow: hidden; text-overflow: ellipsis; }

.ag-foot { padding: 18px 6px 4px; text-align: center; font-size: 9px; line-height: 1.6; color: #596c7b; }
</style>
