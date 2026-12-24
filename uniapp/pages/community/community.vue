<script setup>
import { computed, inject, onMounted, reactive, ref } from 'vue'
import AppIcon from '../../components/AppIcon.vue'
import TeamMark from '../../components/TeamMark.vue'
import { createCommunityComment, createCommunityPost, getCommunityPosts, toggleCommunityLike } from '../../api/request'
import { CATEGORIES, TOPICS, getClientId, migrateLegacyCommunity } from '../../utils/community'
import { getNickname, relativeTime, setNickname } from '../../utils/ui'

const nav = inject('nav')
const toast = inject('toast')

// 设备标识：后端据此标记「我的帖子 / 我的评论 / 已点赞」
const clientId = getClientId()
const nickname = ref(getNickname())
const posts = ref([])
const loading = ref(true)
const loadError = ref('')
const activeCategory = ref('全部')
const openComments = reactive({})
const commentDraft = reactive({})
const sending = reactive({})
const liking = reactive({})
const publishing = ref(false)
const showComposer = ref(false)
const form = reactive({ category: '闲聊', title: '', content: '' })

const visiblePosts = computed(() => {
  if (activeCategory.value === '全部') return posts.value
  return posts.value.filter((post) => post.category === activeCategory.value)
})

const rankTopics = computed(() => posts.value.slice().sort((a, b) => b.likeCount - a.likeCount).slice(0, 3))

function categoryClass(category) {
  return { 赛事: 'red', 数据: 'blue', 地图: 'amber', 转会: 'purple', 闲聊: 'gray' }[category] || ''
}

// 拉取后端帖子（帖子 / 评论 / 点赞均已落库，任何设备、浏览器打开看到的是同一份数据）
async function refresh(options = {}) {
  if (!options.silent) loading.value = true
  loadError.value = ''
  try {
    // 旧版（v1.20.0 及以前）帖子只存在本机 localStorage，首次进入新版社区时自动上传
    await migrateLegacyCommunity(
      (payload) => createCommunityPost({ ...payload, client_id: clientId }),
      (postId, payload) => createCommunityComment(postId, { ...payload, client_id: clientId }),
    )
    const data = await getCommunityPosts({ client_id: clientId, size: 100 })
    posts.value = Array.isArray(data?.list) ? data.list : []
  } catch (error) {
    loadError.value = error?.message || '网络异常'
  } finally {
    loading.value = false
  }
}

async function toggleLike(post) {
  if (liking[post.id]) return
  liking[post.id] = true
  try {
    const data = await toggleCommunityLike(post.id, { client_id: clientId })
    post.liked = Boolean(data?.liked)
    post.likeCount = Number(data?.likeCount ?? post.likeCount)
    post.likes = post.likeCount
  } catch (error) {
    toast(error?.message || '点赞失败，请稍后再试')
  } finally {
    liking[post.id] = false
  }
}

function toggleComments(id) {
  openComments[id] = !openComments[id]
  if (openComments[id]) {
    // 展开评论时刷新一次，及时看到别人刚留的言
    refresh({ silent: true })
  }
}

async function submitComment(post) {
  const text = String(commentDraft[post.id] || '').trim()
  if (!text) {
    toast('先写点评论内容吧')
    return
  }
  if (sending[post.id]) return
  sending[post.id] = true
  try {
    const data = await createCommunityComment(post.id, { client_id: clientId, author: nickname.value, text })
    if (!Array.isArray(post.comments)) post.comments = []
    post.comments.push(data.comment)
    post.commentCount = Number(data?.commentCount ?? post.comments.length)
    commentDraft[post.id] = ''
    openComments[post.id] = true
    toast('评论已发布')
  } catch (error) {
    toast(error?.message || '评论发送失败，请稍后再试')
  } finally {
    sending[post.id] = false
  }
}

function sharePost(post) {
  const text = `${post.title} · CS 赛事社区`
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(`${text} ${location.href}`).then(() => toast('帖子链接已复制')).catch(() => toast('分享内容已生成'))
  } else {
    toast(text)
  }
}

function openAttachment(attach) {
  if (!attach) return
  if (attach.type === 'match') nav(`/pages/detail/detail?id=${attach.id}`)
  else if (attach.type === 'player') nav(`/pages/player/player?id=${attach.id}`)
  else if (attach.type === 'team') nav(`/pages/team/team?id=${attach.id}`)
  else if (attach.type === 'map') nav(`/pages/maps/maps?map=${attach.id}`)
  else if (attach.type === 'event') nav(`/pages/matches/matches?event_id=${attach.id}`)
  else toast('该话题正在社区中热议')
}

