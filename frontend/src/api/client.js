import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:9000'
console.log('[AFRAS] API_BASE_URL=', API_BASE_URL)

export const toWebSocketUrl = (path) => {
  const baseUrl = new URL(API_BASE_URL)
  baseUrl.protocol = baseUrl.protocol === 'https:' ? 'wss:' : 'ws:'
  baseUrl.pathname = path
  baseUrl.search = ''
  baseUrl.hash = ''
  return baseUrl.toString()
}

const api = axios.create({ baseURL: API_BASE_URL })
const refreshClient = axios.create({ baseURL: API_BASE_URL })

const clearAuthAndRedirect = () => {
  localStorage.clear()
  if (window.location.pathname !== '/login') {
    window.location.href = '/login'
  }
}

// Attach JWT access token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// On 401: attempt silent refresh, then retry
api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const refreshToken = localStorage.getItem('refresh_token')
      if (!refreshToken) {
        clearAuthAndRedirect()
        return Promise.reject(error)
      }
      try {
        const { data } = await refreshClient.post('/auth/refresh', { refresh_token: refreshToken })
        localStorage.setItem('access_token', data.access_token)
        localStorage.setItem('refresh_token', data.refresh_token)
        original.headers = original.headers || {}
        original.headers.Authorization = `Bearer ${data.access_token}`
        return api(original)
      } catch {
        clearAuthAndRedirect()
      }
    }
    return Promise.reject(error)
  }
  
)

export default api
