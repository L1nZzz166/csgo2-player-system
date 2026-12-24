import { defineStore } from 'pinia'
import { searchAll } from '@/api/search'

export const useSearchStore = defineStore('search', {
  state: () => ({
    keyword: '',
    loading: false,
    error: '',
    teams: [],
    players: [],
    events: [],
    open: false,
  }),
  actions: {
    async run(q) {
      const text = String(q || '')
      this.keyword = text
      if (!text.trim()) {
        this.teams = []
        this.players = []
        this.events = []
        this.error = ''
        this.loading = false
        this.open = false
        return
      }
      this.open = true
      this.loading = true
      this.error = ''
      try {
        const res = await searchAll(text.trim())
        if (this.keyword !== text) return
        this.teams = res.teams
        this.players = res.players
        this.events = res.events
      } catch (e) {
        if (this.keyword !== text) return
        this.error = e.message || '搜索失败'
        this.teams = []
        this.players = []
        this.events = []
      } finally {
        if (this.keyword === text) this.loading = false
      }
    },
    close() {
      this.open = false
    },
  },
})
