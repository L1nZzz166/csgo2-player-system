<script setup>
import { onUnmounted, ref } from 'vue'
import AppIcon from './AppIcon.vue'

// 抖音文章口令分享栏：长按或点按口令即可复制，打开抖音自动识别
const TITLE = '炙热沙城自走棋'
const SHARE_TEXT = '3-h U@Y.MJ 04/05 :6pm 【炙热沙城自走棋】长按复:/ 制打开抖音，即可阅读文章 ŠŠctRefYeuqrc9︽︽到我的app'

const copied = ref(false)
const pressing = ref(false)
const codeEl = ref(null)
let copyTimer = 0
let pressTimer = 0
let longFired = 0

function toast(text) {
  globalThis.uni?.showToast?.({ title: text })
}

function legacyCopy(text) {
  const area = document.createElement('textarea')
  area.value = text
  area.setAttribute('readonly', '')
  area.style.position = 'fixed'
  area.style.top = '0'
  area.style.left = '-9999px'
  area.style.opacity = '0'
  document.body.appendChild(area)
  let ok = false
  try {
    area.focus()
    area.select()
    area.setSelectionRange(0, text.length)
    ok = document.execCommand('copy')
  } catch (err) {
    ok = false
  }
  document.body.removeChild(area)
  return ok
}

async function writeClipboard(text) {
  let ok = false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      ok = true
    }
  } catch (err) {
    ok = false
  }
  if (!ok) ok = legacyCopy(text)
  return ok
}

function selectCode() {
  const el = codeEl.value
  if (!el) return
  try {
    const range = document.createRange()
    range.selectNodeContents(el)
    const selection = window.getSelection()
    selection.removeAllRanges()
    selection.addRange(range)
  } catch (err) {
    // 选择失败时保持原文可见，用户仍可手动长按选择
  }
}

async function copyShare() {
  const ok = await writeClipboard(SHARE_TEXT)
  if (ok) {
    copied.value = true
    toast('口令已复制，打开抖音即可阅读')
    clearTimeout(copyTimer)
    copyTimer = setTimeout(() => { copied.value = false }, 2400)
  } else {
    selectCode()
    toast('已选中口令，长按手动复制')
  }
  return ok
}

function pressStart() {
  clearTimeout(pressTimer)
  pressing.value = true
  pressTimer = setTimeout(() => {
    pressing.value = false
    longFired = Date.now()
    copyShare()
  }, 520)
}

function pressEnd() {
  pressing.value = false
  clearTimeout(pressTimer)
  pressTimer = 0
}

function onTap() {
  if (Date.now() - longFired < 600) return
  copyShare()
}

async function openDouyin() {
  const ok = await copyShare()
  if (!ok) return
  const ua = navigator.userAgent || ''
  if (/Android|iPhone|iPad|iPod|Mobile/i.test(ua)) {
    // 移动端尝试唤起抖音首页，抖音会自动识别剪贴板里的口令
    setTimeout(() => {
      try {
        window.location.href = 'snssdk1128://'
      } catch (err) {
        toast('请手动打开抖音 App')
      }
    }, 650)
  } else {
    toast('口令已复制，请在手机抖音里粘贴打开')
  }
}

onUnmounted(() => {
  clearTimeout(copyTimer)
  clearTimeout(pressTimer)
})
</script>

<template>
  <view class="dy-bar" :class="{ copied, pressing }">
    <span class="dy-mark" aria-hidden="true">抖</span>
    <div class="dy-head">
      <span class="dy-kicker"><i></i>抖音 · 文章口令</span>
      <span class="dy-hint">{{ copied ? '已复制到剪贴板' : '长按下方口令复制' }}</span>
    </div>

    <div class="dy-main">
      <h3 class="dy-title">{{ TITLE }}</h3>
      <p class="dy-sub">复制口令后打开抖音，自动识别即可阅读文章</p>
    </div>

    <div
      ref="codeEl"
      class="dy-coupon"
      role="button"
      tabindex="0"
      :aria-label="`长按复制抖音口令：${SHARE_TEXT}`"
      @click="onTap"
      @keydown.enter.prevent="copyShare"
      @touchstart.passive="pressStart"
      @touchend="pressEnd"
      @touchmove.passive="pressEnd"
      @touchcancel="pressEnd"
      @mousedown="pressStart"
      @mouseup="pressEnd"
      @mouseleave="pressEnd"
    >{{ SHARE_TEXT }}</div>

    <div class="dy-actions">
      <button class="dy-btn primary" type="button" @click="copyShare">
        <AppIcon :name="copied ? 'check' : 'link'" :size="14" />{{ copied ? '已复制' : '复制口令' }}
      </button>
      <button class="dy-btn ghost" type="button" @click="openDouyin">
        <AppIcon name="play-fill" :size="13" />复制并打开抖音
      </button>
    </div>

    <p class="dy-note">若抖音未弹出识别，可直接在抖音内搜索「{{ TITLE }}」</p>
  </view>
