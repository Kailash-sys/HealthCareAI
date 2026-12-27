import { apiClient } from './apiClient'
import { isSupabaseConfigured, supabase } from './supabaseClient'

export async function registerUser({ email, password, role = 'patient', fullName = '', phone = '' }) {
  const { data } = await apiClient.post('/auth/register', {
    email,
    password,
    role,
    full_name: fullName,
    phone,
  })
  return data
}

export async function loginUser({ email, password }) {
  const { data } = await apiClient.post('/auth/login', { email, password })
  return data
}

export async function fetchMyAccountProfile() {
  const { data } = await apiClient.get('/auth/me')
  return data
}

export async function updateMyAccountProfile(payload) {
  const { data } = await apiClient.put('/auth/me', payload)
  return data
}

export async function requestPasswordReset(email) {
  if (!isSupabaseConfigured || !supabase) {
    throw new Error(
      'Supabase client environment variables (VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY) are not configured for password reset emails.'
    )
  }
  const { error } = await supabase.auth.resetPasswordForEmail(email, {
    redirectTo: `${window.location.origin}/reset-password`,
  })
  if (error) throw error
  return { message: 'Password reset link sent to your email.' }
}

export async function updateUserPassword(newPassword) {
  if (!isSupabaseConfigured || !supabase) {
    throw new Error(
      'Supabase client environment variables are not configured for password reset.'
    )
  }
  const { error } = await supabase.auth.updateUser({ password: newPassword })
  if (error) throw error
  return { message: 'Password updated successfully.' }
}

/**
 * Derive initial role hint from JWT claims when present.
 * Authoritative role is always confirmed via GET /auth/me.
 */
export function extractRoleFromToken(token) {
  if (!token) return 'patient'
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    const role =
      payload?.user_metadata?.role ||
      payload?.app_metadata?.role ||
      'patient'
    if (['patient', 'caregiver', 'doctor'].includes(role)) {
      return role
    }
    return 'patient'
  } catch {
    return 'patient'
  }
}
