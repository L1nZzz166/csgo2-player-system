import { defineStore } from 'pinia'

export const useRegionStore = defineStore('region', {
  state: () => ({
    region: 'All',
  }),
  actions: {
    setRegion(value) {
      this.region = value || 'All'
    },
  },
})
