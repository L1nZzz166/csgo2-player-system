<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import TeamMark from '../../components/TeamMark.vue'
import TeamLogo from '../../components/TeamLogo.vue'
import { getBaseURL, getCommunityPosts, getTeams, setBaseURL } from '../../api/request'
import { getClientId } from '../../utils/community'
import { getMyBinding, maskSteamId } from '../../utils/mystats'
import {
  clearHistory,
  formatDateTime,
  getFavoriteTeams,
  getHistory,
  getNickname,
  relativeTime,
  setFavoriteTeams,
  setNickname,
} from '../../utils/ui'

const nav = inject('nav')
const toast = inject('toast')

const nickname = ref(getNickname())
const favorites = ref(getFavoriteTeams())
const history = ref(getHistory())
const teams = ref([])
const sheet = ref('')
const profileName = ref('')
const draftFavIds = ref([])
const apiBase = ref(getBaseURL())

// 社区统计改从后端获取（帖子/评论/点赞已落库多端同步）
const communityStats = ref({ posts: 0, liked: 0 })
const postCount = computed(() => communityStats.value.posts)
const likedCount = computed(() => communityStats.value.liked)
const primaryTeam = computed(() => favorites.value[0] || null)
const statsBinding = ref(getMyBinding())
const statsHint = computed(() => {
  const b = statsBinding.value
  if (!b) return '绑定 Steam，查看我的官匹战绩'
  return `已绑定 Steam · ${b.nickname || maskSteamId(b.steamid)}`
})

function openProfile() {
  profileName.value = nickname.value
  draftFavIds.value = favorites.value.map((item) => String(item.id))
  sheet.value = 'profile'
}

function toggleDraftFav(team) {
  const id = String(team.id)
  const index = draftFavIds.value.indexOf(id)
  if (index >= 0) draftFavIds.value.splice(index, 1)
  else draftFavIds.value.push(id)
}

function saveProfile() {
  nickname.value = setNickname(profileName.value)
  const picked = teams.value.filter((team) => draftFavIds.value.includes(String(team.id)))
  const merged = picked.map((team) => ({ id: team.id, name: team.name, short_name: team.short_name }))
  setFavoriteTeams(merged)
  favorites.value = getFavoriteTeams()
  sheet.value = ''
  toast('个人资料已保存')
}

function openHistory() {
  history.value = getHistory()
  sheet.value = 'history'
}

function openHistoryItem(item) {
  sheet.value = ''
  if (item?.path) nav(item.path)
}

function clearAllHistory() {
  clearHistory()
  history.value = []
  toast('浏览记录已清空')
}

function openSettings() {
  apiBase.value = getBaseURL()
  sheet.value = 'settings'
}

function resetBase() {
  apiBase.value = ''
}

function saveBase() {
  setBaseURL(apiBase.value.trim())
  sheet.value = ''
  toast('接口地址已保存，正在刷新…')
  setTimeout(() => location.reload(), 550)
}

function closeSheet() {
  sheet.value = ''
}

function historyIcon(type) {
  return { match: 'trophy', team: 'shield', player: 'user', map: 'map' }[type] || 'clock'
}

function go(path) {
  nav(path)
}

async function loadTeams() {
  try {
    const data = await getTeams({ page: 1, size: 100 })
    teams.value = data.list || []
  } catch {
    teams.value = []
  }
}

async function loadCommunityStats() {
  try {
    const data = await getCommunityPosts({ client_id: getClientId(), size: 100 })
    const list = Array.isArray(data?.list) ? data.list : []
    communityStats.value = {
      posts: list.filter((post) => post.own).length,
      liked: list.filter((post) => post.liked).length,
    }
  } catch {
    communityStats.value = { posts: 0, liked: 0 }
  }
}

onMounted(() => {
  nickname.value = getNickname()
  favorites.value = getFavoriteTeams()
  history.value = getHistory()
  statsBinding.value = getMyBinding()
  loadTeams()
  loadCommunityStats()
})
</script>

