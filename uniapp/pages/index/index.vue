<script setup>
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import MatchCard from '../../components/MatchCard.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import DouyinShareBar from '../../components/DouyinShareBar.vue'
import { asMatch, assetUrl, getEvents, getMaps, getMatches, getMvpRanking, getOverview, getRankings, getSchedule } from '../../api/request'
import { mapRadar } from '../../utils/maps'
import { createSeedPosts } from '../../utils/community'
import { formatDateRange, formatMoney, relativeTime } from '../../utils/ui'

const nav = inject('nav')
const loading = ref(true)
const error = ref('')
const overview = ref({})
const events = ref([])
const liveMatches = ref([])
const upcomingMatches = ref([])
const maps = ref([])
const players = ref([])
const topTeams = ref([])
const feed = ref([])
const heroIndex = ref(0)
const updatedAt = ref('')
let heroTimer = 0

const HERO_THEMES = [
  { bg: 'linear-gradient(135deg, #2c1a11 0%, #1a1512 52%, #121212 100%)', glow: 'transparent' },
  { bg: 'linear-gradient(135deg, #16232d 0%, #14181c 52%, #121212 100%)', glow: 'transparent' },
  { bg: 'linear-gradient(135deg, #251d10 0%, #181511 52%, #121212 100%)', glow: 'transparent' },
]
const HERO_RADAR_MAPS = ['inferno', 'anubis', 'nuke', 'mirage', 'dust2', 'ancient']

const heroEvents = computed(() => {
  const active = events.value.filter((item) => item.status === 'ongoing' || item.status === 'upcoming')
  return (active.length ? active : events.value).slice(0, 3)
})
const currentHero = computed(() => heroEvents.value[heroIndex.value] || null)
const heroTheme = computed(() => HERO_THEMES[heroIndex.value % HERO_THEMES.length])
const heroStyle = computed(() => ({ background: heroTheme.value.bg, '--hero-glow': heroTheme.value.glow }))
const heroRadar = computed(() => mapRadar(HERO_RADAR_MAPS[heroIndex.value % HERO_RADAR_MAPS.length]))

const liveCount = computed(() => liveMatches.value.length)
const upcomingCount = computed(() => upcomingMatches.value.length)
const focusMatches = computed(() => {
  const list = [...liveMatches.value, ...upcomingMatches.value]
  const seen = new Set()
  return list.filter((row) => (seen.has(row.id) ? false : seen.add(row.id))).slice(0, 3)
})
const maxRatio = computed(() => Math.max(0.01, ...maps.value.map((item) => Number(item.ratio) || 0)))

const entries = computed(() => [
  { label: '全部赛事', desc: `${overview.value.event_count ?? 25} 项赛事`, icon: 'trophy', color: 'cyan', to: '/pages/matches/matches?tab=events' },
  { label: '地图图池', desc: `${maps.value.length || 8} 张现役图`, icon: 'map', color: 'amber', to: '/pages/maps/maps' },
  { label: '战队排行', desc: `${overview.value.team_count ?? 36} 支战队`, icon: 'shield', color: 'blue', to: '/pages/teams/teams' },
  { label: '明星选手', desc: `${overview.value.player_count ?? 164} 名选手`, icon: 'star', color: 'purple', to: '/pages/matches/matches?tab=players' },
  { label: 'AI 推荐', desc: '智能选赛', icon: 'sparkles', color: 'pink', to: '/pages/recommend/recommend' },
  { label: '胜负猜测', desc: '胜率预测', icon: 'crosshair', color: 'pink', to: '/pages/predict/predict' },
  { label: '地图点位', desc: '点位道具', icon: 'pin', color: 'amber', to: '/pages/mapspots/mapspots' },
  { label: '电竞经理', desc: '组建战队', icon: 'medal', color: 'purple', to: '/pages/manager/manager' },
  { label: 'BP 模拟', desc: '禁用选用', icon: 'filter', color: 'cyan', to: '/pages/bp/bp' },
  { label: '实时大屏', desc: '直播数据', icon: 'bolt', color: 'blue', to: '/pages/live/live' },
])

