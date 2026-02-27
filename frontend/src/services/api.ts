import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import type {
  User,
  PlatformInfo,
  PlatformConnection,
  UserLike,
  LikesStats,
  Recommendation,
  SyncStatus,
} from '../types'

const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle 401 errors
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      // Try to refresh token
      try {
        const response = await axios.post('/api/v1/auth/refresh')
        const { access_token } = response.data
        useAuthStore.getState().setToken(access_token)

        // Retry original request
        error.config.headers.Authorization = `Bearer ${access_token}`
        return axios(error.config)
      } catch {
        // Refresh failed, logout
        useAuthStore.getState().logout()
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

// Auth
export const authApi = {
  logout: () => api.post('/auth/logout'),
  refresh: () => api.post<{ access_token: string }>('/auth/refresh'),
}

// User
export const userApi = {
  getMe: () => api.get<User>('/me'),
  updateMe: (data: { display_name?: string; avatar_url?: string }) =>
    api.patch<User>('/me', data),
  deleteMe: () => api.delete('/me'),
  exportData: () => api.get('/me/export', { responseType: 'blob' }),
}

// Platforms
export const platformsApi = {
  list: () => api.get<PlatformInfo[]>('/platforms'),
  listConnected: () => api.get<PlatformConnection[]>('/platforms/connected'),
  connect: (platform: string, profileUrl?: string) => {
    const params = profileUrl ? { profile_url: profileUrl } : {}
    return api.get<PlatformConnection>(`/platforms/${platform}/connect`, { params })
  },
  sync: (platform: string) => api.post<SyncStatus>(`/platforms/${platform}/sync`),
  disconnect: (platform: string) => api.delete(`/platforms/${platform}`),
}

// Likes
export const likesApi = {
  list: (params?: { media_type?: string; platform?: string; page?: number }) =>
    api.get<UserLike[]>('/likes', { params }),
  stats: () => api.get<LikesStats>('/likes/stats'),
  delete: (id: string) => api.delete(`/likes/${id}`),
}

// Recommendations
export const recommendationsApi = {
  list: () => api.get<Recommendation[]>('/recommendations'),
  generate: (params?: { media_types?: string[]; force_regenerate?: boolean }) =>
    api.post<Recommendation[]>('/recommendations/generate', params),
  dismiss: (id: string) => api.post(`/recommendations/${id}/dismiss`),
  save: (id: string) => api.post(`/recommendations/${id}/save`),
}

export default api
