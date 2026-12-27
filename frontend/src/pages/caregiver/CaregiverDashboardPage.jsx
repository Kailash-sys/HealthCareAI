import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Loader2,
  Phone,
  Send,
  User,
  Users,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { getApiErrorMessage } from '../../services/apiClient'
import {
  getCaregiverPatientOverview,
  listCaregiverPatients,
  requestCaregiverAccess,
} from '../../services/caregiverService'
import {
  deleteNotification,
  listNotifications,
  markNotificationRead,
} from '../../services/notificationService'
import { StatusBanner } from '../../components/common/StatusBanner'
import { NotificationPreferencesCard } from '../../components/notifications/NotificationPreferencesCard'

export function CaregiverDashboardPage() {
  const { accountProfile } = useAuth()
  const [patients, setPatients] = useState([])
  const [pendingRequests, setPendingRequests] = useState([])
  const [alerts, setAlerts] = useState([])
  const [selectedOverview, setSelectedOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [patientEmail, setPatientEmail] = useState('')
  const [relationship, setRelationship] = useState('Family')
  const [submitting, setSubmitting] = useState(false)

  const loadPatients = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await listCaregiverPatients()
      setPatients(res?.patients || [])
      setPendingRequests(res?.pending_requests || [])
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load authorized patients.'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadPatients()
    listNotifications({ limit: 25 })
      .then((res) => setAlerts(res?.notifications || []))
      .catch(() => {})
  }, [])

  const handleSelectPatient = async (patientId) => {
    setDetailLoading(true)
    setError('')
    try {
      const res = await getCaregiverPatientOverview(patientId)
      setSelectedOverview(res)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load patient details.'))
      setSelectedOverview(null)
    } finally {
      setDetailLoading(false)
    }
  }

  const handleRequestAccess = async (e) => {
    e.preventDefault()
    if (!patientEmail.trim()) return
    setSubmitting(true)
    setError('')
    setNotice('')
    try {
      const res = await requestCaregiverAccess({
        patientEmail: patientEmail.trim(),
        relationship: relationship.trim() || 'Family',
      })
      setNotice(res?.message || 'Access request submitted.')
      setPatientEmail('')
      await loadPatients()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to submit access request.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header / Profile Overview */}
      <section className="rounded-3xl border border-teal-100 bg-gradient-to-r from-teal-700 to-emerald-700 p-6 text-white shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15">
              <Users className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-teal-100">
                Caregiver Portal
              </p>
              <h1 className="text-2xl font-bold sm:text-3xl">
                {accountProfile?.full_name || 'Caregiver Dashboard'}
              </h1>
              <p className="text-sm text-teal-50">
                {accountProfile?.email || 'Authenticated Caregiver'}
                {accountProfile?.phone ? ` • ${accountProfile.phone}` : ''}
              </p>
            </div>
          </div>

          <Link
            to="/patient/profile"
            className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 py-2 text-sm font-bold text-teal-800 hover:bg-teal-50"
          >
            <User className="h-4 w-4" aria-hidden="true" />
            My Profile
          </Link>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-teal-100">Authorized Patients</p>
            <p className="mt-1 text-2xl font-bold">{patients.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-teal-100">Pending Requests</p>
            <p className="mt-1 text-2xl font-bold">{pendingRequests.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-teal-100">Account Role</p>
            <p className="mt-1 text-lg font-bold capitalize">{accountProfile?.role || 'caregiver'}</p>
          </div>
        </div>
      </section>

      {error && <StatusBanner type="error">{error}</StatusBanner>}
      {notice && <StatusBanner type="success">{notice}</StatusBanner>}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Authorized Patients List + Request Form */}
        <section className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-xl font-bold text-slate-900">Authorized Patients</h2>

          {loading ? (
            <p className="flex items-center gap-2 text-base text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
              Loading authorized patients...
            </p>
          ) : patients.length === 0 ? (
            <StatusBanner type="info" title="No Authorized Patients Yet">
              Patients must approve your caregiver consent before you can view their records.
            </StatusBanner>
          ) : (
            <div className="space-y-3">
              {patients.map((item) => {
                const prof = item.profile || {}
                const isSelected = selectedOverview?.profile?.id === item.patient_id
                return (
                  <button
                    key={item.relationship_id}
                    type="button"
                    onClick={() => handleSelectPatient(item.patient_id)}
                    className={`w-full rounded-2xl border p-4 text-left transition ${
                      isSelected
                        ? 'border-teal-600 bg-teal-50/70'
                        : 'border-slate-200 bg-slate-50 hover:border-teal-300'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-base font-bold text-slate-900">
                        {prof.full_name || prof.email || item.patient_id}
                      </p>
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-900">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approved
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      Relationship: {item.relationship}
                      {prof.phone ? ` • ${prof.phone}` : ''}
                    </p>
                  </button>
                )
              })}
            </div>
          )}

          {/* Request Access Form */}
          <form onSubmit={handleRequestAccess} className="space-y-3 border-t border-slate-200 pt-5">
            <h3 className="text-base font-bold text-slate-900">Request Patient Access</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                type="email"
                required
                value={patientEmail}
                onChange={(e) => setPatientEmail(e.target.value)}
                placeholder="Patient email address"
                className="min-h-11 rounded-xl border border-slate-300 px-3.5 text-sm"
              />
              <input
                type="text"
                value={relationship}
                onChange={(e) => setRelationship(e.target.value)}
                placeholder="Relationship (e.g. Son, Spouse)"
                className="min-h-11 rounded-xl border border-slate-300 px-3.5 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              <span>Send Access Request</span>
            </button>
          </form>
        </section>

        {/* Selected Patient Details */}
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-xl font-bold text-slate-900">Patient Overview</h2>
          {detailLoading ? (
            <p className="mt-4 flex items-center gap-2 text-base text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
              Loading permitted records...
            </p>
          ) : !selectedOverview ? (
            <p className="mt-4 text-sm text-slate-600">
              Select an authorized patient on the left to view their emergency contacts and prescription schedule summary.
            </p>
          ) : (
            <div className="mt-4 space-y-5">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
                <p className="text-base font-bold text-slate-900">
                  {selectedOverview.profile?.full_name || selectedOverview.profile?.email || 'Patient'}
                </p>
                <p className="mt-1 text-slate-600">
                  {selectedOverview.profile?.age ? `${selectedOverview.profile.age} yrs` : ''}{' '}
                  {selectedOverview.profile?.gender || ''}
                  {selectedOverview.profile?.phone ? ` • ${selectedOverview.profile.phone}` : ''}
                </p>
              </div>

              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <Phone className="h-4 w-4 text-teal-700" />
                  Emergency Contacts ({(selectedOverview.emergency_contacts || []).length})
                </h3>
                {(selectedOverview.emergency_contacts || []).length === 0 ? (
                  <p className="mt-1.5 text-sm text-slate-500">No emergency contacts listed.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {selectedOverview.emergency_contacts.map((c) => (
                      <li key={c.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                        <span className="font-semibold text-slate-900">{c.contact_name}</span> ({c.relationship}) — {c.phone}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <FileText className="h-4 w-4 text-teal-700" />
                  Permitted Prescriptions ({(selectedOverview.prescriptions || []).length})
                </h3>
                {(selectedOverview.prescriptions || []).length === 0 ? (
                  <p className="mt-1.5 text-sm text-slate-500">No prescriptions uploaded yet.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {selectedOverview.prescriptions.map((rx) => (
                      <li key={rx.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
                        <p className="font-semibold text-slate-900">
                          {rx.doctor_name ? `Dr. ${rx.doctor_name}` : rx.filename}
                        </p>
                        <p className="text-xs text-slate-600">
                          {(rx.medicines || []).map((m) => m.medicine_name).filter(Boolean).join(', ') || 'No medicines listed'}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Caregiver Missed-Dose Alerts & Notification Preferences */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 text-rose-700" aria-hidden="true" />
          <h2 className="text-xl font-bold text-slate-900">Missed-Dose Alerts &amp; History ({alerts.length})</h2>
        </div>

        {alerts.length === 0 ? (
          <p className="mt-3 text-base text-slate-600">No caregiver alerts recorded yet.</p>
        ) : (
          <ul className="mt-4 space-y-2.5">
            {alerts.map((a) => (
              <li
                key={a.id}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-2xl border p-4 text-sm ${
                  a.status !== 'read' ? 'border-rose-200 bg-rose-50/70' : 'border-slate-200 bg-slate-50'
                }`}
              >
                <div>
                  <p className="font-bold text-slate-900">{a.title}</p>
                  <p className="text-slate-700">{a.message}</p>
                  <p className="mt-1 text-xs text-slate-500">
                    {a.created_at ? new Date(a.created_at).toLocaleString() : ''}
                  </p>
                </div>
                <div className="flex gap-2">
                  {a.status !== 'read' && (
                    <button
                      type="button"
                      onClick={async () => {
                        await markNotificationRead(a.id)
                        setAlerts((prev) => prev.map((x) => (x.id === a.id ? { ...x, status: 'read' } : x)))
                      }}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      Mark read
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteNotification(a.id)
                      setAlerts((prev) => prev.filter((x) => x.id !== a.id))
                    }}
                    className="rounded-lg border border-rose-200 bg-white px-3 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                  >
                    Dismiss
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <NotificationPreferencesCard role="caregiver" />
    </div>
  )
}
