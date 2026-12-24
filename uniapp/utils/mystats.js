// 我的战绩：Steam 绑定的本地存储与输入解析（规则与后端 player_stats.parse_steam_id 一致）
const KEY = 'csgo_mystats_binding_v1'
const STEAMID64_BASE = '76561197960265728' // 好友代码 + 该值 = SteamID64（超过 JS 安全整数，用 BigInt）

function addBase(code) {
  try {
    return (BigInt(code) + BigInt(STEAMID64_BASE)).toString()
  } catch (e) {
    return ''
  }
}

/**
 * 解析用户输入：17 位 SteamID64、个人资料链接（/profiles/<id>）、好友代码（<=10 位数字）。
 * 返回 { steamid, error }，二者之一为空。
 */
export function parseSteamInput(raw) {
  const text = String(raw == null ? '' : raw).trim()
  if (!text) return { steamid: '', error: '请输入 SteamID64、好友代码或 Steam 个人资料链接' }
  if (/steamcommunity\.com\/id\//i.test(text) && !/\/profiles\/\d+/.test(text)) {
    return {
      steamid: '',
      error: '暂不支持自定义资料 ID（需要访问 Steam 社区解析），请改填 17 位 SteamID64、好友代码或个人资料链接',
    }
  }
  const profile = text.match(/\/profiles\/(\d{17})/)
  if (profile) return { steamid: profile[1], error: '' }
  const full = text.match(/(?:^|\D)(7656119\d{10})(?!\d)/)
  if (full) return { steamid: full[1], error: '' }
  const digits = text.replace(/[\s-]/g, '')
  if (/^\d+$/.test(digits)) {
    if (digits.length <= 10) {
      const steamid = addBase(digits)
      if (steamid) return { steamid, error: '' }
      return { steamid: '', error: '好友代码超出范围，请核对后重试（好友代码最多 10 位数字）' }
    }
    if (digits.length === 17 && digits.startsWith('7656119')) return { steamid: digits, error: '' }
    return { steamid: '', error: 'SteamID64 应为 17 位、以 7656119 开头的数字；如果这是好友代码，请确认位数不超过 10 位' }
  }
  return { steamid: '', error: '无法识别该内容，请填写 17 位 SteamID64、好友代码（10 位以内数字）或个人资料链接' }
}

export function getMyBinding() {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return null
    const data = JSON.parse(raw)
    if (!data || !/^\d{17}$/.test(String(data.steamid || ''))) return null
    return {
      steamid: String(data.steamid),
      nickname: String(data.nickname || ''),
      avatar: String(data.avatar || ''),
      boundAt: Number(data.boundAt) || 0,
    }
  } catch (e) {
    return null
  }
}

export function saveMyBinding(binding) {
  const next = {
    steamid: String(binding?.steamid || ''),
    nickname: String(binding?.nickname || ''),
    avatar: String(binding?.avatar || ''),
    boundAt: Number(binding?.boundAt) || Date.now(),
  }
  try {
    localStorage.setItem(KEY, JSON.stringify(next))
  } catch (e) {
    // 本地存储不可用时只保留内存态
  }
  return next
}

export function clearMyBinding() {
  try {
    localStorage.removeItem(KEY)
  } catch (e) {
    // ignore
  }
}

/** 隐藏中间位的 SteamID64，用于「更换账号」里回显当前绑定 */
export function maskSteamId(steamid) {
  const text = String(steamid || '')
  if (text.length < 10) return text
  return `${text.slice(0, 5)}…${text.slice(-4)}`
}
