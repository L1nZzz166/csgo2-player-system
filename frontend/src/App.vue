<script setup>
import AppHeader from '@/components/AppHeader.vue'
</script>

<template>
  <div class="layout">
    <AppHeader />
    <main class="main">
      <router-view />
    </main>
    <footer class="foot">CS：GO2玩家系统</footer>
  </div>
</template>
