import http from './http'
import { mapSearch } from './adapt'

export async function searchAll(q) {
  const data = await http.get('/api/search/', { params: { q } })
  return mapSearch(data)
}
