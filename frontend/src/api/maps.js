import http from './http'
import { mapMeta } from '@/utils/maps'

export async function fetchMaps() {
  const data = await http.get('/api/maps/')
  const rows = Array.isArray(data?.items) ? data.items : []
  return rows.map((row) => {
    const meta = mapMeta(row.name)
    return {
      ...meta,
      ...row,
      label: row.label || meta.label,
      nameCn: row.name_cn || meta.nameCn,
      icon: row.icon || meta.icon,
      radar: row.radar || meta.radar,
      accent: row.accent || meta.accent,
      note: row.note || meta.note,
      match_count: Number(row.match_count || 0),
      ratio: Number(row.ratio || 0),
    }
  })
}