function mapWidth(ratio) {
  const pct = Math.round(((Number(ratio) || 0) / maxRatio.value) * 100)
  return `${Math.max(8, pct)}%`
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [summary, eventPage, scheduleData, mapData, mvpData, rankData] = await Promise.all([
      getOverview(),
      getEvents({ page: 1, size: 10 }),
      getSchedule().catch(() => null),
      getMaps(),
      getMvpRanking({ page: 1, size: 6 }),
      getRankings({ page: 1, size: 5 }),
    ])
    overview.value = summary || {}
    events.value = eventPage?.list || []
    if (scheduleData?.list) {
      const realList = scheduleData.list.map(asMatch)
      liveMatches.value = realList.filter((item) => item.status === 'live').slice(0, 3)
      upcomingMatches.value = realList.filter((item) => item.status === 'upcoming').slice(0, 3)
    } else {
      const [livePage, upcomingPage] = await Promise.all([
        getMatches({ status: 'live', page: 1, size: 3 }),
        getMatches({ status: 'upcoming', page: 1, size: 3 }),
      ])
      liveMatches.value = (livePage?.list || []).map(asMatch)
      upcomingMatches.value = (upcomingPage?.list || []).map(asMatch)
    }
    maps.value = (mapData?.items || []).slice().sort((a, b) => Number(b.match_count) - Number(a.match_count))
    players.value = mvpData?.list || []
    topTeams.value = rankData?.list || []
    feed.value = createSeedPosts().slice(0, 2)
    const now = new Date()
    updatedAt.value = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
    heroIndex.value = 0
    startHero()
  } catch (err) {
    error.value = err?.message || '数据加载失败'
  } finally {
    loading.value = false
  }
}

function startHero() {
  clearInterval(heroTimer)
  if (heroEvents.value.length > 1) {
    heroTimer = setInterval(() => {
      heroIndex.value = (heroIndex.value + 1) % heroEvents.value.length
    }, 4800)
  }
}

function openEvent(event) {
  if (!event) return
  nav(`/pages/matches/matches?event_id=${event.id}&event_name=${encodeURIComponent(event.name)}`)
}

function notify() {
  globalThis.uni?.showToast?.({ title: `直播中 ${liveCount.value} 场 · 待开赛 ${upcomingCount.value} 场` })
}

watch(heroEvents, (list) => {
  if (heroIndex.value >= list.length) heroIndex.value = 0
})

onMounted(load)
onUnmounted(() => clearInterval(heroTimer))
</script>

