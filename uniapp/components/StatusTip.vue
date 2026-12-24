<script setup>
defineProps({
  status: { type: String, default: '' },
  message: { type: String, default: '' },
})
const emit = defineEmits(['retry'])
</script>

<template>
  <view v-if="status === 'loading'" class="state">加载中…</view>
  <view v-else-if="status === 'empty'" class="state">暂无数据</view>
  <view v-else-if="status === 'error'" class="state error">
    <view>{{ message || '加载失败' }}</view>
    <button class="btn" type="button" @click="emit('retry')">重试</button>
  </view>
</template>
