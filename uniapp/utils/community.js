// 社区配置与设备标识：帖子 / 评论 / 点赞自 v1.21.0 起改为后端数据库持久化（跨设备同步）
import { readJson, writeJson } from './ui'

export const CATEGORIES = ['全部', '赛事', '数据', '地图', '转会', '闲聊']

export const TOPICS = [
  { tag: '赛事', label: '#Major 冠军预测' },
  { tag: '数据', label: '#数据帝' },
  { tag: '地图', label: '#图池研究所' },
  { tag: '转会', label: '#转会风向' },
  { tag: '闲聊', label: '#萌新求带' },
]

const CLIENT_KEY = 'csgo_client_id'
const LEGACY_MIGRATED_KEY = 'csgo_community_migrated_v1'

function ago(minutes) {
  return new Date(Date.now() - minutes * 60 * 1000).toISOString()
}

// 首页「社区热议」静态展示用的种子帖（与后端 community.SEED_POSTS 保持一致）
export function createSeedPosts() {
  return [
    {
      id: 'seed-1',
      author: '赛事观察员',
      level: '认证创作者',
      category: '赛事',
      title: 'BLAST 总决赛进入白热化：NaVi 与 Astralis 谁能笑到最后？',
      content: '阿布扎比现场气氛已经拉满。NaVi 的默认道具和残局处理更稳，Astralis 则靠中期转点咬住比分。三张图的 BP 基本决定了走势，你更看好哪一边？',
      createdAt: ago(18),
      likes: 128,
      comments: [
        { author: '夜猫子', text: 'NaVi 最近残局太稳了，投 NaVi 一票。' },
        { author: '小镇狙神', text: '看地图吧，拿到 Nuke 的话 Astralis 也有机会。' },
      ],
      attachment: { type: 'match', id: 356, title: 'NaVi vs Astralis · BO3', sub: 'BLAST Premier 总决赛 2026 · 进行中' },
    },
    {
      id: 'seed-2',
      author: '数据帝',
      level: '数据党',
      category: '数据',
      title: 'Vitality 1960 分领跑积分榜，ZywOo 53 次 MVP 是什么概念？',
      content: '把本赛季榜单拉出来看，Vitality 的积分优势已经比较明显；ZywOo 个人 Rating 1.38、53 次 MVP，稳定得有点夸张。大家觉得这支 Vitality 的巅峰期还能持续多久？',
      createdAt: ago(52),
      likes: 96,
      comments: [{ author: 'ropz 的粉丝', text: '关键是下限太高，几乎不拉胯。' }],
      attachment: { type: 'player', id: 1, title: 'ZywOo · Team Vitality', sub: 'Rating 1.38 · 53 次 MVP' },
    },
    {
      id: 'seed-3',
      author: '图池研究所',
      level: '地图控',
      category: '地图',
      title: 'Anubis 出场 53 次排第一，为什么职业队都爱选这张图？',
      content: '本赛季图池数据里，Anubis、Overpass、Inferno 稳居前三。Anubis 的中路和水下控制权让强队有更多战术展开空间，弱队也能靠枪法乱拳打死老师傅，BP 价值自然水涨船高。',
      createdAt: ago(96),
      likes: 74,
      comments: [],
      attachment: { type: 'map', id: 'anubis', title: 'Anubis · 阿努比斯', sub: '本赛季出场 53 次 · 占比 14.1%' },
    },
    {
      id: 'seed-4',
      author: '转会情报站',
      level: '资讯搬运',
      category: '转会',
      title: 'MIBR 下放 junior：竞争失利进入替补席',
      content: '转会记录显示 junior 被 MIBR 下放，备注为竞争失利进入替补席。职业赛场更新换代很快，希望他能尽快找到愿意给机会的队伍。',
      createdAt: ago(180),
      likes: 41,
      comments: [],
      attachment: { type: 'transfer', id: 36, title: 'junior · MIBR → MIBR', sub: '下放板凳' },
    },
    {
      id: 'seed-5',
      author: '萌新求带',
      level: '新晋观众',
      category: '闲聊',
      title: '刚入坑 CS2，想系统补课应该从哪场经典比赛看起？',
      content: '以前只看过集锦，最近开始认真看比赛，地图和道具都还认不全。有没有那种节奏快、解说清楚的比赛推荐？顺便问下 BO3 的图是怎么定的？',
      createdAt: ago(260),
      likes: 23,
      comments: [{ author: '老观众', text: '先看地图图池，再挑一场三图拉满的决赛，效果最好。' }],
      attachment: null,
    },
    {
      id: 'seed-6',
      author: 'Major 前瞻',
      level: '赛事评论',
      category: '赛事',
      title: 'IEM Rio 2026 月底开打，15 场比赛有哪些看点？',
      content: '里约的线下氛围不用多说，这次 IEM Rio 2026 共 15 场比赛，奖金池 25 万美元。休赛期之后各队状态如何，值得持续关注。',
      createdAt: ago(420),
      likes: 67,
      comments: [],
      attachment: { type: 'team', id: 2, title: 'Team Spirit', sub: '积分 1890 · 欧洲赛区' },
    },
  ]
}

