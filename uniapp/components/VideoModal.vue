<script setup>
import { onMounted, onUnmounted } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  video: { type: Object, required: true },
  who: { type: String, default: '' },
  tag: { type: String, default: 'B站实战高光' },
  note: { type: String, default: '第三方实战剪辑，非本段复盘对应录像' },
  showReplay: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'replay'])

function openBili() {
  const url = props.video?.url
  if (!url || typeof window === 'undefined') return
  window.open(url, '_blank', 'noopener,noreferrer')
}
function onKeydown(event) {
  if (event.key === 'Escape') emit('close')
}
onMounted(() => {
  if (typeof window !== 'undefined') window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  if (typeof window !== 'undefined') window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <view
    class="video-modal"
    role="dialog"
    aria-modal="true"
    :aria-label="`${who ? who + ' ' : ''}${tag}`"
  >
    <view class="vm-backdrop" @click="$emit('close')"></view>
    <view class="vm-card">
      <view class="vm-head">
        <span class="vm-tag"><i></i> {{ tag }}</span>
        <span class="vm-who">{{ who }}</span>
        <button class="vm-close" type="button" aria-label="关闭视频" @click="$emit('close')">
          <AppIcon name="close" :size="14" />
        </button>
      </view>
      <view class="vm-player">
        <iframe
          :key="video.bvid"
          class="vm-frame"
          :src="video.embed"
          :title="`${tag}：${video.title}`"
          frameborder="0"
          scrolling="no"
          allow="autoplay; fullscreen; picture-in-picture; encrypted-media"
          allowfullscreen="true"
          referrerpolicy="no-referrer-when-downgrade"
        ></iframe>
      </view>
      <view class="vm-meta">
        <div class="vm-title">{{ video.title }}</div>
        <div class="vm-sub">UP 主 {{ video.author }} · {{ video.duration_text }} · 哔哩哔哩（{{ note }}）</div>
      </view>
      <view class="vm-actions">
        <button class="vm-open" type="button" @click="openBili">
          <AppIcon name="arrow-right" :size="12" /> 在 B 站打开
        </button>
        <button v-if="showReplay" class="vm-replay" type="button" @click="$emit('replay')">
          <AppIcon name="refresh" :size="12" /> 看战术复盘动效
        </button>
      </view>
    </view>
  </view>
</template>

<style scoped>
.video-modal {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 14px;
}
.vm-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(6, 6, 7, 0.84);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
}
.vm-card {
  position: relative;
  width: 100%;
  max-width: 430px;
  border-radius: 12px;
  background: var(--panel);
  border: 1px solid var(--line-strong);
  box-shadow: 0 26px 70px rgba(0, 0, 0, 0.6);
  overflow: hidden;
  animation: vm-in 0.18s ease-out;
}
@keyframes vm-in {
  from { opacity: 0; transform: translateY(8px) scale(0.985); }
  to { opacity: 1; transform: none; }
}
.vm-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 10px 8px;
  border-bottom: 1px solid var(--line);
}
.vm-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.03em;
  color: var(--text);
  white-space: nowrap;
}
.vm-tag i {
  width: 6px;
  height: 6px;
  border-radius: 2px;
  background: var(--accent);
  box-shadow: 0 0 0 3px rgba(255, 90, 31, 0.18);
}
.vm-who {
  flex: 1;
  min-width: 0;
  font-size: 9.5px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.vm-close {
  flex: 0 0 auto;
  width: 26px;
  height: 26px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid var(--line);
  color: var(--text-2);
  background: transparent;
}
.vm-close:active { background: rgba(255, 255, 255, 0.06); }
.vm-player {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #000;
}
.vm-frame {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border: 0;
  display: block;
}
.vm-meta { padding: 9px 11px 4px; }
.vm-title {
  font-size: 12px;
  font-weight: 750;
  line-height: 1.45;
  color: var(--text);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.vm-sub { margin-top: 3px; font-size: 8.5px; line-height: 1.55; color: var(--muted); }
.vm-actions { display: flex; align-items: center; gap: 8px; padding: 8px 11px 11px; }
.vm-open {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 32px;
  border-radius: 7px;
  background: var(--accent);
  color: var(--accent-ink);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.02em;
}
.vm-open:active { transform: translateY(1px); }
.vm-replay {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 32px;
  padding: 0 10px;
  border-radius: 7px;
  border: 1px solid var(--line-strong);
  background: transparent;
  color: var(--text-2);
  font-size: 10px;
  font-weight: 700;
  white-space: nowrap;
}
.vm-replay:active { background: rgba(255, 255, 255, 0.05); }
</style>