function attachIcon(type) {
  return { match: 'trophy', player: 'user', team: 'shield', map: 'map', transfer: 'refresh', event: 'calendar' }[type] || 'link'
}

function openComposer() {
  form.title = ''
  form.content = ''
  form.category = '闲聊'
  showComposer.value = true
}

function closeComposer() {
  showComposer.value = false
}

async function publish() {
  if (publishing.value) return
  const title = form.title.trim()
  const content = form.content.trim()
  if (title.length < 4) {
    toast('标题至少写 4 个字')
    return
  }
  if (content.length < 8) {
    toast('正文再补充几句吧')
    return
  }
  publishing.value = true
  try {
    await createCommunityPost({ client_id: clientId, author: nickname.value, category: form.category, title, content })
    activeCategory.value = '全部'
    showComposer.value = false
    toast('已发布到社区')
    await refresh({ silent: true })
  } catch (error) {
    toast(error?.message || '发布失败，请稍后再试')
  } finally {
    publishing.value = false
  }
}

function pickTopic(tag) {
  activeCategory.value = tag
}

function editNickname() {
  const value = window.prompt('设置社区昵称', nickname.value)
  if (value != null) {
    nickname.value = setNickname(value)
    toast('昵称已更新')
  }
}

onMounted(() => {
  nickname.value = getNickname()
  refresh()
})
</script>

