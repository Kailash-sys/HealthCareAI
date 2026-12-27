import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  Bot,
  FileText,
  FolderHeart,
  HeartPulse,
  Home,
  Languages,
  LogOut,
  Menu,
  ShieldCheck,
  Stethoscope,
  User,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { useLanguage } from '../../context/LanguageContext'
import { OfflineBanner } from '../common/OfflineBanner'
import { NotificationBell } from '../notifications/NotificationBell'

export function AppLayout({ children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const { role, logout } = useAuth()
  const { language, setLanguage, t } = useLanguage()
  const navigate = useNavigate()

  const patientNav = [
    { to: '/patient', label: t('dashboard'), icon: Home },
    { to: '/patient/safety-checker', label: t('safetyChecker'), icon: ShieldCheck },
    { to: '/patient/prescription-reader', label: t('prescriptionReader'), icon: FileText },
    { to: '/patient/reminders', label: t('reminders'), icon: Bell },
    { to: '/patient/health-records', label: t('healthRecords'), icon: FolderHeart },
    { to: '/patient/ai-assistant', label: t('aiAssistant'), icon: Bot },
    { to: '/patient/profile', label: t('profile'), icon: User },
  ]

  const doctorNav = [
    { to: '/doctor', label: t('doctorPortal'), icon: Stethoscope },
    { to: '/patient/profile', label: t('profile'), icon: User },
  ]

  const caregiverNav = [
    { to: '/caregiver', label: t('caregiverPortal'), icon: Users },
    { to: '/caregiver/reminders', label: t('reminders'), icon: Bell },
    { to: '/patient/profile', label: t('profile'), icon: User },
  ]

  const navItems = role === 'doctor' ? doctorNav : role === 'caregiver' ? caregiverNav : patientNav
  const mobileBottomItems = navItems.slice(0, 4)

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <OfflineBanner />

      {/* Top Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-100 lg:hidden"
              aria-label="Toggle navigation menu"
            >
              {mobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
            <Link to={navItems[0].to} className="flex items-center gap-2.5">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white shadow-sm">
                <HeartPulse className="h-6 w-6" aria-hidden="true" />
              </span>
              <div>
                <span className="block text-lg font-bold tracking-tight text-slate-900">
                  {t('appName')}
                </span>
                <span className="block text-xs font-medium capitalize text-teal-700">
                  {role} Portal
                </span>
              </div>
            </Link>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <NotificationBell />
            <label className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-sm font-medium text-slate-700">
              <Languages className="h-4 w-4 text-teal-700" aria-hidden="true" />
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                aria-label="Select language"
                className="bg-transparent text-sm font-semibold text-slate-800 focus:outline-none"
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
                <option value="gu">ગુજરાતી</option>
              </select>
            </label>

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-rose-50 hover:text-rose-700"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">{t('logout')}</span>
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 pb-24 sm:px-6 lg:pb-8">
        {/* Desktop Sidebar */}
        <aside className="hidden w-64 shrink-0 lg:block">
          <nav
            aria-label="Main navigation"
            className="sticky top-24 space-y-1.5 rounded-2xl border border-slate-200 bg-white p-3 shadow-xs"
          >
            {navItems.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/patient' || item.to === '/doctor' || item.to === '/caregiver'}
                  className={({ isActive }) =>
                    `flex min-h-12 items-center gap-3 rounded-xl px-4 py-3 text-base font-semibold transition-colors ${
                      isActive
                        ? 'bg-teal-700 text-white shadow-xs'
                        : 'text-slate-700 hover:bg-slate-100'
                    }`
                  }
                >
                  <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
            <div className="mt-4 border-t border-slate-200 pt-3">
              <div className="flex items-center gap-2 px-3 text-xs font-medium text-slate-500">
                <Activity className="h-4 w-4 text-teal-700" aria-hidden="true" />
                <span>Verified {role} session</span>
              </div>
            </div>
          </nav>
        </aside>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden" onClick={() => setMobileMenuOpen(false)}>
            <nav
              aria-label="Mobile navigation"
              className="h-full w-72 space-y-1.5 bg-white p-4 shadow-xl"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
                <span className="text-lg font-bold text-teal-700">{t('appName')}</span>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-lg p-2 text-slate-600 hover:bg-slate-100"
                  aria-label="Close menu"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              {navItems.map((item) => {
                const Icon = item.icon
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/patient' || item.to === '/doctor' || item.to === '/caregiver'}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex min-h-12 items-center gap-3 rounded-xl px-4 py-3 text-base font-semibold ${
                        isActive ? 'bg-teal-700 text-white' : 'text-slate-700 hover:bg-slate-100'
                      }`
                    }
                  >
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </NavLink>
                )
              })}
            </nav>
          </div>
        )}

        {/* Main Content */}
        <main className="min-w-0 flex-1">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Quick mobile navigation"
        className="fixed right-0 bottom-0 left-0 z-30 flex border-t border-slate-200 bg-white lg:hidden"
      >
        {mobileBottomItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/patient' || item.to === '/doctor' || item.to === '/caregiver'}
              className={({ isActive }) =>
                `flex flex-1 flex-col items-center justify-center gap-1 py-2.5 text-xs font-semibold ${
                  isActive ? 'text-teal-700' : 'text-slate-600'
                }`
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span className="truncate max-w-20">{item.label}</span>
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}
