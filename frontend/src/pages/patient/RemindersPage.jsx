import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Bell,
  Check,
  Clock,
  Edit3,
  History,
  Loader2,
  Pause,
  Play,
  Plus,
  SkipForward,
  Trash2,
  X,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { getApiErrorMessage } from '../../services/apiClient'
import { listCaregiverPatients } from '../../services/caregiverService'
import { listPrescriptions } from '../../services/prescriptionService'
import {
  createReminder,
  deleteReminder,
  getDoseHistory,
  getPrescriptionReminderCandidates,
  getTodaysSchedule,
  listReminders,
  pauseReminder,
  recordDoseStatus,
  resumeReminder,
  updateReminder,
} from '../../services/reminderService'
import { StatusBanner } from '../../components/common/StatusBanner'

const FREQUENCY_OPTIONS = [
  { value: 'once_daily', label: 'Once daily' },
  { value: 'twice_daily', label: 'Twice daily' },
  { value: 'three_times_daily', label: 'Three times daily' },
  { value: 'custom', label: 'Custom times' },
]

function getDefaultTimezone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Kolkata'
  } catch {
    return 'Asia/Kolkata'
  }
}

function todayIsoDate() {
  const now = new Date()
  const yyyy = now.getFullYear()
  const mm = String(now.getMonth() + 1).padStart(2, '0')
  const dd = String(now.getDate()).padStart(2, '0')
  return `${yyyy}-${mm}-${dd}`
}

const EMPTY_FORM = {
  medicine_name: '',
  strength: '',
  dosage_form: '',
  prescribed_dose: '',
  instructions: '',
  frequency: 'once_daily',
  scheduled_times: ['08:00'],
  start_date: todayIsoDate(),
  end_date: '',
  timezone: getDefaultTimezone(),
  prescription_id: '',
}