<template>
  <view class="page community-page">
    <header class="page-head">
      <div class="page-head-text">
        <h1>社区</h1>
        <p>和 CS 观众一起聊比赛 · 发帖与留言实时同步</p>
      </div>
      <div class="page-head-extra">
        <button class="post-btn" type="button" @click="openComposer">
          <AppIcon name="plus" :size="15" :stroke="2.2" /> 发帖
        </button>
      </div>
    </header>

    <!-- 话题横滑 -->
    <div class="chips topic-strip">
      <button v-for="topic in TOPICS" :key="topic.tag" class="topic-chip" type="button" @click="pickTopic(topic.tag)">
        {{ topic.label }}
      </button>
    </div>

    <!-- 热榜 -->
    <view class="hot-card">
      <div class="hot-head">
        <span class="hot-title"><AppIcon name="fire" :size="15" /> 社区热榜</span>
        <span class="muted">按点赞排序</span>
      </div>
      <button
        v-for="(post, index) in rankTopics"
        :key="post.id"
        class="hot-row"
        type="button"
        @click="pickTopic(post.category)"
      >
        <span class="hot-rank" :class="`r${index + 1}`">{{ index + 1 }}</span>
        <span class="hot-text">{{ post.title }}</span>
        <span class="hot-like"><AppIcon name="heart" :size="11" />{{ post.likeCount }}</span>
      </button>
    </view>

    <!-- 分类筛选 -->
    <div class="chips cat-strip">
      <button
        v-for="cat in CATEGORIES"
        :key="cat"
        class="chip"
        :class="{ on: activeCategory === cat }"
        type="button"
        @click="activeCategory = cat"
      >
        {{ cat }}
      </button>
    </div>

    <!-- 动态流 -->
    <template v-if="loading && !posts.length">
      <view class="state">
        <AppIcon name="community" :size="26" />
        <view style="margin-top: 8px">社区加载中…</view>
      </view>
    </template>
    <template v-else-if="loadError && !posts.length">
      <view class="state error">
        <AppIcon name="community" :size="26" />
        <view style="margin-top: 8px">社区加载失败：{{ loadError }}</view>
        <button class="btn primary small" type="button" @click="refresh()">重新加载</button>
      </view>
    </template>
    <template v-else-if="visiblePosts.length">
      <view v-for="post in visiblePosts" :key="post.id" class="post-card">
        <div class="post-head">
          <TeamMark :name="post.author" :size="34" />
          <div class="grow">
            <div class="post-author">
              <b>{{ post.author }}</b>
              <span v-if="post.level" class="author-level">{{ post.level }}</span>
            </div>
            <div class="post-time">{{ relativeTime(post.createdAt) }} · {{ post.category }}</div>
          </div>
          <span class="tag" :class="categoryClass(post.category)">{{ post.category }}</span>
        </div>

        <h3 class="post-title">{{ post.title }}</h3>
        <p class="post-content">{{ post.content }}</p>

        <button v-if="post.attachment" class="post-attach" type="button" @click="openAttachment(post.attachment)">
          <span class="attach-ic"><AppIcon :name="attachIcon(post.attachment.type)" :size="17" /></span>
          <span class="grow">
            <b>{{ post.attachment.title }}</b>
            <small>{{ post.attachment.sub }}</small>
          </span>
          <AppIcon name="chevron-right" :size="16" />
        </button>

        <div class="post-actions">
          <button type="button" class="act-btn" :class="{ liked: post.liked }" :disabled="!!liking[post.id]" @click="toggleLike(post)">
            <AppIcon :name="post.liked ? 'heart-fill' : 'heart'" :size="16" />
            <span>{{ post.likeCount }}</span>
          </button>
          <button type="button" class="act-btn" @click="toggleComments(post.id)">
            <AppIcon name="message" :size="16" />
            <span>{{ post.comments.length }}</span>
          </button>
          <button type="button" class="act-btn" @click="sharePost(post)">
            <AppIcon name="share" :size="15" />
            <span>分享</span>
          </button>
          <span class="grow"></span>
          <span v-if="post.own" class="tag">我的帖子</span>
        </div>

        <div v-if="openComments[post.id]" class="comment-box">
          <div v-if="!post.comments.length" class="muted comment-empty">还没有评论，来抢沙发～</div>
          <div v-for="(comment, index) in post.comments" :key="comment.id || index" class="comment-row">
            <b>{{ comment.author }}</b>
            <span class="comment-text">{{ comment.text }}</span>
            <small class="comment-time">{{ relativeTime(comment.createdAt) }}</small>
          </div>
          <div class="comment-form">
            <input
              v-model="commentDraft[post.id]"
              class="input comment-input"
              maxlength="240"
              :placeholder="`以 ${nickname} 的身份评论…`"
              @keyup.enter="submitComment(post)"
            />
            <button class="btn primary small" type="button" :disabled="!!sending[post.id]" @click="submitComment(post)">
              {{ sending[post.id] ? '发送中' : '发送' }}
            </button>
          </div>
        </div>
      </view>
    </template>
    <view v-else class="state">
      <AppIcon name="community" :size="26" />
      <view style="margin-top: 8px">「{{ activeCategory }}」分类下还没有内容</view>
      <button class="btn primary small" type="button" @click="openComposer">发第一帖</button>
    </view>

    <button class="fab" type="button" aria-label="发布帖子" @click="openComposer">
      <AppIcon name="edit" :size="21" />
    </button>

    <!-- 发帖弹层 -->
    <transition name="fade">
      <div v-if="showComposer" class="sheet-mask" @click.self="closeComposer">
        <div class="sheet">
          <div class="sheet-grip"></div>
          <div class="sheet-head">
            <span class="sheet-title">发布帖子</span>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closeComposer"><AppIcon name="close" :size="17" /></button>
          </div>
          <label class="sheet-label">选择话题分类</label>
          <div class="chips wrap">
            <button
              v-for="cat in CATEGORIES.slice(1)"
              :key="cat"
              class="chip"
              :class="{ on: form.category === cat }"
              type="button"
              @click="form.category = cat"
            >
              {{ cat }}
            </button>
          </div>
          <label class="sheet-label">标题</label>
          <input v-model="form.title" class="input" maxlength="60" placeholder="一句话说清你想聊什么" />
          <label class="sheet-label">正文 <span class="muted">（{{ form.content.length }}/500）</span></label>
          <textarea v-model="form.content" class="textarea" maxlength="500" placeholder="分享你的观赛感受、数据分析或赛事预测…"></textarea>
          <div class="composer-tip">
            <TeamMark :name="nickname" :size="22" /> 将以「{{ nickname }}」发布 · <button type="button" @click="editNickname">修改昵称</button>
          </div>
          <div class="sheet-actions">
            <button class="btn ghost" type="button" :disabled="publishing" @click="closeComposer">取消</button>
            <button class="btn primary" type="button" :disabled="publishing" @click="publish">
              {{ publishing ? '发布中…' : '发布' }}
            </button>
          </div>
        </div>
      </div>
    </transition>
  </view>
</template>

<style scoped>
.community-page { padding-top: env(safe-area-inset-top); }
.community-page .page-head { margin-bottom: 8px; }
.post-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 34px;
  padding: 0 13px;
  border-radius: 5px;
  background: #e66836;
  color: #141210;
  font-size: 12px;
  font-weight: 750;
  box-shadow: none;
}

