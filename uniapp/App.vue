<script setup>
import { computed, nextTick, onMounted, onUnmounted, provide, ref } from 'vue'
import pages from './pages.json'
import IndexPage from './pages/index/index.vue'
import MatchesPage from './pages/matches/matches.vue'
import CommunityPage from './pages/community/community.vue'
import DataPage from './pages/data/data.vue'
import MinePage from './pages/mine/mine.vue'
import ListPage from './pages/list/list.vue'
import DetailPage from './pages/detail/detail.vue'
import RecommendPage from './pages/recommend/recommend.vue'
import MapsPage from './pages/maps/maps.vue'
import TeamPage from './pages/team/team.vue'
import PlayerPage from './pages/player/player.vue'
import TeamsPage from './pages/teams/teams.vue'
import WeaponsPage from './pages/weapons/weapons.vue'
import WeaponPage from './pages/weapon/weapon.vue'
import AgentPage from './pages/agent/agent.vue'
import PredictPage from './pages/predict/predict.vue'
import MapSpotsPage from './pages/mapspots/mapspots.vue'
import ManagerPage from './pages/manager/manager.vue'
import BpPage from './pages/bp/bp.vue'
import LivePage from './pages/live/live.vue'
import MyStatsPage from './pages/mystats/mystats.vue'
import AutoChessPage from './pages/autochess/autochess.vue'
import AppIcon from './components/AppIcon.vue'

const views = {
  '/pages/index/index': IndexPage,
  '/pages/matches/matches': MatchesPage,
  '/pages/community/community': CommunityPage,
  '/pages/data/data': DataPage,
  '/pages/mine/mine': MinePage,
  '/pages/list/list': ListPage,
  '/pages/detail/detail': DetailPage,
  '/pages/recommend/recommend': RecommendPage,
  '/pages/maps/maps': MapsPage,
  '/pages/team/team': TeamPage,
  '/pages/player/player': PlayerPage,
  '/pages/teams/teams': TeamsPage,
  '/pages/weapons/weapons': WeaponsPage,
  '/pages/weapon/weapon': WeaponPage,
  '/pages/agent/agent': AgentPage,
  '/pages/predict/predict': PredictPage,
  '/pages/mapspots/mapspots': MapSpotsPage,
  '/pages/manager/manager': ManagerPage,
  '/pages/bp/bp': BpPage,
  '/pages/live/live': LivePage,
  '/pages/mystats/mystats': MyStatsPage,
  '/pages/autochess/autochess': AutoChessPage,
}

const tabs = [
  { path: '/pages/index/index', text: '发现', icon: 'compass' },
  { path: '/pages/matches/matches', text: '赛事', icon: 'trophy' },
  { path: '/pages/weapons/weapons', text: '武器', icon: 'weapon' },
  { path: '/pages/community/community', text: '社区', icon: 'community' },
  { path: '/pages/data/data', text: '数据总览', icon: 'chart' },
  { path: '/pages/mine/mine', text: '我的', icon: 'user' },
]

const path = ref('/pages/index/index')
const query = ref({})
const toast = ref('')
let toastTimer = 0

function readHash() {
  const raw = (location.hash || '#/pages/index/index').replace(/^#/, '') || '/pages/index/index'
  const [pathname, search = ''] = raw.split('?')
  const nextQuery = {}
  new URLSearchParams(search).forEach((value, key) => {
    nextQuery[key] = value
  })
  path.value = views[pathname] ? pathname : '/pages/index/index'
  query.value = nextQuery
  const item = pages.pages.find((page) => `/${page.path}` === path.value)
  document.title = item?.style?.navigationBarTitleText ? `${item.style.navigationBarTitleText} · CS：GO2玩家系统` : 'CS：GO2玩家系统'
  nextTick(() => window.scrollTo(0, 0))
}

function go(url) {
  const next = url.startsWith('/') ? url : `/${url}`
  const currentHash = `#${path.value}${Object.keys(query.value).length ? '?' : ''}`
  if (location.hash === `#${next}`) {
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  if (!location.hash && next === '/pages/index/index') {
    readHash()
    return
  }
  location.hash = next
}

function back() {
  if (window.history.length > 1) window.history.back()
  else go('/pages/index/index')
}

const current = computed(() => views[path.value])
const showTab = computed(() => tabs.some((item) => item.path === path.value))

function onToast(event) {
  toast.value = event.detail || ''
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = ''
  }, 1700)
}

provide('nav', go)
provide('back', back)
provide('toast', (text) => globalThis.uni?.showToast?.({ title: text }))

onMounted(() => {
  readHash()
  window.addEventListener('hashchange', readHash)
  window.addEventListener('uni-toast', onToast)
})
onUnmounted(() => {
  window.removeEventListener('hashchange', readHash)
  window.removeEventListener('uni-toast', onToast)
})
</script>

<template>
  <view class="app">
    <transition name="page" mode="out-in">
      <div :key="path + JSON.stringify(query)" class="view-root">
        <component :is="current" :query="query" />
      </div>
    </transition>
    <nav v-if="showTab" class="tabbar" aria-label="底部导航">
      <button
        v-for="item in tabs"
        :key="item.path"
        class="tab-item"
        :class="{ on: path === item.path }"
        type="button"
        :aria-current="path === item.path ? 'page' : undefined"
        @click="go(item.path)"
      >
        <span class="tab-ic"><AppIcon :name="item.icon" :size="21" :stroke="path === item.path ? 2.1 : 1.7" /></span>
        <span class="tab-text">{{ item.text }}</span>
      </button>
    </nav>
    <transition name="toast">
      <view v-if="toast" class="toast">{{ toast }}</view>
    </transition>
  </view>
</template>
