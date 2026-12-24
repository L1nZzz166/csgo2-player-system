import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '@/views/HomeView.vue'
import MatchesView from '@/views/MatchesView.vue'
import EventsView from '@/views/EventsView.vue'
import EventDetailView from '@/views/EventDetailView.vue'
import TeamsView from '@/views/TeamsView.vue'
import TeamDetailView from '@/views/TeamDetailView.vue'
import PlayersView from '@/views/PlayersView.vue'
import PlayerDetailView from '@/views/PlayerDetailView.vue'
import AnalyticsView from '@/views/AnalyticsView.vue'
import MapsView from '@/views/MapsView.vue'
import MvpView from '@/views/MvpView.vue'
import TransferView from '@/views/TransferView.vue'
import PkView from '@/views/PkView.vue'
import NotFoundView from '@/views/NotFoundView.vue'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior() {
    return { top: 0 }
  },
  routes: [
    { path: '/', name: 'home', component: HomeView, meta: { title: '首页' } },
    { path: '/matches', name: 'matches', component: MatchesView, meta: { title: '赛程' } },
    { path: '/events', name: 'events', component: EventsView, meta: { title: '赛事' } },
    { path: '/events/:id', name: 'event-detail', component: EventDetailView, meta: { title: '赛事详情' } },
    { path: '/teams', name: 'teams', component: TeamsView, meta: { title: '战队' } },
    { path: '/teams/:id', name: 'team-detail', component: TeamDetailView, meta: { title: '战队详情' } },
    { path: '/players', name: 'players', component: PlayersView, meta: { title: '选手' } },
    { path: '/players/mvp', name: 'mvp', component: MvpView, meta: { title: 'MVP排名' } },
    { path: '/players/transfer', name: 'transfer', component: TransferView, meta: { title: '转会记录' } },
    { path: '/players/:id', name: 'player-detail', component: PlayerDetailView, meta: { title: '选手详情' } },
    { path: '/maps', name: 'maps', component: MapsView, meta: { title: '地图图池' } },
    { path: '/analytics', name: 'analytics', component: AnalyticsView, meta: { title: '数据分析' } },
    { path: '/pk', name: 'pk', component: PkView, meta: { title: '选手对比' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundView, meta: { title: '页面不存在' } },
  ],
})

router.afterEach((to) => {
  const base = 'CS：GO2玩家系统'
  document.title = to.meta.title ? `${to.meta.title} - ${base}` : base
})

export default router