.topic-strip { gap: 7px; margin: 2px 0 10px; }
.topic-chip {
  flex: 0 0 auto;
  padding: 6px 11px;
  border-radius: 5px;
  background: rgba(201, 65, 11, 0.09);
  border: 1px solid rgba(201, 65, 11, 0.16);
  color: #ea9f82;
  font-size: 11px;
  font-weight: 600;
}

.hot-card {
  padding: 12px 13px;
  border-radius: 14px;
  background: linear-gradient(150deg, rgba(217, 173, 98, 0.10), #201d1b 42%, #1f1c19);
  border: 1px solid var(--line);
}
.hot-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.hot-title { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 750; color: #ebcf9e; }
.hot-row { display: flex; align-items: center; gap: 8px; width: 100%; padding: 7px 0; text-align: left; }
.hot-row + .hot-row { border-top: 1px solid rgba(255, 255, 255, 0.045); }
.hot-rank { width: 16px; flex: 0 0 auto; font-size: 12px; font-weight: 800; color: var(--muted); font-style: italic; }
.hot-rank.r1 { color: #f0867a; }
.hot-rank.r2 { color: #e1b66b; }
.hot-rank.r3 { color: #d9ad62; }
.hot-text { flex: 1; min-width: 0; font-size: 12px; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hot-like { display: inline-flex; align-items: center; gap: 3px; flex: 0 0 auto; font-size: 10px; color: var(--muted); }

.cat-strip { margin: 12px 0 10px; }

.post-card {
  margin-bottom: 11px;
  padding: 14px;
  border-radius: 14px;
  background: linear-gradient(160deg, #292521, #1d1a17 85%);
  border: 1px solid var(--line);
}
.post-head { display: flex; align-items: center; gap: 9px; }
.post-author { display: flex; align-items: center; gap: 6px; }
.post-author b { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.author-level { flex: 0 0 auto; padding: 1px 5px; border-radius: 5px; background: rgba(255, 255, 255, 0.07); color: var(--muted); font-size: 9px; font-weight: 600; }
.post-time { margin-top: 2px; font-size: 10px; color: var(--muted); }
.post-title { margin: 12px 0 6px; font-size: 15px; line-height: 1.42; font-weight: 750; }
.post-content { margin: 0; font-size: 12.5px; line-height: 1.65; color: #b1bdc6; white-space: pre-wrap; }

.post-attach {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  margin-top: 11px;
  padding: 10px;
  text-align: left;
  border-radius: 13px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(255, 255, 255, 0.06);
  color: var(--text-2);
}
.post-attach:active { background: rgba(255, 255, 255, 0.075); }
.attach-ic {
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: rgba(201, 65, 11, 0.12);
  color: var(--accent);
}
.post-attach b { display: block; font-size: 12px; font-weight: 650; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.post-attach small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.post-actions { display: flex; align-items: center; gap: 18px; margin-top: 11px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.055); }
.act-btn { display: inline-flex; align-items: center; gap: 5px; color: var(--muted); font-size: 11.5px; padding: 2px 0; }
.act-btn:active { transform: scale(0.94); }
.act-btn.liked { color: #f0867a; }

.comment-box { margin-top: 10px; padding: 10px; border-radius: 13px; background: rgba(11, 10, 9, 0.55); border: 1px solid rgba(255, 255, 255, 0.05); }
.comment-empty { padding: 2px 0 8px; }
.comment-row { display: flex; gap: 6px; padding: 5px 0; font-size: 11.5px; line-height: 1.5; color: #bdc7d0; }
.comment-row b { flex: 0 0 auto; color: #8c9dab; font-weight: 650; }
.comment-form { display: flex; gap: 7px; margin-top: 8px; }
.comment-input { height: 36px; padding: 7px 10px; font-size: 12px; }
.comment-form .btn { min-height: 36px; flex: 0 0 auto; }

.fab {
  position: fixed;
  right: max(18px, calc(50% - 240px + 18px));
  bottom: calc(82px + env(safe-area-inset-bottom));
  z-index: 40;
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #e66836;
  color: #141210;
  box-shadow: none;
}
.fab:active { transform: scale(0.92); }

.composer-tip { display: flex; align-items: center; gap: 6px; margin-top: 11px; font-size: 11px; color: var(--muted); }
.composer-tip button { color: var(--accent); font-size: 11px; font-weight: 650; padding: 2px 0; }

.comment-text { flex: 1; min-width: 0; word-break: break-word; }
.comment-time { flex: 0 0 auto; align-self: flex-start; margin-top: 1px; font-size: 9.5px; color: var(--muted); white-space: nowrap; }
.comment-row b { max-width: 84px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.act-btn:disabled { opacity: 0.55; }
</style>
