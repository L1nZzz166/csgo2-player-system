<script setup>
import { onMounted, ref } from 'vue'
import MvpList from '@/components/MvpList.vue'
import { fetchMvpRanking } from '@/api/stats'

const state = ref({ loading: true, error: '', list: [] })

async function load() {
  state.value = { loading: true, error: '', list: [] }
  try {
    state.value.list = await fetchMvpRanking()
  } catch (error) {
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page narrow">
    <div class="page-head">
      <div>
        <h1>MVP 排名</h1>
        <p>按 Rating 查看选手榜单</p>
      </div>
      <router-link to="/players" class="more">全部选手</router-link>
    </div>
    <div class="panel shell">
      <MvpList :items="state.list" :loading="state.loading" :error="state.error" :framed="false" @retry="load" />
    </div>
  </div>
</template>

<style scoped>
.narrow { width: min(860px, calc(100% - 32px)); }
.shell { padding: 8px 12px 12px; }
</style>
