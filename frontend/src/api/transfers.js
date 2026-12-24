import http from './http'
import { mapTransferList } from './adapt'

export async function fetchTransfers() {
  const data = await http.get('/api/transfers/')
  return mapTransferList(data)
}
