import axios from 'axios'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '',
  timeout: 20000,
})

// 統一解包 { code, message, data }，成功碼為 0 或 200
http.interceptors.response.use(
  (response) => {
    const body = response.data
    if (body && typeof body === 'object' && !Array.isArray(body) && 'code' in body && 'data' in body) {
      const code = Number(body.code)
      if (code === 0 || code === 200) return body.data
      const error = new Error(body.message || '请求失败')
      error.code = body.code
      return Promise.reject(error)
    }
    return body
  },
  (error) => {
    const data = error.response?.data
    const status = error.response?.status
    let message = ''
    if (data && typeof data === 'object') message = data.message || (typeof data.detail === 'string' ? data.detail : '')
    if (!message) {
      if (status >= 500) message = '服务异常，请稍后重试'
      else if (status === 404) message = '资源不存在'
      else if (status === 403) message = '没有权限'
      else if (status === 400) message = '参数错误'
      else if (!error.response) message = '网络异常'
      else message = '请求失败'
    }
    const wrapped = new Error(message)
    wrapped.status = status
    return Promise.reject(wrapped)
  },
)

export default http
