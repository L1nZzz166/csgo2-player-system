// CS2 现役地图：与 Web 端一致的地图名称、中文名和官方图标/雷达图（位于 static/maps）
const MAPS = [
  { name: 'Mirage', label: 'Mirage', nameCn: '荒漠迷城', slug: 'mirage' },
  { name: 'Inferno', label: 'Inferno', nameCn: '炼狱小镇', slug: 'inferno' },
  { name: 'Nuke', label: 'Nuke', nameCn: '核子危机', slug: 'nuke' },
  { name: 'Ancient', label: 'Ancient', nameCn: '远古遗迹', slug: 'ancient' },
  { name: 'Anubis', label: 'Anubis', nameCn: '阿努比斯', slug: 'anubis' },
  { name: 'Dust2', label: 'Dust II', nameCn: '炙热沙城 II', slug: 'dust2' },
  { name: 'Train', label: 'Train', nameCn: '列车停放站', slug: 'train' },
  { name: 'Overpass', label: 'Overpass', nameCn: '死亡游乐园', slug: 'overpass' },
]
const ALIASES = { 'dust ii': 'dust2', 'dust2': 'dust2', 'de_dust2': 'dust2' }
const BY = new Map()
for (const item of MAPS) {
  BY.set(item.name.toLowerCase(), item)
  BY.set(item.label.toLowerCase(), item)
  BY.set(item.slug, item)
}
const BASE = import.meta.env.BASE_URL || '/'

export function mapMeta(name) {
  const key = String(name || '').trim().toLowerCase()
  return BY.get(ALIASES[key] || key) || { name: name || '', label: name || '待定地图', nameCn: '', slug: '' }
}

export function mapIcon(name) {
  const meta = mapMeta(name)
  return meta.slug ? `${BASE}maps/${meta.slug}_icon.png` : ''
}

export function mapRadar(name) {
  const meta = mapMeta(name)
  return meta.slug ? `${BASE}maps/${meta.slug}_radar.webp` : ''
}

export function mapLabel(name) {
  return mapMeta(name).label
}

export function mapCn(name) {
  return mapMeta(name).nameCn
}
