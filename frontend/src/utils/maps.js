// CS2 现役地图图池：官方雷达俯视图与地图图标，图片位于 public/media/maps/
export const MAP_META = [
  { name: 'Mirage', label: 'Mirage', nameCn: '荒漠迷城', slug: 'mirage', accent: '#e0a43a', note: '中路控制与 A 点爆弹的经典攻防图。' },
  { name: 'Inferno', label: 'Inferno', nameCn: '炼狱小镇', slug: 'inferno', accent: '#d95f4b', note: '香蕉道与二楼争夺决定回合节奏。' },
  { name: 'Nuke', label: 'Nuke', nameCn: '核子危机', slug: 'nuke', accent: '#54c08a', note: '上下双包点，外场与黄房转点速度极快。' },
  { name: 'Ancient', label: 'Ancient', nameCn: '远古遗迹', slug: 'ancient', accent: '#4fb3a3', note: '遗迹通道狭窄，道具与中路争夺密集。' },
  { name: 'Anubis', label: 'Anubis', nameCn: '阿努比斯', slug: 'anubis', accent: '#c9a24a', note: '水路与中路双线展开，回防路线多变。' },
  { name: 'Dust2', label: 'Dust II', nameCn: '炙热沙城 II', slug: 'dust2', accent: '#d4883c', note: 'A 大与中门对枪，长枪局节奏鲜明。' },
  { name: 'Train', label: 'Train', nameCn: '列车停放站', slug: 'train', accent: '#6f9fd8', note: '室内外双包点，狙击与二楼协同要求高。' },
  { name: 'Overpass', label: 'Overpass', nameCn: '死亡游乐园', slug: 'overpass', accent: '#7bbf6a', note: 'A 大水与厕所、B 工地转点考验时间管理。' },
].map((item) => ({
  ...item,
  icon: `/media/maps/${item.slug}_icon.png`,
  radar: `/media/maps/${item.slug}_radar.png`,
}))

const ALIASES = {
  'dust ii': 'dust2',
  'dust2': 'dust2',
  'de_dust2': 'dust2',
  'de_mirage': 'mirage',
  'de_inferno': 'inferno',
  'de_nuke': 'nuke',
  'de_ancient': 'ancient',
  'de_anubis': 'anubis',
  'de_train': 'train',
  'de_overpass': 'overpass',
}

const BY_NAME = new Map()
for (const item of MAP_META) {
  BY_NAME.set(item.name.toLowerCase(), item)
  BY_NAME.set(item.label.toLowerCase(), item)
  BY_NAME.set(item.slug, item)
}

export function mapMeta(name) {
  const key = String(name || '').trim().toLowerCase()
  const alias = ALIASES[key]
  return BY_NAME.get(alias || key) || {
    name: name || '',
    label: name || '待定地图',
    nameCn: '',
    slug: '',
    accent: '#5c6778',
    note: '',
    icon: '',
    radar: '',
  }
}

export function mapIcon(name) {
  return mapMeta(name).icon
}

export function mapLabel(name) {
  return mapMeta(name).label
}
