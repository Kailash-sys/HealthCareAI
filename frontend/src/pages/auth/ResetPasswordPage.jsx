import { useState } from 'react'
import { Link } from 'react-router-dom'
import { KeyRound, Loader2 } from 'lucide-react'
import { updateUserPassword } from '../../services/authService'
import { StatusBanner } from '../../components/common/StatusBanner'

export function ResetPasswordPage() {
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')

    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      const res = await updateUserPassword(password)
      setSuccess(res.message)
    } catch (err) {
      setError(err.message || 'Unable to update password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">Set New Password</h1>
        <p className="mt-1 text-base text-slate-600">Choose a strong new password for your account.</p>

        {error && <StatusBanner type="error" className="mt-4">{error}</StatusBanner>}
        {success && (
          <StatusBanner type="success" className="mt-4">
            {success}{' '}
            <Link to="/login" className="font-semibold underline">
              Sign in now
            </Link>
          </StatusBanner>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="new-pw" className="mb-1.5 block text-base font-semibold text-slate-800">
              New Password
            </label>
            <input
              id="new-pw"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="confirm-pw" className="mb-1.5 block text-base font-semibold text-slate-800">
              Confirm Password
            </label>
            <input
              id="confirm-pw"
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <KeyRound className="h-5 w-5" />}
            <span>{loading ? 'Updating...' : 'Update Password'}</span>
          </button>
        </form>
      </div>
    </div>
  )
}
