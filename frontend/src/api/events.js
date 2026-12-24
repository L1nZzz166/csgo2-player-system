import http from './http'
import { asList, asObject, mapEvent, mapEventList, mapMatchList } from './adapt'

export async function fetchEvents(status) {
  const params = status ? { status } : {}
  try {
    const data = await http.get('/api/events/', { params })
    let list = mapEventList(data)
    if (status && list.some((item) => item.status)) list = list.filter((item) => item.status === status)
    return list
  } catch (error) {
    if (!status) throw error
    const data = await http.get('/api/events/')
    return mapEventList(data).filter((item) => !item.status || item.status === status)
  }
}

export async function fetchEventDetail(id) {
  try {
    const data = await http.get(`/api/events/${id}/`)
    const source = asObject(data)
    const raw = source.event || source.info || source.detail || source
    if (!raw || !(raw.id || raw.event_id || raw.name || raw.event_name || raw.title)) {
      throw new Error('赛事不存在')
    }
    const event = mapEvent(raw)
    const embedded = asList(source.matches || source.match_list || source.games)
    return { event, matches: embedded.length ? mapMatchList(embedded) : null }
  } catch (error) {
    try {
      const list = await fetchEvents()
      const event = list.find((item) => String(item.id) === String(id))
      if (event) return { event, matches: null }
    } catch {
      throw error
    }
    throw error.status === 404 || error.message === '赛事不存在' ? new Error('赛事不存在') : error
  }
}
