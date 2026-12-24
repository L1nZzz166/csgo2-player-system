<template>
  <div class="page">
    <div class="panel miss">
      <h1>页面不存在</h1>
      <p>这个地址没有对应的数据页面。</p>
      <router-link to="/" class="btn-primary">返回首页</router-link>
    </div>
  </div>
</template>

<style scoped>
.miss {
  padding: 48px 20px;
  text-align: center;
}
h1 { margin: 0 0 8px; }
p { color: var(--muted); }
.btn-primary { display: inline-flex; align-items: center; }
</style>