<template>
  <view class="page discover">
    <header class="d-top">
      <div class="brand">
        <div class="brand-logo">GO<span>2</span></div>
        <div>
          <div class="brand-name">CS：GO2玩家系统</div>
          <div class="brand-sub">PLAYER ARENA</div>
        </div>
      </div>
      <div class="top-actions">
        <button class="icon-btn" type="button" aria-label="搜索" @click="nav('/pages/list/list?focus=1')">
          <AppIcon name="search" :size="19" />
        </button>
        <button class="icon-btn" type="button" aria-label="动态" @click="notify">
          <AppIcon name="bell" :size="19" />
          <i v-if="liveCount" class="bell-dot"></i>
        </button>
      </div>
    </header>

    <view class="search-bar" @click="nav('/pages/list/list?focus=1')">
      <AppIcon name="search" :size="16" />
      <span class="search-placeholder">搜索战队、选手、赛事或地图</span>
      <span class="search-hot"><AppIcon name="fire" :size="11" /> 热搜</span>
    </view>

    <template v-if="loading">
      <view class="skeleton hero-skeleton"></view>
      <view class="quick-card ghost-card">
        <view v-for="n in 10" :key="n" class="quick-skeleton">
          <view class="skeleton circle"></view>
          <view class="skeleton line"></view>
        </view>
      </view>
      <view class="section-head"><h3 class="section-title">焦点对决</h3></view>
      <view class="skeleton card-skeleton"></view>
      <view class="skeleton card-skeleton"></view>
    </template>

    <view v-else-if="error" class="state error">
      <AppIcon name="info" :size="26" />
      <view style="margin-top: 8px">{{ error }}</view>
      <button class="btn primary small" type="button" @click="load">重新加载</button>
    </view>

    <template v-else>
      <!-- 顶部焦点赛事轮播 -->
      <view v-if="currentHero" class="hero-wrap">
        <transition name="fade" mode="out-in">
          <view :key="currentHero.id" class="hero" :style="heroStyle" @click="openEvent(currentHero)">
            <img class="hero-radar" :src="heroRadar" alt="" aria-hidden="true" />
            <div class="hero-glow"></div>
            <div class="hero-content">
              <div class="hero-tags">
                <span class="hero-status" :class="currentHero.status">
                  <i v-if="currentHero.status === 'ongoing'"></i>{{ currentHero.status_label || (currentHero.status === 'ongoing' ? '进行中' : '未开始') }}
                </span>
                <span class="hero-tier">{{ currentHero.tier_label || currentHero.tier || 'A 级' }}</span>
                <span class="hero-date">{{ formatDateRange(currentHero.start_date, currentHero.end_date) }}</span>
              </div>
              <h2 class="hero-name">{{ currentHero.name }}</h2>
              <p class="hero-desc">{{ currentHero.description || 'CS2 职业赛事，精彩对决正在进行' }}</p>
              <div class="hero-meta">
                <span v-if="currentHero.location"><AppIcon name="pin" :size="12" />{{ currentHero.location }}</span>
                <span><AppIcon name="trophy" :size="12" />{{ currentHero.match_count || 0 }} 场</span>
                <span><AppIcon name="bolt" :size="12" />{{ formatMoney(currentHero.prize_pool) }}</span>
              </div>
              <div class="hero-cta">查看赛事 <AppIcon name="arrow-right" :size="14" /></div>
            </div>
          </view>
        </transition>
        <div v-if="heroEvents.length > 1" class="hero-dots">
          <button
            v-for="(item, index) in heroEvents"
            :key="item.id"
            type="button"
            :class="{ on: index === heroIndex }"
            :aria-label="`切换到 ${item.name}`"
            @click="heroIndex = index"
          ></button>
        </div>
      </view>

      <!-- 小游戏入口：炙热沙城自走棋 -->
      <button class="game-entry" type="button" @click="nav('/pages/autochess/autochess')">
        <span class="ge-stripe" aria-hidden="true"></span>
        <span class="ge-grid" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></span>
        <span class="ge-text">
          <em class="ge-kicker">小游戏 · 15 关闯关</em>
          <b>炙热沙城自走棋</b>
          <small>招募 CS2 探员 · 凑羁绊 · 自动开打</small>
        </span>
        <span class="ge-go">开一局 <AppIcon name="arrow-right" :size="13" /></span>
      </button>

      <!-- 快捷入口 -->
      <view class="quick-card">
        <button v-for="(item, idx) in entries" :key="item.label" class="quick-item" type="button" @click="nav(item.to)">
          <span class="quick-top">
            <i class="quick-num">{{ String(idx + 1).padStart(2, '0') }}</i>
            <span class="quick-ic"><AppIcon :name="item.icon" :size="17" /></span>
          </span>
          <b>{{ item.label }}</b>
          <small>{{ item.desc }}</small>
        </button>
      </view>

      <!-- 焦点对决 -->
      <view class="section-head">
        <div>
          <h3 class="section-title">焦点对决</h3>
          <div class="section-sub">直播中 {{ liveCount }} 场 · 待开赛 {{ upcomingCount }} 场</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/matches/matches')">
          全部赛事 <AppIcon name="chevron-right" :size="13" />
        </button>
      </view>
      <template v-if="focusMatches.length">
        <MatchCard v-for="item in focusMatches" :key="item.id" :match="item" />
      </template>
      <view v-else class="state">暂无近期比赛</view>

      <!-- 地图图池 -->
      <view class="section-head">
        <div>
          <h3 class="section-title">地图图池</h3>
          <div class="section-sub">本赛季 8 张现役地图出场统计</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/maps/maps')">
          地图图库 <AppIcon name="chevron-right" :size="13" />
        </button>
      </view>
      <div class="map-scroll">
        <div
          v-for="item in maps"
          :key="item.slug"
          class="map-mini"
          :style="{ '--map-accent': item.accent || '#c9410b' }"
          @click="nav(`/pages/maps/maps?map=${item.slug}`)"
        >
          <div class="map-mini-top">
            <img :src="assetUrl(item.icon)" :alt="item.label" />
            <span class="map-count">{{ item.match_count }} 场</span>
          </div>
          <b>{{ item.label }}</b>
          <small>{{ item.name_cn }}</small>
          <div class="map-bar"><i :style="{ width: mapWidth(item.ratio) }"></i></div>
        </div>
      </div>

      <!-- 明星选手 -->
      <view class="section-head">
        <div>
          <h3 class="section-title">明星选手</h3>
          <div class="section-sub">本赛季 MVP 榜前列</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/data/data?focus=mvp')">
          完整榜单 <AppIcon name="chevron-right" :size="13" />
        </button>
      </view>
      <div class="player-scroll">
        <div v-for="item in players" :key="item.id" class="player-mini" @click="nav(`/pages/player/player?id=${item.id}`)">
          <div class="avatar-ring">
            <img :src="assetUrl(item.avatar_url)" :alt="item.nickname" loading="lazy" />
          </div>
          <b>{{ item.nickname }}</b>
          <small>{{ item.team_short_name || item.team_name }}</small>
          <div class="player-pills">
            <span class="rating-pill">{{ Number(item.rating || 0).toFixed(2) }}</span>
            <span class="mvp-pill">{{ item.mvp_count }} MVP</span>
          </div>
        </div>
      </div>

      <!-- 社区热议 -->
      <view class="section-head">
        <div>
          <h3 class="section-title">社区热议</h3>
          <div class="section-sub">玩家们正在讨论什么</div>
        </div>
        <button class="section-more" type="button" @click="nav('/pages/community/community')">
          进入社区 <AppIcon name="chevron-right" :size="13" />
        </button>
      </view>
      <view class="post-preview card">
        <div v-for="post in feed" :key="post.id" class="post-row" @click="nav('/pages/community/community')">
          <span class="tag">{{ post.category }}</span>
          <strong>{{ post.title }}</strong>
          <div class="post-meta">
            <span>{{ post.author }}</span>
            <span>{{ relativeTime(post.createdAt) }}</span>
            <span class="post-like"><AppIcon name="heart" :size="12" />{{ post.likes }}</span>
            <span><AppIcon name="message" :size="12" />{{ (post.comments || []).length }}</span>
          </div>
        </div>
        <button class="post-more" type="button" @click="nav('/pages/community/community')">
          去社区发帖聊聊 <AppIcon name="arrow-right" :size="13" />
        </button>
      </view>

      <!-- 战队榜首横条 -->
      <view v-if="topTeams.length" class="top-strip card" @click="nav('/pages/teams/teams')">
        <div class="top-strip-head">
          <span class="top-strip-title"><AppIcon name="medal" :size="15" /> 积分榜领跑</span>
          <span class="muted">查看全部 <AppIcon name="chevron-right" :size="12" /></span>
        </div>
        <div class="top-strip-list">
          <div v-for="team in topTeams.slice(0, 3)" :key="team.id" class="top-strip-item">
            <span class="rank" :class="`r${team.rank}`">{{ team.rank }}</span>
            <TeamLogo :name="team.short_name || team.name" :size="28" />
            <b>{{ team.short_name || team.name }}</b>
            <span class="points">{{ team.ranking_points }}</span>
          </div>
        </div>
      </view>

      <!-- AI 推荐入口 -->
      <div class="ai-banner" @click="nav('/pages/recommend/recommend')">
        <div class="ai-orb"><AppIcon name="sparkles" :size="23" /></div>
        <div class="grow">
          <b>AI 智能选赛</b>
          <p>告诉我你关注的战队和赛区，帮你挑最值得看的比赛</p>
        </div>
        <span class="ai-go"><AppIcon name="arrow-right" :size="16" /></span>
      </div>

      <!-- 抖音文章口令大栏 -->
      <DouyinShareBar />

      <div class="discover-foot">
        <span><i class="foot-dot"></i> 数据更新于 {{ updatedAt }}</span>
        <span>Spark · Hive · Django 数据链路</span>
      </div>
    </template>
  </view>
