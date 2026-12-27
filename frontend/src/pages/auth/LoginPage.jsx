import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { HeartPulse, Loader2, LogIn } from 'lucide-react'
import { getDashboardPathForRole, useAuth } from '../../context/AuthContext'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../../components/common/StatusBanner'

export function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const { login, authError } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await login({ email: email.trim(), password })
      navigate(getDashboardPathForRole(res.role), { replace: true })
    } catch (err) {
      setError(getApiErrorMessage(err, 'Invalid email or password.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-700 text-white">
            <HeartPulse className="h-7 w-7" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Sign In</h1>
            <p className="text-sm text-slate-600">ArogyaSetu AI Healthcare Platform</p>
          </div>
        </div>

        {(error || authError) && (
          <StatusBanner type="error" className="mb-5">
            {error || authError}
          </StatusBanner>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="mb-1.5 block text-base font-semibold text-slate-800">
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="rahul@example.com"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 placeholder:text-slate-400"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="mb-1.5 block text-base font-semibold text-slate-800">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 placeholder:text-slate-400"
            />
          </div>

          <div className="flex justify-end">
            <Link to="/forgot-password" className="text-sm font-semibold text-teal-700 hover:underline">
              Forgot password?
            </Link>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <LogIn className="h-5 w-5" />}
            <span>{loading ? 'Signing in...' : 'Sign In'}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-base text-slate-600">
          New to ArogyaSetu AI?{' '}
          <Link to="/register" className="font-semibold text-teal-700 hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  )
}
