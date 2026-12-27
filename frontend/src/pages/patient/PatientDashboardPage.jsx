import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Bell,
  Clock,
  FileText,
  FolderHeart,
  Loader2,
  ShieldCheck,
  User,
} from 'lucide-react'
import { useLanguage } from '../../context/LanguageContext'
import { getPatientProfile } from '../../services/patientService'
import { listMedicineReports } from '../../services/medicineService'
import { listPrescriptions } from '../../services/prescriptionService'
import { getTodaysSchedule } from '../../services/reminderService'
import { listNotifications, markNotificationRead } from '../../services/notificationService'
import { StatusBanner } from '../../components/common/StatusBanner'
import { NotificationPreferencesCard } from '../../components/notifications/NotificationPreferencesCard'

export function PatientDashboardPage() {
  const { t } = useLanguage()
  const [profile, setProfile] = useState(null)
  const [profileMissing, setProfileMissing] = useState(false)
  const [reports, setReports] = useState([])
  const [prescriptions, setPrescriptions] = useState([])
  const [todayOccurrences, setTodayOccurrences] = useState([])
  const [notifications, setNotifications] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    async function loadDashboard() {
      setLoading(true)
      try {
        const [profRes, repRes, rxRes, schedRes, notifRes] = await Promise.allSettled([
          getPatientProfile(),
          listMedicineReports(),
          listPrescriptions(),
          getTodaysSchedule(),
          listNotifications({ limit: 10 }),
        ])
        if (!active) return

        if (profRes.status === 'fulfilled') {
          setProfile(profRes.value?.profile || null)
        } else if (profRes.reason?.response?.status === 404) {
          setProfileMissing(true)
        }

        if (repRes.status === 'fulfilled') {
          setReports(repRes.value?.reports || [])
        }
        if (rxRes.status === 'fulfilled') {
          setPrescriptions(rxRes.value?.prescriptions || [])
        }
        if (schedRes.status === 'fulfilled') {
          setTodayOccurrences(schedRes.value?.occurrences || [])
        }
        if (notifRes.status === 'fulfilled') {
          setNotifications(notifRes.value?.notifications || [])
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    loadDashboard()
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <section className="rounded-3xl border border-teal-100 bg-gradient-to-r from-teal-700 to-sky-700 p-6 text-white shadow-sm sm:p-8">
        <p className="text-sm font-semibold uppercase tracking-wide text-teal-100">
          Patient Care Home
        </p>
        <h1 className="mt-1 text-2xl font-bold sm:text-3xl">
          {t('welcomeBack')}
          {profile?.full_name ? `, ${profile.full_name}` : ''}
        </h1>
        <p className="mt-2 max-w-2xl text-base text-teal-50">
          Check medicine safety, review prescriptions, and manage your personal health records in one place.
        </p>

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to="/patient/safety-checker"
            className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-white px-5 py-3 text-base font-bold text-teal-800 hover:bg-teal-50"
          >
            <ShieldCheck className="h-5 w-5" />
            <span>Check Medicine Safety</span>
          </Link>
          <Link
            to="/patient/health-records"
            className="inline-flex min-h-12 items-center gap-2 rounded-xl border border-white/40 bg-white/10 px-5 py-3 text-base font-semibold text-white hover:bg-white/20"
          >
            <FolderHeart className="h-5 w-5" />
            <span>Digital Health Records</span>
          </Link>
        </div>
      </section>

      {profileMissing && (
        <StatusBanner type="warning" title="Complete your patient profile">
          You have not created your profile yet.{' '}
          <Link to="/patient/profile" className="font-bold underline">
            Set up your profile now
          </Link>
          .
        </StatusBanner>
      )}

      {/* Quick Action Cards */}
      <section aria-label="Quick actions" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Link
          to="/patient/safety-checker"
          className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
        >
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
            <ShieldCheck className="h-6 w-6" />
          </span>
          <h2 className="mt-4 text-lg font-bold text-slate-900">Medicine Safety Checker</h2>
          <p className="mt-1 text-sm text-slate-600">
            Upload medicine photos or type names to check FDA info &amp; interactions.
          </p>
        </Link>

        <Link
          to="/patient/prescription-reader"
          className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
        >
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-sky-50 text-sky-700">
            <FileText className="h-6 w-6" />
          </span>
          <h2 className="mt-4 text-lg font-bold text-slate-900">AI Prescription Reader</h2>
          <p className="mt-1 text-sm text-slate-600">
            Scan prescriptions and review extracted medicine instructions.
          </p>
        </Link>

        <Link
          to="/patient/reminders"
          className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
        >
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
            <Bell className="h-6 w-6" />
          </span>
          <h2 className="mt-4 text-lg font-bold text-slate-900">Medicine Reminders</h2>
          <p className="mt-1 text-sm text-slate-600">
            Track today&apos;s doses and view weekly medication adherence.
          </p>
        </Link>

        <Link
          to="/patient/profile"
          className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-teal-300"
        >
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700">
            <User className="h-6 w-6" />
          </span>
          <h2 className="mt-4 text-lg font-bold text-slate-900">Patient Profile</h2>
          <p className="mt-1 text-sm text-slate-600">
            {profile ? `${profile.age} yrs • ${profile.gender} • ${profile.phone}` : 'Add your personal details'}
          </p>
        </Link>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Recent Safety Reports (LIVE) */}
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-xl font-bold text-slate-900">Recent Safety Checks</h2>
            <Link to="/patient/safety-checker" className="inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:underline">
              <span>View all</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {loading ? (
            <div className="mt-6 flex items-center gap-2 text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
              <span>Loading safety reports...</span>
            </div>
          ) : reports.length === 0 ? (
            <p className="mt-4 text-base text-slate-600">
              No saved medicine safety reports yet. Run a check in the Medicine Safety Checker.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {reports.slice(0, 3).map((rep) => (
                <li key={rep.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-slate-900">
                      {(rep.medicines || []).map((m) => m.name).join(', ')}
                    </p>
                    <span className="rounded-full bg-teal-100 px-3 py-0.5 text-xs font-semibold text-teal-800">
                      {rep.input_mode === 'image_confirmed' ? 'Image Scan' : 'Manual'}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-600">
                    {(rep.interactions || []).some((i) => i.interaction_found)
                      ? 'Potential FDA label interaction flagged — review details'
                      : 'No direct FDA label interaction found'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Today's Reminders (LIVE) */}
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xl font-bold text-slate-900">Today&apos;s Medicine Schedule</h2>
            <Link to="/patient/reminders" className="inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:underline">
              <span>Manage</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {todayOccurrences.length === 0 ? (
            <p className="mt-4 text-base text-slate-600">
              No active medicine doses scheduled for today.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {todayOccurrences.slice(0, 4).map((item, idx) => (
                <li key={`${item.reminder_id}-${idx}`} className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 p-4">
                  <div className="flex items-center gap-3">
                    <Clock className="h-5 w-5 text-teal-700" aria-hidden="true" />
                    <div>
                      <p className="font-semibold text-slate-900">{item.medicine_name}</p>
                      <p className="text-sm text-slate-600">
                        {item.prescribed_dose || item.strength || 'Scheduled'} •{' '}
                        {new Date(item.scheduled_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-semibold capitalize ${
                      item.status === 'taken'
                        ? 'bg-emerald-100 text-emerald-800'
                        : item.status === 'skipped'
                        ? 'bg-slate-200 text-slate-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {item.status}
                  </span>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between">
              <p className="font-semibold text-slate-900">Recent Prescriptions</p>
              <Link to="/patient/prescription-reader" className="text-sm font-semibold text-teal-700 hover:underline">
                Open Reader
              </Link>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              {prescriptions.length > 0
                ? `${prescriptions[0].doctor_name ? `Dr. ${prescriptions[0].doctor_name}` : prescriptions[0].filename} — ${(prescriptions[0].medicines || []).length} medicine(s)`
                : 'No prescriptions uploaded yet'}
            </p>
          </div>
        </section>
      </div>

      {/* Push Notification Settings & Recent Notification History */}
      <NotificationPreferencesCard role="patient" />

      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <h2 className="text-xl font-bold text-slate-900">Reminder &amp; Missed-Dose Notifications</h2>
        {notifications.length === 0 ? (
          <p className="mt-3 text-base text-slate-600">No notifications yet.</p>
        ) : (
          <ul className="mt-4 space-y-2.5">
            {notifications.map((n) => (
              <li
                key={n.id}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-2xl border p-3.5 text-sm ${
                  n.notification_type === 'missed_dose_patient'
                    ? 'border-rose-200 bg-rose-50/70'
                    : n.status !== 'read'
                    ? 'border-teal-200 bg-teal-50/50'
                    : 'border-slate-200 bg-slate-50'
                }`}
              >
                <div>
                  <p className="font-bold text-slate-900">{n.title}</p>
                  <p className="text-slate-700">{n.message}</p>
                </div>
                {n.status !== 'read' && (
                  <button
                    type="button"
                    onClick={async () => {
                      await markNotificationRead(n.id)
                      setNotifications((prev) => prev.map((x) => (x.id === n.id ? { ...x, status: 'read' } : x)))
                    }}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    Mark read
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
