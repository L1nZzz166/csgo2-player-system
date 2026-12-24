import http from './http'
import { mapMatchList, narrowMatches } from './adapt'
import { cleanParams } from '@/utils/format'

export async function fetchMatches(params = {}) {
  const query = cleanParams({
    date: params.date,
    status: params.status,
    live_only: params.live_only ? 1 : undefined,
    event_id: params.event_id,
    team_id: params.team_id,
  })
  try {
    const data = await http.get('/api/matches/', { params: query })
    return narrowMatches(mapMatchList(data), params)
  } catch (error) {
    if (!params.event_id && !params.team_id && !params.date && !params.status && !params.live_only) throw error
    const data = await http.get('/api/matches/')
    return narrowMatches(mapMatchList(data), params)
  }
}