<template>
  <view class="page mine-page">
    <header class="page-head">
      <div class="page-head-text">
        <h1>我的</h1>
        <p>个人中心 · 关注偏好与本地记录</p>
      </div>
      <div class="page-head-extra">
        <button class="icon-btn" type="button" aria-label="设置" @click="openSettings">
          <AppIcon name="settings" :size="18" />
        </button>
      </div>
    </header>

    <!-- 个人卡片 -->
    <view class="profile-card">
      <div class="profile-glow"></div>
      <div class="profile-main">
        <TeamMark :name="nickname" :size="58" ring />
        <div class="grow">
          <div class="profile-name">
            <b>{{ nickname }}</b>
            <button class="edit-btn" type="button" aria-label="编辑资料" @click="openProfile">
              <AppIcon name="edit" :size="13" />
            </button>
          </div>
          <div class="profile-sub">
            <span class="level-pill">赛季观众</span>
            <span v-if="primaryTeam" class="team-pill">
              <TeamLogo :name="primaryTeam.short_name || primaryTeam.name" :size="16" />
              主队 {{ primaryTeam.short_name || primaryTeam.name }}
              <template v-if="favorites.length > 1"> +{{ favorites.length - 1 }}</template>
            </span>
            <span v-else class="team-pill empty" @click="openProfile">设置你的主队</span>
          </div>
        </div>
      </div>
      <div class="profile-stats">
        <button type="button" @click="openProfile"><b>{{ favorites.length }}</b><span>关注战队</span></button>
        <i></i>
        <button type="button" @click="openHistory"><b>{{ history.length }}</b><span>浏览记录</span></button>
        <i></i>
        <button type="button" @click="go('/pages/community/community')"><b>{{ postCount }}</b><span>我的帖子</span></button>
        <i></i>
        <button type="button" @click="go('/pages/community/community')"><b>{{ likedCount }}</b><span>点赞</span></button>
      </div>
    </view>

    <!-- 我的战绩入口 -->
    <button class="stats-banner" type="button" @click="go('/pages/mystats/mystats')">
      <span class="stats-banner-ic"><AppIcon name="crosshair" :size="20" /></span>
      <span class="stats-banner-text">
        <b>我的战绩</b>
        <small>{{ statsHint }}</small>
      </span>
      <span class="stats-banner-go">官匹 · 完美 · 5E<AppIcon name="chevron-right" :size="14" /></span>
    </button>

    <!-- 快捷工具 -->
    <div class="tool-grid">
      <button class="tool-item" type="button" @click="go('/pages/recommend/recommend')">
        <span class="tool-ic purple"><AppIcon name="sparkles" :size="20" /></span>
        <b>AI 推荐</b>
        <small>智能选赛</small>
      </button>
      <button class="tool-item" type="button" @click="go('/pages/maps/maps')">
        <span class="tool-ic amber"><AppIcon name="map" :size="20" /></span>
        <b>地图图库</b>
        <small>雷达与图池</small>
      </button>
      <button class="tool-item" type="button" @click="go('/pages/teams/teams')">
        <span class="tool-ic blue"><AppIcon name="shield" :size="20" /></span>
        <b>战队排行</b>
        <small>积分榜单</small>
      </button>
      <button class="tool-item" type="button" @click="go('/pages/data/data')">
        <span class="tool-ic cyan"><AppIcon name="chart" :size="20" /></span>
        <b>数据总览</b>
        <small>趋势与分布</small>
      </button>
    </div>

    <!-- 最近浏览 -->
    <div class="section-head">
      <h3 class="section-title">最近浏览</h3>
      <button v-if="history.length" class="section-more" type="button" @click="openHistory">
        全部 {{ history.length }} 条 <AppIcon name="chevron-right" :size="13" />
      </button>
    </div>
    <view v-if="history.length" class="card menu-card">
      <button
        v-for="item in history.slice(0, 4)"
        :key="`${item.type}-${item.id}`"
        class="menu-row"
        type="button"
        @click="openHistoryItem(item)"
      >
        <span class="menu-ic"><AppIcon :name="historyIcon(item.type)" :size="17" /></span>
        <span class="grow">
          <b>{{ item.title }}</b>
          <small>{{ item.subtitle || item.type }} · {{ relativeTime(item.ts) }}</small>
        </span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
    </view>
    <view v-else class="card empty-card">
      <AppIcon name="eye" :size="22" />
      <span>还没有浏览记录，去发现页看看比赛吧</span>
    </view>

    <!-- 功能菜单 -->
    <div class="section-head">
      <h3 class="section-title">更多功能</h3>
    </div>
    <view class="card menu-card">
      <button class="menu-row" type="button" @click="openProfile">
        <span class="menu-ic cyan"><AppIcon name="heart" :size="17" /></span>
        <span class="grow"><b>关注与资料</b><small>修改昵称、选择主队</small></span>
        <span class="menu-extra">{{ favorites.length }} 支关注</span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
      <button class="menu-row" type="button" @click="go('/pages/community/community')">
        <span class="menu-ic purple"><AppIcon name="community" :size="17" /></span>
        <span class="grow"><b>我的社区</b><small>查看已发布的帖子与讨论</small></span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
      <button class="menu-row" type="button" @click="openSettings">
        <span class="menu-ic amber"><AppIcon name="settings" :size="17" /></span>
        <span class="grow"><b>接口设置</b><small>自定义后端 API Base URL</small></span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
      <button class="menu-row" type="button" @click="sheet = 'about'">
        <span class="menu-ic blue"><AppIcon name="info" :size="17" /></span>
        <span class="grow"><b>关于项目</b><small>版本信息与技术架构</small></span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
    </view>

    <div class="mine-foot">
      <div class="foot-brand"><span class="foot-logo">GO2</span> CS：GO2玩家系统</div>
      <div>v1.34.0 · Spark · Hive · Django · Vue · Uniapp H5</div>
    </div>

    <!-- 资料弹层 -->
    <transition name="fade">
      <div v-if="sheet === 'profile'" class="sheet-mask" @click.self="closeSheet">
        <div class="sheet">
          <div class="sheet-grip"></div>
          <div class="sheet-head">
            <span class="sheet-title">个人资料</span>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closeSheet"><AppIcon name="close" :size="17" /></button>
          </div>
          <label class="sheet-label">昵称</label>
          <input v-model="profileName" class="input" maxlength="16" placeholder="给自己起个昵称" />
          <label class="sheet-label">关注战队（可多选，第一支作为主队）</label>
          <div class="team-picker">
            <button
              v-for="team in teams"
              :key="team.id"
              class="team-pick"
              :class="{ on: draftFavIds.includes(String(team.id)) }"
              type="button"
              @click="toggleDraftFav(team)"
            >
              <TeamLogo :name="team.short_name || team.name" :size="22" />
              <span>{{ team.short_name || team.name }}</span>
              <AppIcon v-if="draftFavIds.includes(String(team.id))" name="check" :size="12" />
            </button>
          </div>
          <div v-if="!teams.length" class="muted" style="padding: 8px 0">战队列表加载中，稍后再试…</div>
          <div class="sheet-actions">
            <button class="btn ghost" type="button" @click="closeSheet">取消</button>
            <button class="btn primary" type="button" @click="saveProfile">保存资料</button>
          </div>
        </div>
      </div>
    </transition>

    <!-- 浏览记录弹层 -->
    <transition name="fade">
      <div v-if="sheet === 'history'" class="sheet-mask" @click.self="closeSheet">
        <div class="sheet">
          <div class="sheet-grip"></div>
          <div class="sheet-head">
            <span class="sheet-title">浏览记录</span>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closeSheet"><AppIcon name="close" :size="17" /></button>
          </div>
          <template v-if="history.length">
            <button v-for="item in history" :key="`${item.type}-${item.id}`" class="menu-row sheet-row" type="button" @click="openHistoryItem(item)">
              <span class="menu-ic"><AppIcon :name="historyIcon(item.type)" :size="16" /></span>
              <span class="grow">
                <b>{{ item.title }}</b>
                <small>{{ item.subtitle || item.type }} · {{ formatDateTime(item.ts) }}</small>
              </span>
              <AppIcon name="chevron-right" :size="14" />
            </button>
            <button class="btn ghost block" type="button" style="margin-top: 12px" @click="clearAllHistory">
              <AppIcon name="trash" :size="15" /> 清空浏览记录
            </button>
          </template>
          <view v-else class="state">暂无浏览记录</view>
        </div>
      </div>
    </transition>

    <!-- 接口设置弹层 -->
    <transition name="fade">
      <div v-if="sheet === 'settings'" class="sheet-mask" @click.self="closeSheet">
        <div class="sheet">
          <div class="sheet-grip"></div>
          <div class="sheet-head">
            <span class="sheet-title">接口设置</span>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closeSheet"><AppIcon name="close" :size="17" /></button>
          </div>
          <label class="sheet-label">后端 API Base URL</label>
          <input v-model="apiBase" class="input" placeholder="留空则使用当前站点同源 /api" />
          <p class="setting-hint">留空表示走当前站点的同源 `/api/`，部署在 192.168.29.10 时无需修改；本地调试可填 `http://127.0.0.1:8000`。</p>
          <div class="setting-now">当前站点：{{ typeof location !== 'undefined' ? location.origin : '' }}</div>
          <div class="sheet-actions">
            <button class="btn ghost" type="button" @click="resetBase">重置默认</button>
            <button class="btn primary" type="button" @click="saveBase">保存并刷新</button>
          </div>
        </div>
      </div>
    </transition>

    <!-- 关于弹层 -->
    <transition name="fade">
      <div v-if="sheet === 'about'" class="sheet-mask" @click.self="closeSheet">
        <div class="sheet">
          <div class="sheet-grip"></div>
          <div class="sheet-head">
            <span class="sheet-title">关于项目</span>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closeSheet"><AppIcon name="close" :size="17" /></button>
          </div>
          <div class="about-block">
            <div class="about-brand"><span class="foot-logo big">GO2</span><div><b>CS：GO2玩家系统</b><small>v1.34.0 移动端 H5</small></div></div>
            <p>基于 CS2 职业赛事单张地图明细数据，覆盖采集、HDFS 存储、Hive 数仓、Spark 离线与实时计算、Django 接口到 Vue / Uniapp 展示的完整链路。</p>
          </div>
          <label class="sheet-label">技术栈</label>
          <div class="chips wrap">
            <span v-for="tech in ['Hadoop HDFS', 'Hive 3.1', 'Spark 3.5', 'Structured Streaming', 'MySQL 8', 'Django 4', 'DRF', 'Vue 3', 'Uniapp H5']" :key="tech" class="tag gray">{{ tech }}</span>
          </div>
          <label class="sheet-label">数据与素材</label>
          <p class="setting-hint">比赛、战队、选手与地图数据来自本项目的数仓与后端接口；地图图标/雷达与选手头像仅用于课程演示，版权归原权利人所有。</p>
          <div class="sheet-actions">
            <button class="btn primary block" type="button" @click="closeSheet">知道了</button>
          </div>
        </div>
      </div>
    </transition>
  </view>
