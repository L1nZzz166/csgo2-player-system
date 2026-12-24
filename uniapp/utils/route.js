// 页面内部状态（标签、筛选）→ 地址栏同步（replaceState，不新增历史记录）
// 这样点进下级页面后按返回 / 刷新，都会回到离开时的标签与筛选，而不是回到默认页签。

export function syncQuery(path, params = {}) {
  if (typeof window === 'undefined' || !window.history || !window.history.replaceState) return
  const search = new URLSearchParams()
  Object.keys(params).forEach((key) => {
    const value = params[key]
    if (value === '' || value === null || value === undefined || value === false) return
    search.set(key, String(value))
  })
  const qs = search.toString()
  const next = `#${path}${qs ? `?${qs}` : ''}`
  if (window.location.hash === next) return
  try {
    window.history.replaceState(window.history.state, '', next)
  } catch (err) {
    // 某些内嵌浏览器不允许 replaceState 时退化为不改地址栏
  }
}
