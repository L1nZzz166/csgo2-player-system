import http from './http'
import {
  mapMapDist,
  mapMvpList,
  mapOverview,
  mapRadar,
  mapRealtime,
  mapRegionDist,
  mapTeamList,
  mapTrend,
  sortTeams,
} from './adapt'
import { sameRegion } from '@/utils/format'

function regionParams(region) {
  return region && region !== 'All' ? { region } : {}
}

export async function fetchOverview() {
  const data = await http.get('/api/stats/overview/')
  return mapOverview(data)
}

export async function fetchTeamRanking(region) {
  const data = await http.get('/api/stats/team-ranking/', { params: regionParams(region) })
  let list = sortTeams(mapTeamList(data))
  if (region && region !== 'All' && list.some((item) => item.region)) {
    list = list.filter((item) => sameRegion(item.region, region))
  }
  return list
}

export async function fetchMvpRanking() {
  const data = await http.get('/api/stats/mvp-ranking/')
  return mapMvpList(data)
}

export async function fetchRadar(id) {
  const data = await http.get(`/api/stats/radar/${id}/`)
  return mapRadar(data)
}

export async function fetchTrends(region) {
  const data = await http.get('/api/stats/trends/', { params: regionParams(region) })
  return mapTrend(data, region)
}

export async function fetchRegionDist() {
  const data = await http.get('/api/stats/region-dist/')
  return mapRegionDist(data)
}

export async function fetchMapDist(region) {
  const data = await http.get('/api/stats/map-dist/', { params: regionParams(region) })
  return mapMapDist(data, region)
}

export async function fetchRealtime(region) {
  const data = await http.get('/api/stats/realtime/', { params: regionParams(region) })
  return mapRealtime(data)
}
