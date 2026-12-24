<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import PageHeader from '../../components/PageHeader.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { recommend } from '../../api/request'
import { getFavoriteTeams } from '../../utils/ui'

const nav = inject('nav')
const toast = inject('toast')

const regions = [
  { value: '', label: '不限' },
  { value: 'EU', label: '欧洲' },
  { value: 'AM', label: '美洲' },
  { value: 'AS', label: '亚洲' },
]
const favoriteTeams = getFavoriteTeams()
const region = ref('EU')
const favorite = ref(favoriteTeams[0]?.name || 'NAVI')
const status = ref('idle')
const message = ref('')
const result = ref(null)

const quickTeams = computed(() => {
  const set = new Set([...favoriteTeams.map((item) => item.name), 'Vitality', 'NAVI', 'Spirit', 'MOUZ', 'FURIA', 'TYLOO'])
  return Array.from(set).filter(Boolean).slice(0, 6)
})

const engineLabel = computed(() => {
  if (!result.value) return ''
  return result.value.engine === 'llm' ? '大模型推荐' : '规则引擎'
})

async function run() {
  status.value = 'loading'
  message.value = ''
  try {
    const data = await recommend({ region: region.value, favorite_team: favorite.value.trim(), keyword: favorite.value.trim() })
    result.value = data
    status.value = data?.items?.length ? 'ok' : 'empty'
  } catch (error) {
    result.value = null
    status.value = 'error'
    message.value = error.message || '推荐失败'
  }
}

function pickTeam(name) {
  favorite.value = name
}

function openItem(item) {
  if (item.type === 'team' && item.id != null) nav(`/pages/team/team?id=${item.id}`)
  else toast(item.name)
}

function reasonTags(reason) {
  return String(reason || '').split(/[，,]/).map((part) => part.trim()).filter(Boolean)
}

onMounted(run)
</script>

<template>
  <view class="page inner recommend-page">
    <PageHeader title="AI 智能推荐" subtitle="结合赛区偏好与关注战队" />

    <view class="ai-hero">
      <div class="ai-hero-glow"></div>
      <div class="ai-hero-icon"><AppIcon name="sparkles" :size="26" /></div>
      <div class="ai-hero-title">今天看哪场比赛？</div>
      <p class="ai-hero-desc">选择你关注的赛区和主队，AI 会从本赛季比赛中挑选最值得看的对决，并说明推荐理由。</p>
      <div class="ai-hero-chips">
        <span><AppIcon name="shield" :size="12" /> 36 支战队积分</span>
        <span><AppIcon name="trophy" :size="12" /> 375 场比赛</span>
        <span><AppIcon name="bolt" :size="12" /> 实时生成</span>
      </div>
    </view>

    <view class="form-card">
      <label class="form-label">赛区偏好</label>
      <div class="chips">
        <button
          v-for="item in regions"
          :key="item.value"
          class="chip"
          :class="{ on: region === item.value }"
          type="button"
          @click="region = item.value"
        >
          {{ item.label }}
        </button>
      </div>

      <label class="form-label">关注战队</label>
      <div class="fav-input">
        <AppIcon name="search" :size="16" />
        <input v-model="favorite" class="fav-field" placeholder="输入战队名，例如 Vitality / NAVI" @keyup.enter="run" />
      </div>
      <div class="chips fav-chips">
        <button
          v-for="name in quickTeams"
          :key="name"
          class="chip fav-chip"
          :class="{ on: favorite === name }"
          type="button"
          @click="pickTeam(name)"
        >
          {{ name }}
        </button>
      </div>

      <button class="btn primary block run-btn" type="button" :disabled="status === 'loading'" @click="run">
        <AppIcon name="sparkles" :size="16" />
        {{ status === 'loading' ? '正在分析赛季数据…' : '生成推荐' }}
      </button>
    </view>

    <template v-if="status === 'loading'">
      <view class="skeleton rec-skeleton"></view>
      <view class="skeleton rec-skeleton"></view>
    </template>

    <view v-else-if="status === 'error'" class="state error">
      <AppIcon name="info" :size="24" />
      <view style="margin-top: 6px">{{ message }}</view>
      <button class="btn primary small" type="button" @click="run">重新生成</button>
    </view>

    <template v-else-if="status === 'ok' && result">
      <div class="section-head">
        <div>
          <h3 class="section-title">为你推荐</h3>
          <div class="section-sub">{{ result.note }}</div>
        </div>
        <span class="engine-tag"><i></i>{{ engineLabel }}</span>
      </div>

      <view
        v-for="(item, index) in result.items"
        :key="`${item.id}-${index}`"
        class="rec-card"
        :class="`top-${index + 1}`"
        @click="openItem(item)"
      >
        <div class="rec-rank" :class="`r${index + 1}`">{{ index + 1 }}</div>
        <TeamLogo :name="item.short_name || item.name" :size="46" ring />
        <div class="grow">
          <div class="rec-name">{{ item.name }}</div>
          <div class="rec-tags">
            <span v-for="tag in reasonTags(item.reason)" :key="tag"><AppIcon name="check" :size="10" :stroke="2.4" />{{ tag }}</span>
          </div>
        </div>
        <div class="rec-score">
          <b>{{ Math.round(Number(item.score) || 0) }}</b>
          <span>推荐分</span>
        </div>
        <AppIcon name="chevron-right" :size="16" class="rec-arrow" />
      </view>

      <div class="rec-foot">
        <AppIcon name="info" :size="13" />
        <span>推荐由后端 <b>POST /api/search/recommend/</b> 生成；配置大模型时走大模型，未配置或调用失败时自动使用积分与偏好规则。</span>
      </div>
    </template>

    <view v-else class="state">
      <AppIcon name="sparkles" :size="26" />
      <view style="margin-top: 8px">暂无推荐结果，换个赛区或战队试试</view>
    </view>
  </view>
