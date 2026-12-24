<script setup>
import AppHeader from '@/components/AppHeader.vue'
</script>

<template>
  <div class="layout">
    <AppHeader />
    <main class="main">
      <router-view />
    </main>
    <footer class="foot">CS赛事数据中心</footer>
  </div>
</template>
