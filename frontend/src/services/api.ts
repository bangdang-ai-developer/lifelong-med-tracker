import axios, { AxiosInstance, AxiosError } from 'axios'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// Create axios instance
const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor to add auth token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('accessToken')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// Response interceptor for token refresh
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as any

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true

      try {
        const refreshToken = localStorage.getItem('refreshToken')
        if (refreshToken) {
          const response = await axios.post(`${API_BASE_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          })
          
          const { access_token, refresh_token } = response.data
          localStorage.setItem('accessToken', access_token)
          localStorage.setItem('refreshToken', refresh_token)
          
          return apiClient(originalRequest)
        }
      } catch (refreshError) {
        // Refresh failed, logout user
        localStorage.removeItem('accessToken')
        localStorage.removeItem('refreshToken')
        localStorage.removeItem('userData')
        window.location.href = '/auth/login'
      }
    }

    return Promise.reject(error)
  }
)

// Auth API
export const authApi = {
  login: async (data: { email: string; password: string }) => {
    const response = await apiClient.post('/auth/login', data)
    return response.data
  },

  register: async (data: { email: string; password: string; full_name: string; phone?: string }) => {
    const response = await apiClient.post('/auth/register', data)
    return response.data
  },

  refreshToken: async (refreshToken: string) => {
    const response = await apiClient.post('/auth/refresh', {
      refresh_token: refreshToken,
    })
    return response.data
  },

  getCurrentUser: async (token?: string) => {
    const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {}
    const response = await apiClient.get('/auth/me', config)
    return response.data
  },

  updateProfile: async (data: any, token?: string) => {
    const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {}
    const response = await apiClient.put('/auth/me', data, config)
    return response.data
  },

  logout: async () => {
    const response = await apiClient.post('/auth/logout')
    return response.data
  },
}

// Medication API
export const medicationApi = {
  getMedicationCourses: async (params?: {
    skip?: number
    limit?: number
    is_antibiotic?: boolean
    start_date?: string
    end_date?: string
  }) => {
    const response = await apiClient.get('/medications/courses', { params })
    return response.data
  },

  getMedicationCourse: async (courseId: number) => {
    const response = await apiClient.get(`/medications/courses/${courseId}`)
    return response.data
  },

  createMedicationCourse: async (data: any) => {
    const response = await apiClient.post('/medications/courses', data)
    return response.data
  },

  completeMedicationCourse: async (courseId: number, reason: string) => {
    const response = await apiClient.put(`/medications/courses/${courseId}/complete`, {
      completion_reason: reason,
    })
    return response.data
  },

  createDoseEvent: async (data: any) => {
    const response = await apiClient.post('/medications/dose-events', data)
    return response.data
  },

  getDoseEvents: async (params?: {
    medication_course_id?: number
    start_date?: string
    end_date?: string
    skip?: number
    limit?: number
  }) => {
    const response = await apiClient.get('/medications/dose-events', { params })
    return response.data
  },

  createSymptomLog: async (data: any) => {
    const response = await apiClient.post('/medications/symptoms', data)
    return response.data
  },

  createAdverseEvent: async (data: any) => {
    const response = await apiClient.post('/medications/adverse-events', data)
    return response.data
  },

  getAntibioticSummary: async () => {
    const response = await apiClient.get('/medications/antibiotic-summary')
    return response.data
  },
}

// Scanning API
export const scanApi = {
  parseInvoice: async (file: File, scanType: string = 'invoice') => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('scan_type', scanType)

    const response = await apiClient.post('/scan/parse', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  confirmScanItems: async (scanId: number, confirmations: any[]) => {
    const response = await apiClient.post('/scan/confirm', {
      scan_id: scanId,
      confirmations,
    })
    return response.data
  },

  getScanHistory: async () => {
    const response = await apiClient.get('/scan/history')
    return response.data
  },

  getScanDetails: async (scanId: number, includeItems: boolean = true) => {
    const response = await apiClient.get(`/scan/${scanId}`, {
      params: { include_items: includeItems },
    })
    return response.data
  },
}

// AI API
export const aiApi = {
  askQuestion: async (data: {
    question: string
    language?: string
    drug_name?: string
  }) => {
    const response = await apiClient.post('/ai/answer', data)
    return response.data
  },

  checkSafety: async (question: string) => {
    const response = await apiClient.get('/ai/safety-check', {
      params: { question },
    })
    return response.data
  },

  getSuggestedQuestions: async (params?: {
    drug_name?: string
    category?: string
    language?: string
  }) => {
    const response = await apiClient.get('/ai/suggested-questions', { params })
    return response.data
  },
}

// Drug API
export const drugApi = {
  searchDrugs: async (params: {
    q: string
    page?: number
    limit?: number
    is_antibiotic?: boolean
    atc_code?: string
  }) => {
    const response = await apiClient.get('/drugs/search', { params })
    return response.data
  },

  getDrug: async (drugId: number) => {
    const response = await apiClient.get(`/drugs/${drugId}`)
    return response.data
  },

  resolveDrugName: async (data: {
    drug_name: string
    strength?: string
  }) => {
    const response = await apiClient.post('/drugs/resolve', data)
    return response.data
  },
}

// Report API
export const reportApi = {
  createReport: async (data: any) => {
    const response = await apiClient.post('/reports/', data)
    return response.data
  },

  getReports: async (params?: { skip?: number; limit?: number }) => {
    const response = await apiClient.get('/reports/', { params })
    return response.data
  },

  getReport: async (reportId: number) => {
    const response = await apiClient.get(`/reports/${reportId}`)
    return response.data
  },

  generatePDF: async (reportId: number) => {
    const response = await apiClient.post(`/reports/${reportId}/generate-pdf`)
    return response.data
  },

  enableSharing: async (reportId: number, expiresHours: number = 72) => {
    const response = await apiClient.post(`/reports/${reportId}/share`, null, {
      params: { expires_hours: expiresHours },
    })
    return response.data
  },

  disableSharing: async (reportId: number) => {
    const response = await apiClient.delete(`/reports/${reportId}/share`)
    return response.data
  },

  getSharedReport: async (sharingToken: string) => {
    const response = await apiClient.get(`/reports/shared/${sharingToken}`)
    return response.data
  },

  deleteReport: async (reportId: number) => {
    const response = await apiClient.delete(`/reports/${reportId}`)
    return response.data
  },
}

export default apiClient