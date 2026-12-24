// 36 支 CS 职业战队的真实队标（位于 uniapp/static/teams/*.webp，构建后位于 /h5/teams/）
const SLUGS = {
  vitality: 'vitality', spirit: 'spirit', mouz: 'mouz', navi: 'navi', falcons: 'falcons',
  g2: 'g2', furia: 'furia', mongolz: 'mongolz', tyloo: 'tyloo', astralis: 'astralis',
  faze: 'faze', pain: 'pain', liquid: 'liquid', lynnvision: 'lynn-vision', nip: 'nip',
  heroic: 'heroic', saw: 'saw', '3dmax': '3dmax', mibr: 'mibr', ence: 'ence',
  complexity: 'complexity', vp: 'vp', big: 'big', rareatom: 'rare-atom', betboom: 'betboom',
  aurora: 'aurora', cloud9: 'cloud9', imperial: 'imperial', m80: 'm80', fnatic: 'fnatic',
  atox: 'atox', b8: 'b8', parivision: 'parivision', wildcard: 'wildcard', passion: 'passion-ua',
  '9z': '9z',
}

const ALIASES = {
  'team vitality': 'vitality', vitality: 'vitality',
  'team spirit': 'spirit', spirit: 'spirit',
  mouz: 'mouz', mousesports: 'mouz',
  'natus vincere': 'navi', navi: 'navi', 'natus': 'navi',
  falcons: 'falcons', 'team falcons': 'falcons',
  'g2 esports': 'g2', g2: 'g2',
  furia: 'furia', 'furia esports': 'furia',
  'the mongolz': 'mongolz', mongolz: 'mongolz',
  tyloo: 'tyloo',
  astralis: 'astralis',
  'faze clan': 'faze', faze: 'faze',
  'pain gaming': 'pain', pain: 'pain',
  'team liquid': 'liquid', liquid: 'liquid',
  'lynn vision': 'lynn-vision', 'lynn vision gaming': 'lynn-vision', lv: 'lynn-vision', lynn: 'lynn-vision',
  nip: 'nip', 'ninjas in pyjamas': 'nip',
  heroic: 'heroic',
  saw: 'saw',
  '3dmax': '3dmax',
  mibr: 'mibr',
  ence: 'ence',
  complexity: 'complexity', col: 'complexity',
  'virtus.pro': 'vp', 'virtus pro': 'vp', vp: 'vp',
  big: 'big',
  'rare atom': 'rare-atom', ra: 'rare-atom', rareatom: 'rare-atom',
  betboom: 'betboom', 'betboom team': 'betboom',
  aurora: 'aurora', 'aurora gaming': 'aurora',
  cloud9: 'cloud9', c9: 'cloud9',
  imperial: 'imperial',
  m80: 'm80',
  fnatic: 'fnatic',
  atox: 'atox',
  b8: 'b8',
  parivision: 'parivision', pari: 'parivision',
  wildcard: 'wildcard', wc: 'wildcard',
  'passion ua': 'passion-ua', passion: 'passion-ua',
  '9z team': '9z', '9z': '9z',
}

const BASE = import.meta.env.BASE_URL || '/'

export function teamSlug(name) {
  const key = String(name || '').trim().toLowerCase().replace(/\s+/g, ' ')
  if (!key) return ''
  if (ALIASES[key]) return ALIASES[key]
  const compact = key.replace(/[\s._-]+/g, '')
  if (SLUGS[compact]) return SLUGS[compact]
  return ''
}

export function teamLogoUrl(name) {
  const slug = teamSlug(name)
  return slug ? `${BASE}teams/${slug}.webp` : ''
}