// 设备标识：用于后端标记「我的帖子 / 我的评论 / 已点赞」，无需注册登录
export function getClientId() {
  let id = ''
  try {
    id = localStorage.getItem(CLIENT_KEY) || ''
  } catch {
    id = ''
  }
  if (!/^[A-Za-z0-9_-]{8,64}$/.test(id)) {
    const random = Math.random().toString(36).slice(2, 12)
    id = `dev-${Date.now().toString(36)}-${random}`
    try {
      localStorage.setItem(CLIENT_KEY, id)
    } catch {
      /* 隐私模式下无法持久化时仍返回本次会话可用标识 */
    }
  }
  return id
}

// 旧版（v1.20.0 及之前）帖子与评论只存在本机 localStorage，首次进入新版社区时迁移到后端，避免「我的帖子」丢失
export async function migrateLegacyCommunity(createPost, createComment) {
  try {
    if (localStorage.getItem(LEGACY_MIGRATED_KEY) === '1') return { migrated: 0 }
  } catch {
    return { migrated: 0 }
  }
  const legacyPosts = readJson('csgo_local_posts', []) || []
  if (!Array.isArray(legacyPosts) || !legacyPosts.length) {
    try {
      localStorage.setItem(LEGACY_MIGRATED_KEY, '1')
    } catch {
      /* 忽略 */
    }
    return { migrated: 0 }
  }
  const legacyComments = readJson('csgo_comments', {}) || {}
  const remaining = []
  let migrated = 0
  for (const post of legacyPosts) {
    try {
      let title = String(post.title || '').trim()
      let content = String(post.content || '').trim()
      if (title.length < 4) title = `${title || '旧版帖子'} · 迁移`.slice(0, 60)
      if (content.length < 8) content = `${content || '旧版社区帖子'}（由旧版社区自动迁移）`.slice(0, 500)
      const created = await createPost({
        author: String(post.author || '社区观众').slice(0, 24) || '社区观众',
        category: CATEGORIES.includes(post.category) && post.category !== '全部' ? post.category : '闲聊',
        title: title.slice(0, 60),
        content,
      })
      const comments = Array.isArray(legacyComments[post.id]) ? legacyComments[post.id] : []
      for (const row of comments) {
        const text = String(row?.text || '').trim().slice(0, 240)
        if (!text) continue
        try {
          await createComment(created.id, {
            author: String(row?.author || '社区观众').slice(0, 24) || '社区观众',
            text,
          })
        } catch {
          /* 单条旧评论失败不阻塞其余评论与帖子迁移 */
        }
      }
      migrated += 1
    } catch {
      remaining.push(post)
    }
  }
  writeJson('csgo_local_posts', remaining)
  if (!remaining.length) {
    try {
      localStorage.setItem(LEGACY_MIGRATED_KEY, '1')
    } catch {
      /* 忽略 */
    }
  }
  return { migrated }
}
