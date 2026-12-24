import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const uniTags = new Set(['view', 'text', 'scroll-view', 'image'])

export default defineConfig({
  // 部署到子路径时用 VITE_BASE=/h5/ 构建，例如 Nginx 把 H5 挂在 /h5/
  base: process.env.VITE_BASE || '/',
  // static 下的地图图标/雷达图原样复制到 dist 根目录（开发时 /maps、部署时 /h5/maps）
  publicDir: 'static',
  plugins: [
    vue({
      template: {
        compilerOptions: {
          isCustomElement: (tag) => uniTags.has(tag),
        },
      },
    }),
  ],
  server: {
    host: '127.0.0.1',
    port: 5174,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        // 页面源码也在 /api/request.js。带脚本后缀的请求留给 Vite，其余 /api 才转给后端。
        bypass(req) {
          const url = req.url || ''
          if (/\.(js|vue|css|map)(\?|$)/.test(url)) return url
        },
      },
      // 本地开发：/media 由本地静态媒体服务（frontend/public）提供，方便核对武器 / 探员 / 选手图片
      '/media': {
        target: process.env.VITE_MEDIA_TARGET || 'http://127.0.0.1:8002',
        changeOrigin: true,
      },
    },
  },
})
