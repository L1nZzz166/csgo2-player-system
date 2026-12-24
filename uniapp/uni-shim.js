const uni = {
  getStorageSync(key) {
    return localStorage.getItem(key) ?? ''
  },
  setStorageSync(key, value) {
    localStorage.setItem(key, String(value))
  },
  removeStorageSync(key) {
    localStorage.removeItem(key)
  },
  navigateTo({ url }) {
    const path = url.startsWith('/') ? url : `/${url}`
    location.hash = path
  },
  showToast({ title }) {
    window.dispatchEvent(new CustomEvent('uni-toast', { detail: title || '' }))
  },
  request(options) {
    const method = String(options.method || 'GET').toUpperCase()
    const stored = localStorage.getItem('csgo_api_base') || ''
    const base = (stored || import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
    let url = options.url || ''
    if (!/^https?:/i.test(url)) url = `${base}${url}`
    const headers = { Accept: 'application/json' }
    let body
    const data = options.data || {}
    if (method === 'GET') {
      const query = new URLSearchParams()
      Object.entries(data).forEach(([key, value]) => {
        if (value != null && value !== '') query.append(key, value)
      })
      const text = query.toString()
      if (text) url += (url.includes('?') ? '&' : '?') + text
    } else {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(data)
    }
    fetch(url, { method, headers, body })
      .then(async (response) => {
        const raw = await response.text()
        let payload = {}
        if (raw) {
          try {
            payload = JSON.parse(raw)
          } catch {
            payload = { message: raw }
          }
        }
        options.success?.({ statusCode: response.status, data: payload })
      })
      .catch((error) => options.fail?.(error))
  },
}

globalThis.uni = uni
