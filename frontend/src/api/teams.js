import http from './http'
import { mapTeam, mapTeamList, sortTeams } from './adapt'
import { sameRegion } from '@/utils/format'

function applyRegion(list, region) {
  if (!region || region === 'All' || !list.some((item) => item.region)) return list
  return list.filter((item) => sameRegion(item.region, region))
}

export async function fetchTeams(region) {
  const params = region && region !== 'All' ? { region } : {}
  const data = await http.get('/api/teams/', { params })
  return applyRegion(sortTeams(mapTeamList(data)), region)
}

export async function fetchTeam(id) {
  try {
    const data = await http.get(`/api/teams/${id}/`)
    const source = data?.team || data
    if (source && (source.id || source.team_id || source.name || source.team_name)) return mapTeam(data)
  } catch (error) {
    const list = await fetchTeams()
    const found = list.find((item) => String(item.id) === String(id))
    if (found) return found
    throw error
  }
  const list = await fetchTeams()
  const found = list.find((item) => String(item.id) === String(id))
  if (!found) throw new Error('战队不存在')
  return found
}