</template>

<style scoped>
.dy-bar {
  position: relative;
  margin-top: 16px;
  padding: 16px 14px 12px;
  border-radius: var(--radius);
  border: 1px solid var(--line-strong);
  background: linear-gradient(156deg, #26190f 0%, #191512 46%, #131313 100%);
  overflow: hidden;
  transition: transform 0.16s ease, border-color 0.16s ease;
}
.dy-bar::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--amber) 46%, rgba(219, 162, 63, 0) 100%);
}
.dy-bar.pressing { transform: scale(0.988); border-color: rgba(255, 90, 31, 0.42); }
.dy-bar.copied { border-color: rgba(98, 166, 124, 0.45); }

.dy-mark {
  position: absolute;
  right: -10px;
  bottom: -30px;
  font-size: 128px;
  font-weight: 900;
  line-height: 1;
  color: rgba(242, 237, 227, 0.04);
  pointer-events: none;
  user-select: none;
}

.dy-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.dy-kicker {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 10px;
  font-weight: 750;
  letter-spacing: 0.08em;
  color: var(--amber);
}
.dy-kicker i { width: 5px; height: 5px; border-radius: 50%; background: var(--accent); }
.dy-hint { font-size: 9.5px; color: var(--faint); font-family: var(--font-mono); letter-spacing: 0.02em; }
.dy-bar.copied .dy-hint { color: var(--green); }

.dy-main { position: relative; margin-top: 10px; }
.dy-title {
  margin: 0;
  font-size: 24px;
  font-weight: 850;
  line-height: 1.16;
  letter-spacing: 0.02em;
  color: #fbf6ec;
}
.dy-sub { margin: 5px 0 0; font-size: 10.5px; line-height: 1.5; color: var(--muted); }

.dy-coupon {
  position: relative;
  margin-top: 12px;
  padding: 10px 11px;
  border-radius: 8px;
  border: 1px dashed rgba(219, 162, 63, 0.42);
  background: rgba(8, 8, 9, 0.46);
  font-family: var(--font-mono);
  font-size: 10.5px;
  line-height: 1.65;
  letter-spacing: 0.01em;
  color: #e6dccb;
  word-break: break-all;
  cursor: pointer;
  -webkit-user-select: text;
  user-select: text;
  transition: border-color 0.16s ease, background 0.16s ease;
}
.dy-coupon:active { background: rgba(255, 90, 31, 0.08); border-color: rgba(255, 90, 31, 0.55); }
.dy-bar.copied .dy-coupon { border-color: rgba(98, 166, 124, 0.5); }

.dy-actions { position: relative; display: flex; gap: 8px; margin-top: 11px; }
.dy-btn {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 38px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 720;
  transition: transform 0.14s ease, background 0.16s ease, border-color 0.16s ease, color 0.16s ease;
}
.dy-btn:active { transform: translateY(1px); }
.dy-btn.primary { background: var(--accent); color: var(--accent-ink); }
.dy-bar.copied .dy-btn.primary { background: var(--green); color: #06140c; }
.dy-btn.ghost { border: 1px solid var(--line-strong); color: var(--text-2); background: rgba(255, 255, 255, 0.02); }
.dy-btn.ghost:active { border-color: rgba(255, 90, 31, 0.45); color: var(--text); }

.dy-note {
  position: relative;
  margin: 9px 0 0;
  font-size: 9px;
  line-height: 1.55;
  color: var(--faint);
}
</style>
