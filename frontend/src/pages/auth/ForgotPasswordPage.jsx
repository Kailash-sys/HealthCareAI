import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Loader2, Mail } from 'lucide-react'
import { requestPasswordReset } from '../../services/authService'
import { StatusBanner } from '../../components/common/StatusBanner'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setLoading(true)
    try {
      const res = await requestPasswordReset(email.trim())
      setSuccess(res.message)
    } catch (err) {
      setError(err.message || 'Unable to send password reset email.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <Link to="/login" className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-teal-700 hover:underline">
          <ArrowLeft className="h-4 w-4" />
          Back to Sign In
        </Link>
        <h1 className="text-2xl font-bold text-slate-900">Forgot Password</h1>
        <p className="mt-1 text-base text-slate-600">
          Enter your registered email to receive a Supabase password reset link.
        </p>

        {error && <StatusBanner type="error" className="mt-4">{error}</StatusBanner>}
        {success && <StatusBanner type="success" className="mt-4">{success}</StatusBanner>}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="reset-email" className="mb-1.5 block text-base font-semibold text-slate-800">
              Email Address
            </label>
            <input
              id="reset-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="rahul@example.com"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Mail className="h-5 w-5" />}
            <span>{loading ? 'Sending...' : 'Send Reset Link'}</span>
          </button>
        </form>
      </div>
    </div>
  )
}
