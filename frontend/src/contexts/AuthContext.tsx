import React, { createContext, useContext, useReducer, useEffect, ReactNode } from 'react'
import { authApi } from '../services/api'

interface User {
  id: number
  uuid: string
  email: string
  full_name: string
  phone?: string
  is_active: boolean
  is_verified: boolean
  cloud_sync_enabled: boolean
  created_at: string
}

interface AuthState {
  user: User | null
  token: string | null
  refreshToken: string | null
  loading: boolean
  error: string | null
}

interface AuthContextType extends AuthState {
  login: (email: string, password: string) => Promise<void>
  register: (userData: RegisterData) => Promise<void>
  logout: () => void
  refreshAuth: () => Promise<void>
  updateProfile: (data: Partial<User>) => Promise<void>
}

interface RegisterData {
  email: string
  password: string
  full_name: string
  phone?: string
}

type AuthAction =
  | { type: 'AUTH_START' }
  | { type: 'AUTH_SUCCESS'; payload: { user: User; token: string; refreshToken: string } }
  | { type: 'AUTH_ERROR'; payload: string }
  | { type: 'AUTH_LOGOUT' }
  | { type: 'UPDATE_USER'; payload: User }

const initialState: AuthState = {
  user: null,
  token: null,
  refreshToken: null,
  loading: false,
  error: null,
}

const authReducer = (state: AuthState, action: AuthAction): AuthState => {
  switch (action.type) {
    case 'AUTH_START':
      return { ...state, loading: true, error: null }
    
    case 'AUTH_SUCCESS':
      return {
        ...state,
        user: action.payload.user,
        token: action.payload.token,
        refreshToken: action.payload.refreshToken,
        loading: false,
        error: null,
      }
    
    case 'AUTH_ERROR':
      return { ...state, loading: false, error: action.payload }
    
    case 'AUTH_LOGOUT':
      return { ...initialState }
    
    case 'UPDATE_USER':
      return { ...state, user: action.payload }
    
    default:
      return state
  }
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [state, dispatch] = useReducer(authReducer, initialState)

  // Load auth state from localStorage on mount
  useEffect(() => {
    const loadAuthState = () => {
      try {
        const token = localStorage.getItem('accessToken')
        const refreshToken = localStorage.getItem('refreshToken')
        const userData = localStorage.getItem('userData')

        if (token && refreshToken && userData) {
          const user = JSON.parse(userData)
          dispatch({
            type: 'AUTH_SUCCESS',
            payload: { user, token, refreshToken },
          })
        }
      } catch (error) {
        console.error('Error loading auth state:', error)
        logout()
      }
    }

    loadAuthState()
  }, [])

  // Save auth state to localStorage
  useEffect(() => {
    if (state.token && state.refreshToken && state.user) {
      localStorage.setItem('accessToken', state.token)
      localStorage.setItem('refreshToken', state.refreshToken)
      localStorage.setItem('userData', JSON.stringify(state.user))
    }
  }, [state.token, state.refreshToken, state.user])

  const login = async (email: string, password: string) => {
    dispatch({ type: 'AUTH_START' })
    
    try {
      const response = await authApi.login({ email, password })
      const userResponse = await authApi.getCurrentUser(response.access_token)
      
      dispatch({
        type: 'AUTH_SUCCESS',
        payload: {
          user: userResponse,
          token: response.access_token,
          refreshToken: response.refresh_token,
        },
      })
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || 'Login failed'
      dispatch({ type: 'AUTH_ERROR', payload: errorMessage })
      throw error
    }
  }

  const register = async (userData: RegisterData) => {
    dispatch({ type: 'AUTH_START' })
    
    try {
      const user = await authApi.register(userData)
      
      // Auto-login after registration
      await login(userData.email, userData.password)
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || 'Registration failed'
      dispatch({ type: 'AUTH_ERROR', payload: errorMessage })
      throw error
    }
  }

  const logout = () => {
    localStorage.removeItem('accessToken')
    localStorage.removeItem('refreshToken')
    localStorage.removeItem('userData')
    dispatch({ type: 'AUTH_LOGOUT' })
  }

  const refreshAuth = async () => {
    if (!state.refreshToken) {
      logout()
      return
    }

    try {
      const response = await authApi.refreshToken(state.refreshToken)
      const userResponse = await authApi.getCurrentUser(response.access_token)
      
      dispatch({
        type: 'AUTH_SUCCESS',
        payload: {
          user: userResponse,
          token: response.access_token,
          refreshToken: response.refresh_token,
        },
      })
    } catch (error) {
      console.error('Token refresh failed:', error)
      logout()
      throw error
    }
  }

  const updateProfile = async (data: Partial<User>) => {
    if (!state.token) {
      throw new Error('No authentication token')
    }

    try {
      const updatedUser = await authApi.updateProfile(data, state.token)
      dispatch({ type: 'UPDATE_USER', payload: updatedUser })
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || 'Profile update failed'
      throw new Error(errorMessage)
    }
  }

  const contextValue: AuthContextType = {
    ...state,
    login,
    register,
    logout,
    refreshAuth,
    updateProfile,
  }

  return (
    <AuthContext.Provider value={contextValue}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}