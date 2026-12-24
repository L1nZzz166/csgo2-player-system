import http from './http'
import { mapPlayer, mapPlayerList } from './adapt'
import { cleanParams } from '@/utils/format'

function filterPlayers(list, params) {
  let next = list
  if (params.team_id && next.some((item) => item.teamId)) {
    next = next.filter((item) => String(item.teamId) === String(params.team_id))
  }
  if (params.q) {
    const keyword = String(params.q).trim().toLowerCase()
    next = next.filter((item) => `${item.name} ${item.teamName} ${item.country}`.toLowerCase().includes(keyword))
  }
  return next
}

export async function fetchPlayers(params = {}) {
  const query = cleanParams({ q: params.q, team_id: params.team_id })
  try {
    const data = await http.get('/api/players/', { params: query })
    return filterPlayers(mapPlayerList(data), params)
  } catch (error) {
    if (!params.q && !params.team_id) throw error
    const data = await http.get('/api/players/')
    return filterPlayers(mapPlayerList(data), params)
  }
}

function identifiable(raw, keys) {
  return raw && keys.some((key) => raw[key] != null && raw[key] !== '')
}

export async function fetchPlayer(id) {
  try {
    const data = await http.get(`/api/players/${id}/`)
    const source = data?.player || data
    if (identifiable(source, ['id', 'player_id', 'name', 'player_name', 'nickname'])) return mapPlayer(data)
  } catch (error) {
    const list = await fetchPlayers()
    const found = list.find((item) => String(item.id) === String(id))
    if (found) return found
    throw error
  }
  const list = await fetchPlayers()
  const found = list.find((item) => String(item.id) === String(id))
  if (!found) throw new Error('选手不存在')
  return found
}
