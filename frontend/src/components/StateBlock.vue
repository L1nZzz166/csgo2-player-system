<script setup>
defineProps({
  loading: Boolean,
  error: { type: String, default: '' },
  empty: Boolean,
  emptyText: { type: String, default: '暂无数据' },
})
defineEmits(['retry'])
</script>

<template>
  <div v-if="loading" class="state">
    <i class="spinner" aria-hidden="true"></i>
    <span>加载中...</span>
  </div>
  <div v-else-if="error" class="state">
    <p>{{ error }}</p>
    <button type="button" class="btn" @click="$emit('retry')">重试</button>
  </div>
  <div v-else-if="empty" class="state">{{ emptyText }}</div>
  <slot v-else />
</template>
