import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  FileText,
  Loader2,
  Send,
  ShieldCheck,
  Stethoscope,
  User,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { getApiErrorMessage } from '../../services/apiClient'
import {
  getDoctorPatientRecords,
  listDoctorPatients,
  requestDoctorAccess,
} from '../../services/doctorService'
import { StatusBanner } from '../../components/common/StatusBanner'

export function DoctorDashboardPage() {
  const { accountProfile } = useAuth()
  const [patients, setPatients] = useState([])
  const [pendingRequests, setPendingRequests] = useState([])
  const [selectedRecords, setSelectedRecords] = useState(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [patientEmail, setPatientEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const loadPatients = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await listDoctorPatients()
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
  }, [])

  const handleSelectPatient = async (patientId) => {
    setDetailLoading(true)
    setError('')
    try {
      const res = await getDoctorPatientRecords(patientId)
      setSelectedRecords(res)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load patient records.'))
      setSelectedRecords(null)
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
      const res = await requestDoctorAccess({ patientEmail: patientEmail.trim() })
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
      <section className="rounded-3xl border border-sky-100 bg-gradient-to-r from-sky-700 to-teal-700 p-6 text-white shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15">
              <Stethoscope className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-sky-100">
                Doctor Portal
              </p>
              <h1 className="text-2xl font-bold sm:text-3xl">
                {accountProfile?.full_name || 'Doctor Dashboard'}
              </h1>
              <p className="text-sm text-sky-50">
                {accountProfile?.email || 'Authenticated Doctor'}
                {accountProfile?.phone ? ` • ${accountProfile.phone}` : ''}
              </p>
            </div>
          </div>

          <Link
            to="/patient/profile"
            className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-white px-4 py-2 text-sm font-bold text-sky-800 hover:bg-sky-50"
          >
            <User className="h-4 w-4" aria-hidden="true" />
            My Profile
          </Link>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-sky-100">Consented Patients</p>
            <p className="mt-1 text-2xl font-bold">{patients.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-sky-100">Pending Requests</p>
            <p className="mt-1 text-2xl font-bold">{pendingRequests.length}</p>
          </div>
          <div className="rounded-2xl bg-white/10 p-4">
            <p className="text-xs uppercase text-sky-100">Account Role</p>
            <p className="mt-1 text-lg font-bold capitalize">{accountProfile?.role || 'doctor'}</p>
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
              <Loader2 className="h-5 w-5 animate-spin text-sky-700" />
              Loading authorized patients...
            </p>
          ) : patients.length === 0 ? (
            <StatusBanner type="info" title="No Consented Patients Yet">
              Only patients who grant explicit consent can be accessed here.
            </StatusBanner>
          ) : (
            <div className="space-y-3">
              {patients.map((item) => {
                const prof = item.profile || {}
                const isSelected = selectedRecords?.profile?.id === item.patient_id
                return (
                  <button
                    key={item.relationship_id}
                    type="button"
                    onClick={() => handleSelectPatient(item.patient_id)}
                    className={`w-full rounded-2xl border p-4 text-left transition ${
                      isSelected
                        ? 'border-sky-600 bg-sky-50/70'
                        : 'border-slate-200 bg-slate-50 hover:border-sky-300'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-base font-bold text-slate-900">
                        {prof.full_name || prof.email || item.patient_id}
                      </p>
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-900">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Consent Granted
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      {prof.age ? `${prof.age} yrs • ` : ''}
                      {prof.gender || 'Patient'}
                      {prof.phone ? ` • ${prof.phone}` : ''}
                    </p>
                  </button>
                )
              })}
            </div>
          )}

          {/* Request Access Form */}
          <form onSubmit={handleRequestAccess} className="space-y-3 border-t border-slate-200 pt-5">
            <h3 className="text-base font-bold text-slate-900">Request Patient Record Access</h3>
            <div className="flex flex-wrap gap-3">
              <input
                type="email"
                required
                value={patientEmail}
                onChange={(e) => setPatientEmail(e.target.value)}
                placeholder="Patient email address"
                className="min-h-11 flex-1 rounded-xl border border-slate-300 px-3.5 text-sm"
              />
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800 disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span>Request Access</span>
              </button>
            </div>
          </form>
        </section>

        {/* Permitted Medical Records */}
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-xl font-bold text-slate-900">Permitted Patient Records</h2>
          {detailLoading ? (
            <p className="mt-4 flex items-center gap-2 text-base text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin text-sky-700" />
              Loading patient records...
            </p>
          ) : !selectedRecords ? (
            <p className="mt-4 text-sm text-slate-600">
              Select an authorized patient on the left to view their permitted prescriptions and medicine safety reports.
            </p>
          ) : (
            <div className="mt-4 space-y-5">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
                <p className="text-base font-bold text-slate-900">
                  {selectedRecords.profile?.full_name || selectedRecords.profile?.email || 'Patient'}
                </p>
                <p className="mt-1 text-slate-600">
                  {selectedRecords.profile?.age ? `${selectedRecords.profile.age} yrs • ` : ''}
                  {selectedRecords.profile?.gender || ''}
                  {selectedRecords.profile?.address ? ` • ${selectedRecords.profile.address}` : ''}
                </p>
              </div>

              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <FileText className="h-4 w-4 text-sky-700" />
                  Prescriptions ({(selectedRecords.prescriptions || []).length})
                </h3>
                {(selectedRecords.prescriptions || []).length === 0 ? (
                  <p className="mt-1.5 text-sm text-slate-500">No prescriptions saved.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {selectedRecords.prescriptions.map((rx) => (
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

              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <ShieldCheck className="h-4 w-4 text-sky-700" />
                  Medicine Safety Reports ({(selectedRecords.safety_reports || []).length})
                </h3>
                {(selectedRecords.safety_reports || []).length === 0 ? (
                  <p className="mt-1.5 text-sm text-slate-500">No safety reports saved.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {selectedRecords.safety_reports.map((rep) => (
                      <li key={rep.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
                        {(rep.medicines || []).map((m) => m.name).filter(Boolean).join(', ') || 'Safety Check'}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