</template>

<style scoped>
.discover { padding-top: env(safe-area-inset-top); }

.d-top { display: flex; align-items: center; justify-content: space-between; padding: 10px 2px 6px; }
.brand { display: flex; align-items: center; gap: 10px; }
.brand-logo {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 13px;
  background: #e66430;
  color: #110f0d;
  font-size: 15px;
  font-weight: 900;
  letter-spacing: -0.03em;
  box-shadow: none;
}
.brand-logo span { font-size: 10px; font-weight: 800; margin-left: 1px; margin-top: 4px; }
.brand-name { font-size: 18px; font-weight: 800; letter-spacing: 0.02em; line-height: 1.15; }
.brand-sub { margin-top: 3px; font-size: 8.5px; letter-spacing: 0.18em; color: var(--muted); font-weight: 650; }
.top-actions { display: flex; gap: 8px; }
.top-actions .icon-btn { position: relative; }
.bell-dot { position: absolute; top: 6px; right: 8px; width: 7px; height: 7px; border-radius: 50%; background: #ef796c; box-shadow: 0 0 0 2px #191715; }

.search-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding: 0 12px;
  margin: 6px 0 12px;
  border-radius: 13px;
  background: rgba(255, 255, 255, 0.055);
  border: 1px solid rgba(255, 255, 255, 0.06);
  color: var(--muted);
  font-size: 12.5px;
}
.search-placeholder { flex: 1; }
.search-hot { display: inline-flex; align-items: center; gap: 3px; padding: 3px 8px; border-radius: 5px; background: rgba(217, 173, 98, 0.13); color: var(--amber); font-size: 10px; font-weight: 650; }

