<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import StateBlock from '@/components/StateBlock.vue'
import TeamLogo from '@/components/TeamLogo.vue'
import { fetchPlayers } from '@/api/players'
import { delayStyle, displayNum, formatPercent } from '@/utils/format'

const router = useRouter()
const keyword = ref('')
const state = ref({ loading: true, error: '', list: [] })
let timer = 0

async function load() {
  state.value.loading = true
  state.value.error = ''
  try {
    state.value.list = await fetchPlayers({ q: keyword.value.trim() })
  } catch (error) {
    state.value.list = []
    state.value.error = error.message || '加载失败'
  } finally {
    state.value.loading = false
  }
}

function onInput() {
  window.clearTimeout(timer)
  timer = window.setTimeout(load, 300)
}

function open(id) {
  if (id) router.push(`/players/${id}`)
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>选手</h1>
        <p>按昵称、战队搜索选手数据</p>
      </div>
      <input
        v-model="keyword"
        class="field search"
        type="search"
        placeholder="搜索选手 / 战队"
        @input="onInput"
      />
    </div>
    <div class="links">
      <router-link to="/players/mvp" class="chip">MVP 排名</router-link>
      <router-link to="/players/transfer" class="chip">转会记录</router-link>
      <router-link to="/pk" class="chip">选手 PK</router-link>
    </div>
    <div class="panel">
      <StateBlock :loading="state.loading" :error="state.error" :empty="!state.list.length" @retry="load">
        <table class="grid-table">
          <thead>
            <tr>
              <th>选手</th>
              <th>战队</th>
              <th>国家/地区</th>
              <th>Rating</th>
              <th>ADR</th>
              <th>KAST</th>
              <th>爆头率</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(player, index) in state.list"
              :key="player.id || player.name"
              class="rise-in"
              :style="delayStyle(index)"
              @click="open(player.id)"
            >
              <td>
                <div class="who">
                  <TeamLogo :name="player.name" :src="player.avatar" :size="34" />
                  <span>{{ player.name }}</span>
                </div>
              </td>
              <td>{{ player.teamName || '—' }}</td>
              <td>{{ player.country || '—' }}</td>
              <td class="num">{{ displayNum(player.rating, 2) }}</td>
              <td class="num">{{ displayNum(player.adr, 1) }}</td>
              <td class="num">{{ formatPercent(player.kast) }}</td>
              <td class="num">{{ formatPercent(player.hs) }}</td>
            </tr>
          </tbody>
        </table>
      </StateBlock>
    </div>
  </div>
</template>

<style scoped>
.search { width: min(280px, 100%); }
.links { display: flex; gap: 8px; margin: -4px 0 12px; }
.links .chip { display: inline-flex; align-items: center; }
.who { display: flex; align-items: center; gap: 8px; }
</style>