export function RemindersPage() {
  const { role } = useAuth()
  const isCaregiver = role === 'caregiver'
  const [searchParams] = useSearchParams()

  // Caregiver patient selector
  const [authorizedPatients, setAuthorizedPatients] = useState([])
  const [selectedPatientId, setSelectedPatientId] = useState('')

  // Data state
  const [reminders, setReminders] = useState([])
  const [todayOccurrences, setTodayOccurrences] = useState([])
  const [doseHistory, setDoseHistory] = useState([])
  const [prescriptions, setPrescriptions] = useState([])
  const [rxCandidates, setRxCandidates] = useState([])

  // Form & UI state
  const [form, setForm] = useState(EMPTY_FORM)
  const [newTimeInput, setNewTimeInput] = useState('20:00')
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [busyActionId, setBusyActionId] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadAllData = useCallback(async (targetPatientId = null) => {
    if (isCaregiver && !targetPatientId) {
      setReminders([])
      setTodayOccurrences([])
      setDoseHistory([])
      setLoading(false)
      return
    }
    setLoading(true)
    setError('')
    try {
      const opts = isCaregiver ? { patientId: targetPatientId } : {}
      const [remRes, schedRes, histRes] = await Promise.all([
        listReminders(opts),
        getTodaysSchedule(opts),
        getDoseHistory(opts),
      ])
      setReminders(remRes?.reminders || [])
      setTodayOccurrences(schedRes?.occurrences || [])
      setDoseHistory(histRes?.dose_logs || [])
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load medicine reminders.'))
    } finally {
      setLoading(false)
    }
  }, [isCaregiver])

  useEffect(() => {
    let active = true
    async function init() {
      if (isCaregiver) {
        setLoading(true)
        try {
          const res = await listCaregiverPatients()
          if (!active) return
          const pts = res?.patients || []
          setAuthorizedPatients(pts)
          if (pts.length > 0) {
            const firstId = pts[0].patient_id
            setSelectedPatientId(firstId)
            await loadAllData(firstId)
          } else {
            setLoading(false)
          }
        } catch (err) {
          if (active) {
            setError(getApiErrorMessage(err, 'Unable to load authorized patients.'))
            setLoading(false)
          }
        }
      } else {
        listPrescriptions()
          .then((res) => { if (active) setPrescriptions(res?.prescriptions || []) })
          .catch(() => {})

        const qpRxId = searchParams.get('prescriptionId')
        const qpMedIdx = searchParams.get('medicineIndex')
        if (qpRxId) {
          getPrescriptionReminderCandidates(qpRxId)
            .then((res) => {
              if (!active) return
              const cands = res?.candidates || []
              setRxCandidates(cands)
              setForm((prev) => ({ ...prev, prescription_id: qpRxId }))
              const targetIdx = qpMedIdx !== null ? Number(qpMedIdx) : 0
              const chosen = cands.find((c) => c.medicine_index === targetIdx && c.can_prefill)
              if (chosen) {
                setForm((prev) => ({
                  ...prev,
                  prescription_id: qpRxId,
                  medicine_name: chosen.medicine_name || prev.medicine_name,
                  strength: chosen.strength || '',
                  dosage_form: chosen.dosage_form || '',
                  prescribed_dose: chosen.prescribed_dose || '',
                  instructions: chosen.instructions || '',
                }))
              }
            })
            .catch(() => {})
        }
        await loadAllData(null)
      }
    }
    init()
    return () => { active = false }
  }, [isCaregiver, loadAllData, searchParams])

  const handlePatientSwitch = async (pid) => {
    setSelectedPatientId(pid)
    setEditingId(null)
    setForm(EMPTY_FORM)
    await loadAllData(pid)
  }

  const handleSelectPrescription = async (rxId) => {
    setForm((prev) => ({ ...prev, prescription_id: rxId }))
    setRxCandidates([])
    if (!rxId) return
    try {
      const res = await getPrescriptionReminderCandidates(rxId, {
        patientId: isCaregiver ? selectedPatientId : null,
      })
      setRxCandidates(res?.candidates || [])
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load medicines from selected prescription.'))
    }
  }

  const applyCandidate = (cand) => {
    setForm((prev) => ({
      ...prev,
      medicine_name: cand.medicine_name || prev.medicine_name,
      strength: cand.strength || '',
      dosage_form: cand.dosage_form || '',
      prescribed_dose: cand.prescribed_dose || '',
      instructions: cand.instructions || '',
    }))
  }

  const addTimeSlot = () => {
    if (!newTimeInput) return
    if (form.scheduled_times.includes(newTimeInput)) return
    setForm((prev) => ({
      ...prev,
      scheduled_times: [...prev.scheduled_times, newTimeInput].sort(),
    }))
  }

  const removeTimeSlot = (t) => {
    if (form.scheduled_times.length <= 1) return
    setForm((prev) => ({
      ...prev,
      scheduled_times: prev.scheduled_times.filter((x) => x !== t),
    }))
  }

  const startEdit = (rem) => {
    setEditingId(rem.id)
    setError('')
    setSuccess('')
    setForm({
      medicine_name: rem.medicine_name || '',
      strength: rem.strength || '',
      dosage_form: rem.dosage_form || '',
      prescribed_dose: rem.prescribed_dose || '',
      instructions: rem.instructions || '',
      frequency: rem.frequency || 'once_daily',
      scheduled_times: rem.scheduled_times?.length ? rem.scheduled_times : ['08:00'],
      start_date: rem.start_date || todayIsoDate(),
      end_date: rem.end_date || '',
      timezone: rem.timezone || getDefaultTimezone(),
      prescription_id: rem.prescription_id || '',
    })
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const cancelEdit = () => {
    setEditingId(null)
    setForm(EMPTY_FORM)
    setRxCandidates([])
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')

    if (form.end_date && form.end_date < form.start_date) {
      setError('End date cannot be earlier than start date.')
      return
    }
    if (form.scheduled_times.length === 0) {
      setError('Please add at least one daily reminder time.')
      return
    }

    const basePayload = {
      medicine_name: form.medicine_name.trim(),
      strength: form.strength.trim() || null,
      dosage_form: form.dosage_form.trim() || null,
      prescribed_dose: form.prescribed_dose.trim() || null,
      instructions: form.instructions.trim() || null,
      frequency: form.frequency,
      scheduled_times: form.scheduled_times,
      start_date: form.start_date,
      end_date: form.end_date || null,
      timezone: form.timezone.trim(),
    }

    setSubmitting(true)
    try {
      if (editingId) {
        const res = await updateReminder(editingId, basePayload)
        setSuccess(res?.message || 'Medicine reminder updated.')
        setEditingId(null)
      } else {
        const createPayload = {
          ...basePayload,
          ...(isCaregiver ? { patient_id: selectedPatientId } : {}),
          ...(form.prescription_id ? { prescription_id: form.prescription_id } : {}),
        }
        const res = await createReminder(createPayload)
        setSuccess(res?.message || 'Medicine reminder created.')
      }
      setForm(EMPTY_FORM)
      setRxCandidates([])
      await loadAllData(isCaregiver ? selectedPatientId : null)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to save medicine reminder.'))
    } finally {
      setSubmitting(false)
    }
  }

  const handleDoseAction = async (occ, status) => {
    const key = `${occ.reminder_id}-${occ.scheduled_at}`
    setBusyActionId(key)
    setError('')
    setSuccess('')
    try {
      const res = await recordDoseStatus(occ.reminder_id, {
        scheduledAt: occ.scheduled_at,
        status,
      })
      setSuccess(res?.message || `Dose marked as ${status}.`)
      await loadAllData(isCaregiver ? selectedPatientId : null)
    } catch (err) {
      setError(getApiErrorMessage(err, `Unable to mark dose as ${status}.`))
    } finally {
      setBusyActionId('')
    }
  }

  const handleTogglePause = async (rem) => {
    setBusyActionId(rem.id)
    setError('')
    setSuccess('')
    try {
      const res = rem.status === 'paused' ? await resumeReminder(rem.id) : await pauseReminder(rem.id)
      setSuccess(res?.message || 'Reminder status updated.')
      await loadAllData(isCaregiver ? selectedPatientId : null)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to update reminder status.'))
    } finally {
      setBusyActionId('')
    }
  }

  const handleDelete = async (rem) => {
    setBusyActionId(rem.id)
    setError('')
    setSuccess('')
    try {
      const res = await deleteReminder(rem.id)
      setSuccess(res?.message || 'Reminder deactivated (dose history preserved).')
      await loadAllData(isCaregiver ? selectedPatientId : null)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to deactivate reminder.'))
    } finally {
      setBusyActionId('')
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-700">
              <Bell className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">Medicine Reminders</h1>
              <p className="text-base text-slate-600">
                Manage medicine schedules, mark doses taken or skipped, and track dose history.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold capitalize text-teal-800">
            {role} Mode
          </span>
        </div>

        {isCaregiver && (
          <div className="mt-4 border-t border-slate-100 pt-4">
            <label htmlFor="cg-patient-select" className="mb-1.5 block text-sm font-semibold text-slate-800">
              Managing Reminders For Linked Patient
            </label>
            {authorizedPatients.length === 0 ? (
              <StatusBanner type="info" title="No Authorized Patients">
                Ask a patient to approve your caregiver consent before managing their reminders.
              </StatusBanner>
            ) : (
              <select
                id="cg-patient-select"
                value={selectedPatientId}
                onChange={(e) => handlePatientSwitch(e.target.value)}
                className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-4 text-base sm:max-w-md"
              >
                {authorizedPatients.map((p) => (
                  <option key={p.patient_id} value={p.patient_id}>
                    {p.profile?.full_name || p.profile?.email || p.patient_id} ({p.relationship})
                  </option>
                ))}
              </select>
            )}
          </div>
        )}
      </div>

      {error && <StatusBanner type="error">{error}</StatusBanner>}
      {success && <StatusBanner type="success">{success}</StatusBanner>}

      {(!isCaregiver || selectedPatientId) && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Add / Edit Reminder Form */}
            <form onSubmit={handleSubmit} className="space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-xl font-bold text-slate-900">
                  {editingId ? 'Edit Medicine Reminder' : 'Add Medicine Reminder'}
                </h2>
                {editingId && (
                  <button
                    type="button"
                    onClick={cancelEdit}
                    className="inline-flex items-center gap-1 text-sm font-semibold text-slate-600 hover:text-slate-900"
                  >
                    <X className="h-4 w-4" /> Cancel
                  </button>
                )}
              </div>

              {!editingId && !isCaregiver && prescriptions.length > 0 && (
                <div className="rounded-2xl border border-sky-200 bg-sky-50/50 p-3.5">
                  <label htmlFor="rx-prefill" className="block text-xs font-bold tracking-wide text-sky-900 uppercase">
                    Optional: Prefill From Saved Prescription
                  </label>
                  <select
                    id="rx-prefill"
                    value={form.prescription_id}
                    onChange={(e) => handleSelectPrescription(e.target.value)}
                    className="mt-1.5 min-h-10 w-full rounded-xl border border-sky-200 bg-white px-3 text-sm"
                  >
                    <option value="">-- Enter manually --</option>
                    {prescriptions.map((rx) => (
                      <option key={rx.id} value={rx.id}>
                        {rx.doctor_name ? `Dr. ${rx.doctor_name}` : rx.filename} ({(rx.medicines || []).length} meds)
                      </option>
                    ))}
                  </select>

                  {rxCandidates.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      {rxCandidates.map((cand, idx) =>
                        cand.can_prefill ? (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => applyCandidate(cand)}
                            className="rounded-full border border-emerald-300 bg-white px-3 py-1 text-xs font-semibold text-emerald-900 hover:bg-emerald-50"
                          >
                            Use Verified: {cand.medicine_name} {cand.strength ? `(${cand.strength})` : ''}
                          </button>
                        ) : (
                          <span
                            key={idx}
                            title="Verify this medicine in the Prescription Reader before creating a reminder"
                            className="rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-950"
                          >
                            {cand.medicine_name} (Verify in Prescription Reader first)
                          </span>
                        )
                      )}
                    </div>
                  )}
                </div>
              )}

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">Medicine Name *</label>
                <input
                  type="text"
                  required
                  value={form.medicine_name}
                  onChange={(e) => setForm({ ...form, medicine_name: e.target.value })}
                  placeholder="e.g., Dolo 650"
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3.5 text-base"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Strength (optional)</label>
                  <input
                    type="text"
                    value={form.strength}
                    onChange={(e) => setForm({ ...form, strength: e.target.value })}
                    placeholder="e.g., 650mg"
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Dosage Form (optional)</label>
                  <input
                    type="text"
                    value={form.dosage_form}
                    onChange={(e) => setForm({ ...form, dosage_form: e.target.value })}
                    placeholder="e.g., tablet"
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Prescribed Dose (optional)</label>
                  <input
                    type="text"
                    value={form.prescribed_dose}
                    onChange={(e) => setForm({ ...form, prescribed_dose: e.target.value })}
                    placeholder="e.g., 1 tablet"
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Frequency</label>
                  <select
                    value={form.frequency}
                    onChange={(e) => setForm({ ...form, frequency: e.target.value })}
                    className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
                  >
                    {FREQUENCY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">Instructions (optional)</label>
                <input
                  type="text"
                  value={form.instructions}
                  onChange={(e) => setForm({ ...form, instructions: e.target.value })}
                  placeholder="e.g., After food"
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3.5 text-sm"
                />
              </div>

              {/* Daily Scheduled Times */}
              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700">Daily Reminder Times *</label>
                <div className="flex flex-wrap gap-2">
                  {form.scheduled_times.map((t) => (
                    <span
                      key={t}
                      className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-sm font-semibold text-teal-900"
                    >
                      <Clock className="h-3.5 w-3.5" />
                      {t}
                      {form.scheduled_times.length > 1 && (
                        <button type="button" onClick={() => removeTimeSlot(t)} aria-label={`Remove ${t}`}>
                          <X className="h-3.5 w-3.5 text-teal-700 hover:text-rose-700" />
                        </button>
                      )}
                    </span>
                  ))}
                </div>
                <div className="mt-2 flex gap-2">
                  <input
                    type="time"
                    value={newTimeInput}
                    onChange={(e) => setNewTimeInput(e.target.value)}
                    className="min-h-10 rounded-xl border border-slate-300 px-3 text-sm"
                  />
                  <button
                    type="button"
                    onClick={addTimeSlot}
                    className="min-h-10 rounded-xl border border-slate-300 bg-slate-50 px-3 text-sm font-semibold text-slate-800 hover:bg-slate-100"
                  >
                    + Add Time
                  </button>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Start Date *</label>
                  <input
                    type="date"
                    required
                    value={form.start_date}
                    onChange={(e) => setForm({ ...form, start_date: e.target.value })}
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">End Date (optional)</label>
                  <input
                    type="date"
                    value={form.end_date}
                    onChange={(e) => setForm({ ...form, end_date: e.target.value })}
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700">Timezone</label>
                  <input
                    type="text"
                    required
                    value={form.timezone}
                    onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                    className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-teal-700 px-5 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <Plus className="h-5 w-5" />}
                <span>{editingId ? 'Save Changes' : 'Create Medicine Reminder'}</span>
              </button>
            </form>

            {/* Today's Medicine Schedule */}
            <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="text-xl font-bold text-slate-900">Today&apos;s Medicine Schedule</h2>
              <p className="text-sm text-slate-600">Mark each scheduled dose as Taken or Skipped.</p>

              {loading ? (
                <p className="mt-6 flex items-center gap-2 text-slate-600">
                  <Loader2 className="h-5 w-5 animate-spin text-teal-700" /> Loading schedule...
                </p>
              ) : todayOccurrences.length === 0 ? (
                <StatusBanner type="info" className="mt-4">
                  No active doses scheduled for today.
                </StatusBanner>
              ) : (
                <div className="mt-4 space-y-3">
                  {todayOccurrences.map((occ) => {
                    const key = `${occ.reminder_id}-${occ.scheduled_at}`
                    const isBusy = busyActionId === key
                    const localTimeLabel = new Date(occ.scheduled_at).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })
                    return (
                      <div
                        key={key}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4"
                      >
                        <div>
                          <p className="text-base font-bold text-slate-900">
                            {occ.medicine_name} {occ.strength ? `(${occ.strength})` : ''}
                          </p>
                          <p className="text-sm text-slate-600">
                            {localTimeLabel} • {occ.prescribed_dose || 'As prescribed'}
                            {occ.instructions ? ` • ${occ.instructions}` : ''}
                          </p>
                        </div>

                        {occ.status === 'pending' ? (
                          <div className="flex gap-2">
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleDoseAction(occ, 'taken')}
                              className="inline-flex min-h-10 items-center gap-1 rounded-xl bg-emerald-700 px-3.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
                            >
                              <Check className="h-4 w-4" /> Taken
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleDoseAction(occ, 'skipped')}
                              className="inline-flex min-h-10 items-center gap-1 rounded-xl border border-slate-300 bg-white px-3.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                            >
                              <SkipForward className="h-4 w-4" /> Skip
                            </button>
                          </div>
                        ) : (
                          <span
                            className={`rounded-full px-3 py-1 text-xs font-bold capitalize ${
                              occ.status === 'taken'
                                ? 'bg-emerald-100 text-emerald-900'
                                : 'bg-slate-200 text-slate-800'
                            }`}
                          >
                            {occ.status}
                          </span>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </section>
          </div>

          {/* All Configured Reminders */}
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-xl font-bold text-slate-900">Saved Medicine Reminders ({reminders.length})</h2>
            {loading ? (
              <p className="mt-4 text-slate-600">Loading reminders...</p>
            ) : reminders.length === 0 ? (
              <p className="mt-3 text-base text-slate-600">No medicine reminders created yet.</p>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {reminders.map((rem) => {
                  const isBusy = busyActionId === rem.id
                  return (
                    <div key={rem.id} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-lg font-bold text-slate-900">
                          {rem.medicine_name} {rem.strength ? `(${rem.strength})` : ''}
                        </p>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold capitalize ${
                            rem.status === 'active'
                              ? 'bg-emerald-100 text-emerald-900'
                              : rem.status === 'paused'
                              ? 'bg-amber-100 text-amber-950'
                              : 'bg-slate-200 text-slate-700'
                          }`}
                        >
                          {rem.status}
                        </span>
                      </div>
                      <p className="mt-1 text-sm text-slate-600">
                        Times: {(rem.scheduled_times || []).join(', ')} • {rem.frequency.replaceAll('_', ' ')}
                      </p>
                      <p className="text-xs text-slate-500">
                        From {rem.start_date}{rem.end_date ? ` to ${rem.end_date}` : ''} • {rem.timezone}
                      </p>

                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => startEdit(rem)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                        >
                          <Edit3 className="h-3.5 w-3.5" /> Edit
                        </button>
                        {rem.status !== 'completed' && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleTogglePause(rem)}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-950 hover:bg-amber-100"
                          >
                            {rem.status === 'paused' ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                            {rem.status === 'paused' ? 'Resume' : 'Pause'}
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleDelete(rem)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                        >
                          <Trash2 className="h-3.5 w-3.5" /> Deactivate
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </section>

          {/* Dose History */}
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center gap-2">
              <History className="h-5 w-5 text-teal-700" aria-hidden="true" />
              <h2 className="text-xl font-bold text-slate-900">Dose History</h2>
            </div>

            {doseHistory.length === 0 ? (
              <p className="mt-3 text-base text-slate-600">No doses recorded yet.</p>
            ) : (
              <ul className="mt-4 space-y-2.5">
                {doseHistory.map((log) => (
                  <li key={log.id} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm">
                    <div>
                      <p className="font-bold text-slate-900">{log.medicine_name_snapshot || 'Medicine'}</p>
                      <p className="text-xs text-slate-600">
                        Scheduled: {new Date(log.scheduled_at).toLocaleString()} • Recorded: {new Date(log.recorded_at).toLocaleString()}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-3 py-0.5 text-xs font-bold capitalize ${
                        log.status === 'taken'
                          ? 'bg-emerald-100 text-emerald-900'
                          : 'bg-slate-200 text-slate-800'
                      }`}
                    >
                      {log.status}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  )
}
