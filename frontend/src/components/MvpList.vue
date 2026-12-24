<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import StateBlock from './StateBlock.vue'
import TeamLogo from './TeamLogo.vue'
import { delayStyle, displayNum } from '@/utils/format'

const props = defineProps({
  items: { type: Array, default: () => [] },
  loading: Boolean,
  error: { type: String, default: '' },
  limit: { type: Number, default: 0 },
  framed: { type: Boolean, default: true },
})
defineEmits(['retry'])

const router = useRouter()
const shown = computed(() => (props.limit > 0 ? props.items.slice(0, props.limit) : props.items))

function medal(rank) {
  if (rank === 1) return 'gold'
  if (rank === 2) return 'silver'
  if (rank === 3) return 'bronze'
  return ''
}
function open(id) {
  if (id) router.push(`/players/${id}`)
}
</script>

<template>
  <component :is="framed ? 'section' : 'div'" :class="{ panel: framed }">
    <header v-if="framed" class="panel-hd">
      <h2>选手MVP排名</h2>
      <router-link to="/players/mvp" class="more">更多</router-link>
    </header>
    <div :class="{ 'panel-bd': framed }">
      <StateBlock :loading="loading" :error="error" :empty="!shown.length" @retry="$emit('retry')">
        <ul class="list">
          <li
            v-for="(item, index) in shown"
            :key="item.id || item.name"
            class="row rise-in"
            :style="delayStyle(index)"
            @click="open(item.id)"
          >
            <span class="rk num" :class="medal(item.rank || index + 1)">{{ item.rank || index + 1 }}</span>
            <TeamLogo :name="item.name" :src="item.avatar" :size="26" />
            <span class="who">
              <strong class="ellipsis">{{ item.name }}</strong>
              <small class="ellipsis">{{ item.teamName || '自由选手' }}</small>
            </span>
            <b class="num">{{ item.mvpCount != null ? displayNum(item.mvpCount) : displayNum(item.rating, 2) }}</b>
          </li>
        </ul>
      </StateBlock>
    </div>
  </component>
</template>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; }
.row {
  display: grid;
  grid-template-columns: 24px 26px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 7px 4px;
  border-radius: 8px;
  cursor: pointer;
}
.row:hover { background: rgba(255, 255, 255, 0.03); }
.rk { text-align: center; color: var(--muted); font-weight: 600; }
.who { min-width: 0; display: grid; }
.who small { color: var(--faint); }
b { color: var(--accent); }
</style>