/* Hero */
.hero-wrap { position: relative; }
.hero {
  position: relative;
  min-height: 196px;
  padding: 16px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.11);
  overflow: hidden;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.38);
  cursor: pointer;
}
.hero-radar {
  position: absolute;
  right: -42px;
  bottom: -44px;
  width: 210px;
  height: 210px;
  object-fit: contain;
  opacity: 0.24;
  filter: saturate(0.7) brightness(1.15);
  transform: rotate(-8deg);
  pointer-events: none;
}
.hero-glow {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 86% 16%, var(--hero-glow, rgba(201, 65, 11, 0.3)), transparent 54%);
  pointer-events: none;
}
.hero-content { position: relative; z-index: 1; display: flex; flex-direction: column; height: 100%; }
.hero-tags { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.hero-status {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.14);
  font-size: 10px;
  font-weight: 700;
  color: #ffffff;
  backdrop-filter: blur(6px);
}
.hero-status.ongoing { background: rgba(239, 121, 108, 0.28); color: #fbddd9; }
.hero-status.ongoing i { width: 5px; height: 5px; border-radius: 50%; background: #f2978d; animation: livePulse 1.3s infinite; }
.hero-status.upcoming { background: rgba(128, 163, 192, 0.26); color: #dfe8ef; }
@keyframes livePulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
.hero-tier { padding: 3px 8px; border-radius: 5px; background: rgba(217, 173, 98, 0.18); color: #efd8b1; font-size: 10px; font-weight: 700; }
.hero-date { font-size: 10.5px; color: rgba(255, 255, 255, 0.72); font-weight: 550; }
.hero-name { margin: 12px 0 6px; max-width: 88%; font-size: 22px; line-height: 1.24; font-weight: 800; letter-spacing: 0.01em; color: #ffffff; text-shadow: 0 2px 14px rgba(0, 0, 0, 0.35); }
.hero-desc { margin: 0; max-width: 92%; font-size: 11.5px; line-height: 1.5; color: rgba(255, 255, 255, 0.7); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.hero-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: 12px; font-size: 10.5px; color: rgba(255, 255, 255, 0.78); }
.hero-meta span { display: inline-flex; align-items: center; gap: 3px; }
.hero-cta {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 13px;
  padding: 7px 12px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.94);
  color: #211d1a;
  font-size: 11.5px;
  font-weight: 750;
}
.hero-dots { display: flex; justify-content: center; gap: 5px; margin-top: 9px; }
.hero-dots button { width: 5px; height: 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.22); transition: all 0.25s; }
.hero-dots button.on { width: 16px; background: var(--accent); }

/* 快捷入口 */
.quick-card {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px 0;
  margin-top: 14px;
  padding: 14px 4px 12px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1c1917);
  border: 1px solid var(--line);
}
.quick-item { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 0; }
.quick-ic {
  width: 38px;
  height: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  margin-bottom: 2px;
  color: #110f0d;
}
.quick-ic.cyan { background: #e97141; box-shadow: none; }
.quick-ic.amber { background: #e6c284; box-shadow: 0 6px 14px rgba(217, 173, 98, 0.22); }
.quick-ic.blue { background: #a2bcd1; box-shadow: 0 6px 14px rgba(128, 163, 192, 0.22); color: #ffffff; }
.quick-ic.purple { background: #e9d9c6; box-shadow: 0 6px 14px rgba(222, 197, 167, 0.22); color: #ffffff; }
.quick-ic.pink { background: #e6b3b7; box-shadow: 0 6px 14px rgba(217, 141, 146, 0.22); color: #ffffff; }
.quick-item b { font-size: 11px; font-weight: 650; white-space: nowrap; }
.quick-item small { font-size: 8.5px; color: var(--muted); white-space: nowrap; }

/* 地图横滑 */
.map-scroll { display: flex; gap: 9px; overflow-x: auto; margin: 0 -14px; padding: 2px 14px 6px; scroll-snap-type: x proximity; }
.map-mini {
  flex: 0 0 112px;
  padding: 10px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  scroll-snap-align: start;
  transition: transform 0.16s, border-color 0.16s;
}
.map-mini:active { transform: scale(0.96); border-color: var(--map-accent); }
.map-mini-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.map-mini-top img { width: 46px; height: 46px; object-fit: contain; filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.35)); }
.map-count { font-size: 9px; color: var(--muted); padding: 2px 5px; border-radius: 6px; background: rgba(255, 255, 255, 0.055); }
.map-mini b { display: block; font-size: 13px; font-weight: 700; }
.map-mini small { display: block; margin-top: 1px; font-size: 10px; color: var(--muted); }
.map-bar { height: 3px; margin-top: 8px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
.map-bar i { display: block; height: 100%; border-radius: 5px; background: var(--map-accent, var(--accent)); }

/* 选手横滑 */
.player-scroll { display: flex; gap: 9px; overflow-x: auto; margin: 0 -14px; padding: 2px 14px 6px; }
.player-mini {
  flex: 0 0 118px;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 13px 8px 11px;
  border-radius: 14px;
  background: linear-gradient(165deg, #292521, #1d1a17);
  border: 1px solid var(--line);
  cursor: pointer;
}
.player-mini:active { transform: scale(0.97); }
.avatar-ring {
  width: 62px;
  height: 62px;
  border-radius: 50%;
  padding: 2px;
  background: linear-gradient(140deg, rgba(201, 65, 11, 0.85), rgba(128, 163, 192, 0.3));
  margin-bottom: 8px;
}
.avatar-ring img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; background: #1a1715; }
.player-mini b { font-size: 13px; font-weight: 750; max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.player-mini small { margin-top: 1px; font-size: 9.5px; color: var(--muted); max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.player-pills { display: flex; gap: 4px; margin-top: 8px; }
.rating-pill { padding: 2px 6px; border-radius: 6px; background: rgba(201, 65, 11, 0.14); color: var(--accent); font-size: 9.5px; font-weight: 750; }
.mvp-pill { padding: 2px 6px; border-radius: 6px; background: rgba(217, 173, 98, 0.13); color: var(--amber); font-size: 9.5px; font-weight: 650; }

/* 社区预览 */
.post-preview { padding: 4px 14px 12px; }
.post-row { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; padding: 12px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.055); cursor: pointer; }
.post-row strong { font-size: 13.5px; font-weight: 650; line-height: 1.42; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.post-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 9px; font-size: 10px; color: var(--muted); }
.post-meta span { display: inline-flex; align-items: center; gap: 3px; }
.post-like { color: #f3998f; }
.post-more { display: inline-flex; align-items: center; gap: 4px; margin-top: 11px; color: var(--accent); font-size: 12px; font-weight: 650; }

/* 积分榜横条 */
.top-strip { margin-top: 14px; padding: 12px 13px; cursor: pointer; }
.top-strip-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px; }
.top-strip-title { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; color: var(--text-2); }
.top-strip-list { display: flex; flex-direction: column; gap: 7px; }
.top-strip-item { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.top-strip-item b { flex: 1; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.top-strip-item .points { font-size: 11px; color: var(--accent); font-weight: 700; font-variant-numeric: tabular-nums; }
.rank { width: 16px; text-align: center; font-size: 11px; font-weight: 800; color: var(--muted); }
.rank.r1 { color: var(--amber); }
.rank.r2 { color: #d3dadf; }
.rank.r3 { color: #c6aa79; }

/* AI 横幅 */
.ai-banner {
  display: flex;
  align-items: center;
  gap: 11px;
  margin-top: 16px;
  padding: 14px;
  border-radius: 14px;
  background: linear-gradient(120deg, rgba(134, 168, 196, 0.28), rgba(201, 65, 11, 0.16) 55%, rgba(222, 197, 167, 0.2)), #201d1a;
  border: 1px solid rgba(178, 199, 217, 0.25);
  cursor: pointer;
}
.ai-orb {
  width: 44px;
  height: 44px;
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 14px;
  color: #ffffff;
  background: #a7bfd3;
  box-shadow: 0 8px 20px rgba(167, 191, 211, 0.35);
}
.ai-banner b { display: block; font-size: 14px; font-weight: 750; }
.ai-banner p { margin: 3px 0 0; font-size: 10.5px; line-height: 1.45; color: #b0bcc5; }
.ai-go { width: 30px; height: 30px; flex: 0 0 auto; display: flex; align-items: center; justify-content: center; border-radius: 50%; background: rgba(255, 255, 255, 0.12); color: #ffffff; }

.discover-foot { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 22px 0 6px; color: #5c7080; font-size: 9.5px; }
.discover-foot span { display: inline-flex; align-items: center; gap: 5px; }
.foot-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--green); box-shadow: 0 0 6px rgba(209, 106, 65, 0.7); }

/* 骨架 */
.hero-skeleton { height: 196px; border-radius: 14px; margin-top: 6px; }
.ghost-card { background: transparent; border-color: transparent; }
.quick-skeleton { display: flex; flex-direction: column; align-items: center; gap: 7px; }
.skeleton.circle { width: 42px; height: 42px; border-radius: 50%; }
.skeleton.line { width: 42px; height: 8px; border-radius: 5px; }
.card-skeleton { height: 98px; margin-bottom: 10px; }

/* ---------- v1.26.0 Broadcast Ink 覆写 ---------- */
.brand-logo { border-radius: 9px; background: var(--accent); color: var(--accent-ink); box-shadow: none; }
.brand-name { font-size: 19px; font-weight: 800; letter-spacing: 0.04em; }
.brand-sub { letter-spacing: 0.22em; font-size: 8.5px; color: var(--faint); }
.search-bar { height: 42px; border-radius: var(--radius-sm); background: var(--panel); border: 1px solid var(--line); }
.search-hot { border-radius: 4px; background: transparent; border: 1px solid rgba(219, 162, 63, 0.4); padding: 2px 6px; }

.hero { border-radius: var(--radius); border: 1px solid var(--line-strong); box-shadow: none; padding: 16px 16px 15px; }
.hero-status, .hero-tier { border-radius: 4px; background: rgba(12, 12, 13, 0.5); backdrop-filter: none; }
.hero-status { color: #f2ede3; border: 1px solid rgba(255, 255, 255, 0.22); font-family: var(--font-num); letter-spacing: 0.04em; }
.hero-status.ongoing { background: var(--red); border-color: var(--red); color: #fff; }
.hero-status.upcoming { background: transparent; border-color: rgba(255, 90, 31, 0.6); color: #ff9a70; }
.hero-tier { border: 1px solid rgba(219, 162, 63, 0.45); color: var(--amber); font-family: var(--font-num); }
.hero-date { color: rgba(242, 237, 227, 0.6); font-family: var(--font-num); letter-spacing: 0.04em; }
.hero-name { font-size: 23px; font-weight: 800; margin: 12px 0 6px; text-shadow: none; letter-spacing: 0.01em; }
.hero-desc { color: rgba(242, 237, 227, 0.62); }
.hero-meta { color: rgba(242, 237, 227, 0.72); font-family: var(--font-num); letter-spacing: 0.02em; }
.hero-cta { border-radius: 6px; background: var(--accent); color: var(--accent-ink); font-weight: 750; padding: 7px 13px; }
.hero-radar { opacity: 0.16; filter: grayscale(0.4) brightness(1.2); }
.hero-dots button { height: 3px; border-radius: 2px; background: rgba(255, 255, 255, 0.18); }
.hero-dots button.on { width: 20px; background: var(--accent); }

.quick-card { gap: 0; margin-top: 14px; padding: 0; border-radius: 0; background: transparent; border: 0; border-top: 1px solid var(--line); }
.quick-item { align-items: flex-start; gap: 3px; padding: 10px 2px 10px 0; border-bottom: 1px solid var(--line); text-align: left; transition: background 0.15s; }
.quick-item:active { background: rgba(255, 255, 255, 0.03); }
.quick-top { display: flex; width: 100%; align-items: center; justify-content: space-between; margin-bottom: 1px; }
.quick-num { font-family: var(--font-num); font-style: normal; font-size: 9px; font-weight: 700; letter-spacing: 0.08em; color: var(--faint); }
.quick-ic { width: auto; height: auto; border-radius: 0; margin: 0; padding: 0; color: var(--text-2); background: none !important; box-shadow: none !important; }
.quick-item b { font-size: 11.5px; font-weight: 700; }
.quick-item small { font-size: 8.5px; color: var(--faint); }

.map-mini { border-radius: var(--radius); background: var(--panel); }
.map-mini:active { border-color: var(--line-strong); transform: translateY(1px); }
.map-mini-top img { filter: none; }
.map-count { border-radius: 4px; background: transparent; border: 1px solid var(--line); font-family: var(--font-num); }
.map-mini b { font-weight: 750; letter-spacing: 0.02em; }
.map-bar { border-radius: 2px; }
.map-bar i { border-radius: 2px; background: var(--accent); }

.player-mini { border-radius: var(--radius); background: var(--panel); transition: border-color 0.16s, transform 0.16s; }
.player-mini:active { transform: translateY(1px); border-color: var(--line-strong); }
.avatar-ring { padding: 0; background: none; width: 60px; height: 60px; }
.avatar-ring img { border: 1px solid var(--line-strong); }
.player-mini b { font-weight: 750; }
.rating-pill { border-radius: 4px; background: rgba(255, 90, 31, 0.12); color: var(--accent); font-family: var(--font-num); font-size: 10.5px; }
.mvp-pill { border-radius: 4px; background: transparent; border: 1px solid rgba(219, 162, 63, 0.32); font-family: var(--font-num); font-size: 9.5px; }
.post-like { color: var(--accent); }
.post-row { border-bottom-color: var(--line); }
.top-strip-item .points { font-family: var(--font-num); }
.top-strip { border-left: 3px solid var(--amber); }

.ai-banner { margin-top: 16px; padding: 14px; border-radius: var(--radius); background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--accent); }
.ai-orb { width: 40px; height: 40px; border-radius: 9px; background: rgba(255, 90, 31, 0.12); color: var(--accent); box-shadow: none; }
.ai-banner b { font-size: 14px; font-weight: 750; }
.ai-banner p { color: var(--muted); }
.ai-go { width: auto; height: auto; border-radius: 0; background: none; color: var(--accent); }
.discover-foot { color: var(--faint); font-family: var(--font-num); letter-spacing: 0.05em; }
.foot-dot { box-shadow: none; }
.hero-skeleton { border-radius: var(--radius); }

/* ---------- v1.29.0 小游戏入口 ---------- */
.game-entry {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  margin-top: 12px;
  padding: 13px 12px 13px 15px;
  border-radius: var(--radius);
  border: 1px solid var(--line-strong);
  background: linear-gradient(128deg, #2a1a10 0%, #1b1613 52%, #131313 100%);
  text-align: left;
  overflow: hidden;
  transition: transform 0.15s ease, border-color 0.15s ease;
}
.game-entry:active { transform: translateY(1px); border-color: rgba(255, 90, 31, 0.5); }
.ge-stripe { position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--accent); }
.ge-grid { display: grid; grid-template-columns: repeat(3, 8px); grid-template-rows: repeat(2, 8px); gap: 3px; flex: 0 0 auto; }
.ge-grid i { display: block; border-radius: 2px; background: rgba(242, 237, 227, 0.16); }
.ge-grid i:nth-child(1), .ge-grid i:nth-child(6) { background: var(--accent); }
.ge-grid i:nth-child(3), .ge-grid i:nth-child(4) { background: rgba(219, 162, 63, 0.78); }
.ge-text { display: flex; flex-direction: column; gap: 1px; min-width: 0; flex: 1; }
.ge-kicker { font-style: normal; font-size: 8.5px; font-weight: 700; letter-spacing: 0.12em; color: var(--amber); }
.ge-text b { font-size: 16px; font-weight: 850; letter-spacing: 0.03em; line-height: 1.25; color: #fbf6ec; }
.ge-text small { font-size: 9.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ge-go {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 6px 9px;
  border-radius: 6px;
  background: var(--accent);
  color: var(--accent-ink);
  font-size: 10.5px;
  font-weight: 800;
  white-space: nowrap;
}
</style>
