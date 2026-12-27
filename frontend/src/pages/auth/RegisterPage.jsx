import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { HeartPulse, Loader2, Stethoscope, User, UserPlus, Users } from 'lucide-react'
import { getDashboardPathForRole, useAuth } from '../../context/AuthContext'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../../components/common/StatusBanner'

const ROLE_OPTIONS = [
  { value: 'patient', label: 'Patient', desc: 'Manage prescriptions & health records', icon: User },
  { value: 'caregiver', label: 'Caregiver', desc: 'Support linked family members', icon: Users },
  { value: 'doctor', label: 'Doctor', desc: 'View consented patient records', icon: Stethoscope },
]

export function RegisterPage() {
  const [role, setRole] = useState('patient')
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const { register } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccessMessage('')

    if (password.length < 8) {
      setError('Password must be at least 8 characters long.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      const res = await register({
        email: email.trim(),
        password,
        role,
        fullName: fullName.trim(),
        phone: phone.trim(),
      })
      if (res?.access_token) {
        navigate(getDashboardPathForRole(res.role), { replace: true })
      } else {
        setSuccessMessage(res?.message || 'Registration successful. Please verify your email and sign in.')
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to register. Please check your details.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-700 text-white">
            <HeartPulse className="h-7 w-7" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Create Account</h1>
            <p className="text-sm text-slate-600">Choose your role and register with ArogyaSetu AI</p>
          </div>
        </div>

        {error && (
          <StatusBanner type="error" className="mb-5">
            {error}
          </StatusBanner>
        )}

        {successMessage && (
          <StatusBanner type="success" className="mb-5">
            {successMessage}
          </StatusBanner>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <span className="mb-2 block text-base font-semibold text-slate-800">Account Role</span>
            <div className="grid gap-2.5 sm:grid-cols-3">
              {ROLE_OPTIONS.map((opt) => {
                const Icon = opt.icon
                const active = role === opt.value
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setRole(opt.value)}
                    className={`rounded-2xl border p-3 text-left transition ${
                      active
                        ? 'border-teal-700 bg-teal-50 text-teal-950'
                        : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-slate-300'
                    }`}
                  >
                    <Icon className={`h-5 w-5 ${active ? 'text-teal-700' : 'text-slate-500'}`} />
                    <p className="mt-1.5 text-sm font-bold">{opt.label}</p>
                    <p className="text-xs text-slate-600">{opt.desc}</p>
                  </button>
                )
              })}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-name" className="mb-1.5 block text-sm font-semibold text-slate-800">
                Full Name
              </label>
              <input
                id="reg-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Rahul Sharma"
                className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="reg-phone" className="mb-1.5 block text-sm font-semibold text-slate-800">
                Phone Number
              </label>
              <input
                id="reg-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="9876543210"
                className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-email" className="mb-1.5 block text-base font-semibold text-slate-800">
              Email Address
            </label>
            <input
              id="reg-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="rahul@example.com"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="mb-1.5 block text-base font-semibold text-slate-800">
              Password (minimum 8 characters)
            </label>
            <input
              id="reg-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>

          <div>
            <label htmlFor="reg-confirm" className="mb-1.5 block text-base font-semibold text-slate-800">
              Confirm Password
            </label>
            <input
              id="reg-confirm"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <UserPlus className="h-5 w-5" />}
            <span>{loading ? 'Creating account...' : 'Create Account'}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-base text-slate-600">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-teal-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}