</template>

<style scoped>
.mine-page { padding-top: env(safe-area-inset-top); }
.mine-page .page-head { margin-bottom: 10px; }

.stats-banner {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-top: 10px;
  padding: 11px 12px;
  border-radius: 14px;
  border: 1px solid rgba(201, 65, 11, 0.24);
  background: linear-gradient(120deg, rgba(201, 65, 11, 0.16), rgba(128, 163, 192, 0.08) 55%, var(--panel));
  text-align: left;
  overflow: hidden;
}
.stats-banner:active { transform: scale(0.99); }
.stats-banner-ic {
  width: 36px; height: 36px; flex-shrink: 0; border-radius: 11px;
  display: inline-flex; align-items: center; justify-content: center;
  color: #110f0e; background: #e97141;
  box-shadow: none;
}
.stats-banner-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.stats-banner-text b { font-size: 13.5px; font-weight: 780; color: #ffffff; }
.stats-banner-text small { font-size: 10px; color: rgba(215, 223, 230, 0.72); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stats-banner-go { display: inline-flex; align-items: center; gap: 2px; flex-shrink: 0; font-size: 9.5px; font-weight: 650; color: #eead93; white-space: nowrap; }

.profile-card {
  position: relative;
  padding: 16px 16px 12px;
  border-radius: 14px;
  background: linear-gradient(145deg, #36302a 0%, #2e2924 48%, #2b2622 100%);
  border: 1px solid rgba(225, 160, 135, 0.16);
  overflow: hidden;
  box-shadow: 0 16px 34px rgba(0, 0, 0, 0.3);
}
.profile-glow { position: absolute; right: -30px; top: -50px; width: 160px; height: 160px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 65, 11, 0.25), transparent 68%); pointer-events: none; }
.profile-main { position: relative; display: flex; align-items: center; gap: 12px; }
.profile-name { display: flex; align-items: center; gap: 6px; }
.profile-name b { font-size: 19px; font-weight: 800; color: #ffffff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.edit-btn { width: 24px; height: 24px; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; color: #d5dce2; background: rgba(255, 255, 255, 0.12); }
.profile-sub { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 7px; }
.level-pill { padding: 2px 7px; border-radius: 6px; font-size: 9.5px; font-weight: 700; color: #f0dab5; background: rgba(217, 173, 98, 0.16); }
.team-pill { display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px 2px 3px; border-radius: 5px; font-size: 10px; color: #dee6eb; background: rgba(255, 255, 255, 0.1); }
.team-pill.empty { padding: 3px 8px; color: #ebb5a0; background: rgba(201, 65, 11, 0.12); cursor: pointer; }
.profile-stats { position: relative; display: flex; align-items: center; justify-content: space-around; margin-top: 15px; padding-top: 12px; border-top: 1px solid rgba(255, 255, 255, 0.1); }
.profile-stats button { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px; }
.profile-stats b { font-size: 17px; font-weight: 800; color: #ffffff; font-variant-numeric: tabular-nums; line-height: 1.1; }
.profile-stats span { font-size: 9.5px; color: rgba(255, 255, 255, 0.58); }
.profile-stats i { width: 1px; height: 22px; background: rgba(255, 255, 255, 0.1); }

.tool-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 12px; }
.tool-item { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 12px 4px 10px; border-radius: 14px; background: linear-gradient(165deg, #292521, #1d1a17); border: 1px solid var(--line); }
.tool-item:active { transform: scale(0.96); }
.tool-ic { width: 38px; height: 38px; display: flex; align-items: center; justify-content: center; border-radius: 13px; margin-bottom: 3px; color: #110f0d; }
.tool-ic.cyan { background: #e97141; }
.tool-ic.amber { background: #e6c284; }
.tool-ic.blue { background: #a2bcd1; color: #ffffff; }
.tool-ic.purple { background: #e9d9c6; color: #ffffff; }
.tool-item b { font-size: 11.5px; font-weight: 650; }
.tool-item small { font-size: 8.5px; color: var(--muted); }

.menu-card { padding: 2px 13px; }
.menu-row { display: flex; align-items: center; gap: 10px; width: 100%; padding: 11px 0; text-align: left; }
.menu-row + .menu-row { border-top: 1px solid rgba(255, 255, 255, 0.05); }
.menu-row:active { opacity: 0.75; }
.menu-ic { width: 32px; height: 32px; flex: 0 0 auto; display: flex; align-items: center; justify-content: center; border-radius: 10px; color: var(--accent); background: rgba(201, 65, 11, 0.11); }
.menu-ic.purple { color: var(--purple); background: rgba(222, 197, 167, 0.12); }
.menu-ic.amber { color: var(--amber); background: rgba(217, 173, 98, 0.12); }
.menu-ic.blue { color: #a7c0d4; background: rgba(128, 163, 192, 0.12); }
.menu-row b { display: block; font-size: 12.5px; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.menu-row small { display: block; margin-top: 1px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.menu-row > .app-icon { flex: 0 0 auto; color: #5c7080; }
.menu-extra { flex: 0 0 auto; font-size: 10px; color: var(--muted); }
.empty-card { display: flex; flex-direction: column; align-items: center; gap: 7px; padding: 22px 12px; color: var(--muted); font-size: 11px; text-align: center; }
.sheet-row { padding: 9px 0; }

.mine-foot { display: flex; flex-direction: column; align-items: center; gap: 5px; padding: 22px 0 6px; font-size: 9.5px; color: #5c7080; }
.foot-brand { display: flex; align-items: center; gap: 6px; font-size: 11px; font-weight: 650; color: #899baa; }
.foot-logo { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border-radius: 7px; background: #e66430; color: #110f0d; font-size: 9px; font-weight: 900; }
.foot-logo.big { width: 42px; height: 42px; border-radius: 13px; font-size: 15px; }

.team-picker { display: flex; flex-wrap: wrap; gap: 7px; max-height: 210px; overflow-y: auto; padding: 2px 0; }
.team-pick { display: inline-flex; align-items: center; gap: 5px; padding: 5px 9px 5px 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.07); color: var(--text-2); font-size: 11px; }
.team-pick.on { background: rgba(201, 65, 11, 0.14); border-color: rgba(201, 65, 11, 0.4); color: #fcd9cb; font-weight: 650; }
.setting-hint { margin: 8px 0 0; font-size: 10.5px; line-height: 1.55; color: var(--muted); }
.setting-now { margin-top: 10px; padding: 8px 10px; border-radius: 10px; background: rgba(0, 0, 0, 0.22); font-size: 10.5px; color: var(--text-2); word-break: break-all; }
.about-block { padding: 2px 0 4px; }
.about-brand { display: flex; align-items: center; gap: 10px; margin-bottom: 9px; }
.about-brand b { display: block; font-size: 15px; font-weight: 750; }
.about-brand small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); }
.about-block p { margin: 0; font-size: 11.5px; line-height: 1.65; color: #b1bdc6; }

/* ---------- v1.30.0 Broadcast Ink 覆写 ---------- */
.profile-card { border-radius: var(--radius); background: linear-gradient(150deg, #241811 0%, #181410 46%, #131313 100%); border: 1px solid var(--line-strong); box-shadow: none; }
.level-pill, .team-pill { border-radius: 4px; }
.profile-stats b { font-family: var(--font-num); }
.stats-banner { border-radius: var(--radius); background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--accent); box-shadow: none; }
.stats-banner-ic { border-radius: 8px; box-shadow: none; }
.tool-grid { gap: 8px; }
.tool-item { align-items: flex-start; gap: 4px; padding: 11px 10px 10px; border-radius: var(--radius); background: var(--panel); border: 1px solid var(--line); text-align: left; transition: border-color 0.16s, transform 0.16s, background 0.16s; }
.tool-item:active { transform: translateY(1px); border-color: var(--line-strong); background: var(--panel-2); }
.tool-ic { width: 28px; height: 28px; margin-bottom: 4px; border-radius: 0; justify-content: flex-start; background: none !important; color: var(--accent); }
.tool-item b { font-size: 12px; font-weight: 750; }
.tool-item small { font-size: 9px; color: var(--faint); }
.menu-ic { border-radius: 7px; background: rgba(255, 90, 31, 0.08); }
.menu-card { padding: 2px 13px; border-radius: var(--radius); }
.mine-foot { color: var(--faint); font-family: var(--font-num); letter-spacing: 0.04em; }
</style>