</template>

<style scoped>
.recommend-page { padding-top: env(safe-area-inset-top); }
.recommend-page .page-head { margin-bottom: 10px; }

.ai-hero {
  position: relative;
  padding: 18px 16px 15px;
  border-radius: 14px;
  background: linear-gradient(140deg, #42525f 0%, #3f3832 46%, #2c2722 100%);
  border: 1px solid rgba(185, 204, 220, 0.28);
  overflow: hidden;
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.32);
}
.ai-hero-glow { position: absolute; right: -40px; top: -60px; width: 190px; height: 190px; border-radius: 50%; background: radial-gradient(circle, rgba(222, 197, 167, 0.38), transparent 68%); pointer-events: none; }
.ai-hero-icon { position: relative; width: 48px; height: 48px; display: flex; align-items: center; justify-content: center; border-radius: 14px; color: #ffffff; background: #b1c7d9; box-shadow: 0 8px 20px rgba(167, 191, 211, 0.38); margin-bottom: 12px; }
.ai-hero-title { position: relative; font-size: 21px; font-weight: 850; color: #ffffff; letter-spacing: 0.01em; }
.ai-hero-desc { position: relative; margin: 7px 0 0; max-width: 94%; font-size: 11.5px; line-height: 1.6; color: #c1cbd3; }
.ai-hero-chips { position: relative; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.ai-hero-chips span { display: inline-flex; align-items: center; gap: 4px; padding: 4px 8px; border-radius: 5px; background: rgba(255, 255, 255, 0.12); font-size: 9.5px; color: #eaf0f4; }

.form-card { margin-top: 13px; padding: 14px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); }
.form-label { display: block; margin: 2px 0 8px; font-size: 11px; font-weight: 650; color: var(--muted); letter-spacing: 0.03em; }
.form-label:not(:first-child) { margin-top: 14px; }
.fav-input { display: flex; align-items: center; gap: 7px; padding: 0 12px; height: 42px; border-radius: 12px; background: rgba(14, 12, 11, 0.75); border: 1px solid var(--line); color: var(--muted); margin-bottom: 9px; }
.fav-field { flex: 1; min-width: 0; height: 100%; border: 0; background: transparent; font-size: 13px; color: var(--text); }
.fav-field::placeholder { color: #5c7080; }
.fav-chips { gap: 6px; }
.fav-chip { padding: 5px 10px; font-size: 11px; }
.run-btn { margin-top: 15px; height: 44px; font-size: 14px; }

.engine-tag { display: inline-flex; align-items: center; gap: 4px; flex: 0 0 auto; padding: 3px 8px; border-radius: 5px; background: rgba(201, 65, 11, 0.12); color: var(--accent); font-size: 9.5px; font-weight: 700; }
.engine-tag i { width: 5px; height: 5px; border-radius: 50%; background: var(--accent); }

.rec-card { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; padding: 13px 12px; border-radius: 14px; background: linear-gradient(160deg, #2a2622, #1d1a17); border: 1px solid var(--line); cursor: pointer; transition: transform 0.16s; }
.rec-card:active { transform: scale(0.985); }
.rec-card.top-1 { border-color: rgba(217, 173, 98, 0.38); background: linear-gradient(150deg, rgba(217, 173, 98, 0.13), #1f1c1a 64%); }
.rec-card.top-2 { border-color: rgba(201, 65, 11, 0.22); }
.rec-rank { width: 22px; flex: 0 0 auto; text-align: center; font-size: 16px; font-weight: 850; font-style: italic; color: var(--muted); }
.rec-rank.r1 { color: #deb266; }
.rec-rank.r2 { color: #d4dbe0; }
.rec-rank.r3 { color: #c6aa79; }
.rec-name { font-size: 14px; font-weight: 750; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rec-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; }
.rec-tags span { display: inline-flex; align-items: center; gap: 2px; padding: 2px 6px; border-radius: 6px; background: rgba(255, 255, 255, 0.06); color: #aebbc5; font-size: 9.5px; }
.rec-score { flex: 0 0 auto; text-align: right; }
.rec-score b { display: block; font-size: 17px; font-weight: 850; color: var(--accent); font-variant-numeric: tabular-nums; line-height: 1.1; }
.rec-card.top-1 .rec-score b { color: var(--amber); }
.rec-score span { display: block; font-size: 8.5px; color: var(--muted); }
.rec-arrow { flex: 0 0 auto; color: #5c7080; }
.rec-foot { display: flex; align-items: flex-start; gap: 5px; margin-top: 14px; padding: 10px 11px; border-radius: 13px; background: rgba(255, 255, 255, 0.035); font-size: 10px; line-height: 1.55; color: var(--muted); }
.rec-foot b { color: var(--text-2); font-weight: 600; }
.rec-foot .app-icon { flex: 0 0 auto; margin-top: 1px; }
.rec-skeleton { height: 96px; margin-bottom: 10px; border-radius: 14px; }
</style>
