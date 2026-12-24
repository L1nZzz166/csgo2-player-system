<script setup>
import { onMounted, ref } from 'vue'
import TransferList from '@/components/TransferList.vue'
import { fetchTransfers } from '@/api/transfers'

const state = ref({ loading: true, error: '', list: [] })

async function load() {
  state.value = { loading: true, error: '', list: [] }
  try {
    state.value.list = await fetchTransfers()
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
        <h1>转会记录</h1>
        <p>选手在战队之间的流动</p>
      </div>
      <router-link to="/players" class="more">选手列表</router-link>
    </div>
    <div class="panel shell">
      <TransferList :items="state.list" :loading="state.loading" :error="state.error" :framed="false" @retry="load" />
    </div>
  </div>
</template>

<style scoped>
.narrow { width: min(860px, calc(100% - 32px)); }
.shell { padding: 8px 12px 12px; }
</style>
