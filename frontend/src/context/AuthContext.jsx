import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { getStoredToken, setStoredToken } from '../services/apiClient'
import {
  extractRoleFromToken,
  fetchMyAccountProfile,
  loginUser,
  registerUser,
} from '../services/authService'

const AuthContext = createContext(null)

export function getDashboardPathForRole(role) {
  if (role === 'doctor') return '/doctor'
  if (role === 'caregiver') return '/caregiver'
  return '/patient'
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken())
  const [userId, setUserId] = useState(() => localStorage.getItem('hc_user_id'))
  const [role, setRole] = useState(() => extractRoleFromToken(getStoredToken()))
  const [accountProfile, setAccountProfile] = useState(null)
  const [authError, setAuthError] = useState(null)

  const logout = useCallback((reason = null) => {
    setStoredToken(null)
    localStorage.removeItem('hc_user_id')
    setToken(null)
    setUserId(null)
    setRole('patient')
    setAccountProfile(null)
    if (reason) setAuthError(reason)
  }, [])

  const refreshAccount = useCallback(async () => {
    if (!getStoredToken()) return null
    try {
      const res = await fetchMyAccountProfile()
      if (res?.profile) {
        setAccountProfile(res.profile)
        if (res.profile.role) setRole(res.profile.role)
        if (res.profile.id) {
          setUserId(res.profile.id)
          localStorage.setItem('hc_user_id', res.profile.id)
        }
        return res.profile
      }
    } catch {
      // 401 is handled by apiClient interceptor
    }
    return null
  }, [])

  useEffect(() => {
    if (token) {
      refreshAccount()
    }
  }, [token, refreshAccount])

  useEffect(() => {
    const handleUnauthorized = () => {
      logout('Your session has expired or is invalid. Please sign in again.')
    }
    window.addEventListener('hc:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('hc:unauthorized', handleUnauthorized)
  }, [logout])

  const login = async ({ email, password }) => {
    setAuthError(null)
    const res = await loginUser({ email, password })
    if (!res?.access_token) {
      throw new Error('No access token returned by authentication server.')
    }
    setStoredToken(res.access_token)
    if (res.user_id) localStorage.setItem('hc_user_id', res.user_id)
    const serverRole = res.role || extractRoleFromToken(res.access_token)
    setToken(res.access_token)
    setUserId(res.user_id || null)
    setRole(serverRole)
    return { ...res, role: serverRole }
  }

  const register = async ({ email, password, role: selectedRole = 'patient', fullName = '', phone = '' }) => {
    setAuthError(null)
    const res = await registerUser({
      email,
      password,
      role: selectedRole,
      fullName,
      phone,
    })
    if (res?.access_token) {
      setStoredToken(res.access_token)
      if (res.user_id) localStorage.setItem('hc_user_id', res.user_id)
      const serverRole = res.role || extractRoleFromToken(res.access_token)
      setToken(res.access_token)
      setUserId(res.user_id || null)
      setRole(serverRole)
      return { ...res, role: serverRole }
    }
    return res
  }

  return (
    <AuthContext.Provider
      value={{
        token,
        userId,
        role,
        accountProfile,
        refreshAccount,
        isAuthenticated: Boolean(token),
        authError,
        setAuthError,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
