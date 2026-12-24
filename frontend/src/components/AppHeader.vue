<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSearchStore } from '@/stores/search'
import TeamLogo from './TeamLogo.vue'

const route = useRoute()
const router = useRouter()
const store = useSearchStore()
const box = ref(null)
const keyword = ref('')
let timer = 0

const nav = [
  { to: '/', label: '首页' },
  { to: '/matches', label: '赛程' },
  { to: '/events', label: '赛事' },
  { to: '/teams', label: '战队' },
  { to: '/players', label: '选手' },
  { to: '/maps', label: '地图' },
  { to: '/analytics', label: '数据' },
]

const empty = computed(() => !store.loading && !store.error && !store.teams.length && !store.players.length && !store.events.length)

function isOn(path) {
  if (path === '/') return route.path === '/'
  return route.path === path || route.path.startsWith(`${path}/`)
}

function onInput() {
  window.clearTimeout(timer)
  timer = window.setTimeout(() => store.run(keyword.value), 300)
}

function close() {
  store.close()
}

function go(path) {
  keyword.value = ''
  store.run('')
  router.push(path)
}

function onEnter() {
  const player = store.players[0]
  const team = store.teams[0]
  const event = store.events[0]
  if (player?.id) go(`/players/${player.id}`)
  else if (team?.id) go(`/teams/${team.id}`)
  else if (event?.id) go(`/events/${event.id}`)
}

function onDoc(event) {
  if (!box.value?.contains(event.target)) close()
}

watch(() => route.fullPath, close)
onMounted(() => document.addEventListener('pointerdown', onDoc))
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDoc)
  window.clearTimeout(timer)
})
</script>

<template>
  <header class="topbar">
    <router-link to="/" class="brand">
      <span class="mark" aria-hidden="true"></span>
      <span>CS：GO2玩家系统</span>
    </router-link>
    <nav class="nav">
      <router-link
        v-for="item in nav"
        :key="item.to"
        :to="item.to"
        class="nav-link"
        :class="{ on: isOn(item.to) }"
      >
        {{ item.label }}
      </router-link>
    </nav>
    <form class="search" @submit.prevent="onEnter">
      <div ref="box" class="search-box">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6" /><path d="M16 16l4 4" /></svg>
        <input
          v-model="keyword"
          class="search-input"
          type="search"
          placeholder="搜索选手、战队、赛事"
          @input="onInput"
          @focus="keyword.trim() && store.run(keyword)"
          @keydown.esc="close"
        />
        <div v-if="store.open" class="pop">
          <div v-if="store.loading" class="hint">搜索中...</div>
          <div v-else-if="store.error" class="hint">
            <p>{{ store.error }}</p>
            <button type="button" class="btn" @click="store.run(keyword)">重试</button>
          </div>
          <div v-else-if="empty" class="hint">无相关结果</div>
          <template v-else>
            <section v-if="store.teams.length">
              <h3>战队</h3>
              <button v-for="item in store.teams" :key="`t-${item.id}`" type="button" class="hit" @click="go(`/teams/${item.id}`)">
                <TeamLogo :name="item.name" :src="item.logo" :size="22" />
                <span class="ellipsis">{{ item.name }}</span>
              </button>
            </section>
            <section v-if="store.players.length">
              <h3>选手</h3>
              <button v-for="item in store.players" :key="`p-${item.id}`" type="button" class="hit" @click="go(`/players/${item.id}`)">
                <TeamLogo :name="item.name" :src="item.avatar" :size="22" />
                <span class="ellipsis">{{ item.name }}</span>
                <em>{{ item.teamName }}</em>
              </button>
            </section>
            <section v-if="store.events.length">
              <h3>赛事</h3>
              <button v-for="item in store.events" :key="`e-${item.id}`" type="button" class="hit" @click="go(`/events/${item.id}`)">
                <span class="ellipsis">{{ item.name }}</span>
              </button>
            </section>
          </template>
        </div>
      </div>
    </form>
  </header>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 22px;
  height: 60px;
  padding: 0 22px;
  background: rgba(15, 17, 21, 0.94);
  border-bottom: 1px solid var(--line);
  backdrop-filter: blur(12px);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.mark {
  width: 26px;
  height: 26px;
  border: 2px solid var(--accent);
  border-radius: 7px;
  position: relative;
}
.mark::before,
.mark::after {
  content: "";
  position: absolute;
  background: var(--accent);
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}
.mark::before { width: 12px; height: 2px; }
.mark::after { width: 2px; height: 12px; }
.nav {
  display: flex;
  align-items: stretch;
  height: 60px;
  min-width: 0;
  overflow-x: auto;
}
.nav::-webkit-scrollbar { display: none; }
.nav-link {
  position: relative;
  display: inline-flex;
  align-items: center;
  margin-right: 22px;
  color: var(--muted);
  white-space: nowrap;
}
.nav-link::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  background: var(--accent);
  transform: scaleX(0);
  transform-origin: center;
  transition: transform 0.25s ease;
}
.nav-link:hover,
.nav-link.on { color: var(--text); }
.nav-link:hover::after,
.nav-link.on::after { transform: scaleX(1); }
.search { margin-left: auto; width: 240px; flex: 0 0 auto; }
.search-box { position: relative; }
.search-box svg {
  position: absolute;
  left: 10px;
  top: 8px;
  width: 16px;
  height: 16px;
  fill: none;
  stroke: var(--faint);
  stroke-width: 2;
}
.search-input {
  width: 100%;
  height: 34px;
  border-radius: 17px;
  border: 1px solid transparent;
  background: var(--bg-2);
  padding: 0 12px 0 32px;
  outline: none;
}
.search-input:focus { border-color: var(--accent); }
.pop {
  position: absolute;
  top: 40px;
  right: 0;
  width: 320px;
  max-height: 420px;
  overflow: auto;
  background: var(--bg-2);
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: var(--shadow);
  padding: 6px;
}
.hint { padding: 16px 8px; text-align: center; color: var(--muted); }
.hint p { margin: 0 0 8px; }
.pop h3 {
  margin: 6px 8px;
  color: var(--faint);
  font-size: 12px;
  font-weight: 500;
}
.hit {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  text-align: left;
}
.hit:hover { background: rgba(255, 255, 255, 0.04); }
.hit em { margin-left: auto; color: var(--faint); font-style: normal; font-size: 12px; }
@media (max-width: 860px) {
  .topbar { height: auto; flex-wrap: wrap; padding: 10px 14px; gap: 8px 14px; }
  .nav { height: 40px; order: 3; width: 100%; }
  .search { width: auto; flex: 1; }
}
@media (prefers-reduced-motion: reduce) {
  .nav-link::after { transition: none; }
}
</style>
