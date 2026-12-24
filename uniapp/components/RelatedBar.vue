<script setup>
import { inject } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  title: { type: String, default: '下一步' },
  items: { type: Array, default: () => [] },
})
const nav = inject('nav')

function go(item) {
  if (item?.to) nav(item.to)
}
</script>

<template>
  <view v-if="items.length" class="related-bar">
    <span class="kicker related-kicker">{{ title }}</span>
    <div class="related-list">
      <button
        v-for="item in items"
        :key="item.label"
        class="related-link"
        :class="{ hot: item.hot }"
        type="button"
        @click="go(item)"
      >
        <span class="rel-ic"><AppIcon :name="item.icon || 'arrow-right'" :size="15" /></span>
        <span class="rel-text">
          <b>{{ item.label }}</b>
          <small v-if="item.desc">{{ item.desc }}</small>
        </span>
        <AppIcon name="chevron-right" :size="13" />
      </button>
    </div>
  </view>
</template>

<style scoped>
.related-bar { margin-top: 18px; display: flex; flex-direction: column; gap: 8px; }
.related-kicker { color: var(--faint); }
.related-list { display: flex; flex-direction: column; gap: 6px; }
.related-link {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 11px;
  text-align: left;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  color: var(--text-2);
  transition: border-color 0.16s, background 0.16s, transform 0.14s;
}
.related-link:active { transform: translateY(1px); border-color: var(--line-strong); background: var(--panel-2); }
.related-link.hot { border-left: 3px solid var(--accent); }
.rel-ic {
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: rgba(255, 90, 31, 0.1);
  color: var(--accent);
}
.rel-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.rel-text b { font-size: 12.5px; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rel-text small { font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.related-link > .app-icon { flex: 0 0 auto; color: var(--faint); }
</style>
