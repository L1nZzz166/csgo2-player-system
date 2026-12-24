<script setup>
import { inject } from 'vue'
import AppIcon from './AppIcon.vue'

defineProps({
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  back: { type: Boolean, default: true },
  transparent: { type: Boolean, default: false },
})

const nav = inject('nav')
const goBack = inject('back')
</script>

<template>
  <header class="page-head" :class="{ transparent }">
    <button v-if="back" class="icon-btn" type="button" aria-label="返回" @click="goBack">
      <AppIcon name="arrow-left" :size="20" />
    </button>
    <div class="page-head-text">
      <h1>{{ title }}</h1>
      <p v-if="subtitle">{{ subtitle }}</p>
    </div>
    <div class="page-head-extra">
      <slot name="right" />
    </div>
  </header>
</template>
