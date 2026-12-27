import { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Loader2,
  Phone,
  Save,
  ShieldCheck,
  Trash2,
  UserCheck,
  UserPlus,
  XCircle,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { fetchMyAccountProfile, updateMyAccountProfile } from '../../services/authService'
import {
  createEmergencyContact,
  createPatientProfile,
  deleteEmergencyContact,
  getPatientProfile,
  grantCaregiverConsent,
  grantDoctorConsent,
  listEmergencyContacts,
  listMyCaregivers,
  listMyDoctors,
  updateCaregiverConsent,
  updateDoctorConsent,
  updatePatientProfile,
} from '../../services/patientService'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../../components/common/StatusBanner'

const EMPTY_FORM = {
  full_name: '',
  age: '',
  gender: 'Male',
  phone: '',
  address: '',
}

export function PatientProfilePage() {
  const { role, refreshAccount } = useAuth()
  const isPatient = role === 'patient'

  const [form, setForm] = useState(EMPTY_FORM)
  const [accountEmail, setAccountEmail] = useState('')
  const [hasProfile, setHasProfile] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  // Patient-only state: emergency contacts & consent relationships
  const [contacts, setContacts] = useState([])
  const [caregivers, setCaregivers] = useState([])
  const [doctors, setDoctors] = useState([])
  const [contactForm, setContactForm] = useState({ contact_name: '', phone: '', relationship: 'Family' })
  const [caregiverEmail, setCaregiverEmail] = useState('')
  const [caregiverRel, setCaregiverRel] = useState('Family')
  const [doctorEmail, setDoctorEmail] = useState('')
  const [actionBusy, setActionBusy] = useState(false)

  const loadPatientExtras = async () => {
    const [cRes, cgRes, drRes] = await Promise.allSettled([
      listEmergencyContacts(),
      listMyCaregivers(),
      listMyDoctors(),
    ])
    if (cRes.status === 'fulfilled') setContacts(cRes.value?.contacts || [])
    if (cgRes.status === 'fulfilled') setCaregivers(cgRes.value?.relationships || [])
    if (drRes.status === 'fulfilled') setDoctors(drRes.value?.relationships || [])
  }

  useEffect(() => {
    let active = true
    async function loadProfile() {
      setLoading(true)
      setError('')
      try {
        if (isPatient) {
          const [profRes, accRes] = await Promise.allSettled([
            getPatientProfile(),
            fetchMyAccountProfile(),
          ])
          if (!active) return
          if (accRes.status === 'fulfilled' && accRes.value?.profile) {
            setAccountEmail(accRes.value.profile.email || '')
          }
          if (profRes.status === 'fulfilled' && profRes.value?.profile) {
            const p = profRes.value.profile
            setForm({
              full_name: p.full_name || '',
              age: p.age ?? '',
              gender: p.gender || 'Male',
              phone: p.phone || '',
              address: p.address || '',
            })
            setHasProfile(Boolean(p.age !== null && p.age !== undefined && p.address))
          } else if (profRes.status === 'rejected' && profRes.reason?.response?.status !== 404) {
            setError(getApiErrorMessage(profRes.reason, 'Unable to load your profile.'))
          }
          await loadPatientExtras()
        } else {
          const acc = await fetchMyAccountProfile()
          if (!active) return
          const p = acc?.profile
          if (p) {
            setAccountEmail(p.email || '')
            setForm({
              full_name: p.full_name || '',
              age: p.age ?? '',
              gender: p.gender || '',
              phone: p.phone || '',
              address: p.address || '',
            })
            setHasProfile(true)
          }
        }
      } catch (err) {
        if (active) setError(getApiErrorMessage(err, 'Unable to load your profile.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    loadProfile()
    return () => {
      active = false
    }
  }, [isPatient])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setSaving(true)
    try {
      if (isPatient) {
        const ageNum = Number(form.age)
        if (!Number.isInteger(ageNum) || ageNum < 0 || ageNum > 150) {
          setError('Please enter a valid age between 0 and 150.')
          setSaving(false)
          return
        }
        const payload = {
          full_name: form.full_name.trim(),
          age: ageNum,
          gender: form.gender.trim(),
          phone: form.phone.trim(),
          address: form.address.trim(),
        }
        const res = hasProfile
          ? await updatePatientProfile(payload)
          : await createPatientProfile(payload)
        setHasProfile(true)
        setSuccess(res?.message || 'Patient profile saved successfully.')
      } else {
        const res = await updateMyAccountProfile({
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || undefined,
        })
        setSuccess(res?.message || 'Account profile updated successfully.')
      }
      await refreshAccount()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to save profile.'))
    } finally {
      setSaving(false)
    }
  }

  const handleAddContact = async (e) => {
    e.preventDefault()
    setActionBusy(true)
    setError('')
    try {
      await createEmergencyContact(contactForm)
      setContactForm({ contact_name: '', phone: '', relationship: 'Family' })
      await loadPatientExtras()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to add emergency contact.'))
    } finally {
      setActionBusy(false)
    }
  }

  const handleDeleteContact = async (id) => {
    setActionBusy(true)
    try {
      await deleteEmergencyContact(id)
      await loadPatientExtras()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to remove emergency contact.'))
    } finally {
      setActionBusy(false)
    }
  }

  const handleGrantCaregiver = async (e) => {
    e.preventDefault()
    setActionBusy(true)
    setError('')
    try {
      await grantCaregiverConsent({ caregiverEmail: caregiverEmail.trim(), relationship: caregiverRel.trim() || 'Family' })
      setCaregiverEmail('')
      await loadPatientExtras()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to grant caregiver access.'))
    } finally {
      setActionBusy(false)
    }
  }

  const handleGrantDoctor = async (e) => {
    e.preventDefault()
    setActionBusy(true)
    setError('')
    try {
      await grantDoctorConsent({ doctorEmail: doctorEmail.trim() })
      setDoctorEmail('')
      await loadPatientExtras()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to grant doctor access.'))
    } finally {
      setActionBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
              <UserCheck className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">My Profile</h1>
              <p className="text-sm text-slate-600">
                Role: <span className="font-semibold capitalize text-teal-700">{role}</span>
                {accountEmail ? ` • ${accountEmail}` : ''}
              </p>
            </div>
          </div>
        </div>

        {error && <StatusBanner type="error" className="mt-5">{error}</StatusBanner>}
        {success && <StatusBanner type="success" className="mt-5">{success}</StatusBanner>}

        {loading ? (
          <div className="mt-8 flex items-center gap-2 text-base text-slate-600">
            <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
            <span>Loading profile...</span>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-5">
            <div className="grid gap-5 sm:grid-cols-2">
              <div>
                <label htmlFor="prof-name" className="mb-1.5 block text-base font-semibold text-slate-800">
                  Full Name
                </label>
                <input
                  id="prof-name"
                  type="text"
                  required
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
                />
              </div>

              <div>
                <label htmlFor="prof-phone" className="mb-1.5 block text-base font-semibold text-slate-800">
                  Phone Number
                </label>
                <input
                  id="prof-phone"
                  type="tel"
                  required={isPatient}
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
                />
              </div>
            </div>

            {isPatient && (
              <>
                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label htmlFor="prof-age" className="mb-1.5 block text-base font-semibold text-slate-800">
                      Age (years)
                    </label>
                    <input
                      id="prof-age"
                      type="number"
                      min={0}
                      max={150}
                      required
                      value={form.age}
                      onChange={(e) => setForm({ ...form, age: e.target.value })}
                      className="min-h-12 w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900"
                    />
                  </div>
                  <div>
                    <label htmlFor="prof-gender" className="mb-1.5 block text-base font-semibold text-slate-800">
                      Gender
                    </label>
                    <select
                      id="prof-gender"
                      value={form.gender}
                      onChange={(e) => setForm({ ...form, gender: e.target.value })}
                      className="min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-base text-slate-900"
                    >
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                      <option value="Other">Other</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="prof-address" className="mb-1.5 block text-base font-semibold text-slate-800">
                    Address
                  </label>
                  <textarea
                    id="prof-address"
                    rows={2}
                    required
                    value={form.address}
                    onChange={(e) => setForm({ ...form, address: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 p-4 text-base text-slate-900"
                  />
                </div>
              </>
            )}

            <button
              type="submit"
              disabled={saving}
              className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-teal-700 px-6 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {saving ? <Loader2 className="h-5 w-5 animate-spin" /> : <Save className="h-5 w-5" />}
              <span>{saving ? 'Saving...' : 'Save Profile'}</span>
            </button>
          </form>
        )}
      </div>

      {/* Patient-only: Emergency Contacts & Consent Management */}
      {isPatient && (
        <>
          <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900">
              <Phone className="h-5 w-5 text-teal-700" />
              Emergency Contacts
            </h2>

            <form onSubmit={handleAddContact} className="mt-4 grid gap-3 sm:grid-cols-4">
              <input
                type="text"
                required
                placeholder="Contact Name"
                value={contactForm.contact_name}
                onChange={(e) => setContactForm({ ...contactForm, contact_name: e.target.value })}
                className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm"
              />
              <input
                type="tel"
                required
                placeholder="Phone"
                value={contactForm.phone}
                onChange={(e) => setContactForm({ ...contactForm, phone: e.target.value })}
                className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Relationship"
                value={contactForm.relationship}
                onChange={(e) => setContactForm({ ...contactForm, relationship: e.target.value })}
                className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm"
              />
              <button
                type="submit"
                disabled={actionBusy}
                className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl bg-teal-700 px-4 text-sm font-semibold text-white hover:bg-teal-800"
              >
                <UserPlus className="h-4 w-4" />
                Add
              </button>
            </form>

            {contacts.length > 0 && (
              <ul className="mt-4 space-y-2">
                {contacts.map((c) => (
                  <li key={c.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm">
                    <span>
                      <strong>{c.contact_name}</strong> ({c.relationship}) — {c.phone}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleDeleteContact(c.id)}
                      className="text-rose-700 hover:text-rose-900"
                      aria-label="Delete contact"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Caregiver Access Consent */}
            <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
                <ShieldCheck className="h-5 w-5 text-teal-700" />
                Caregiver Access Consent
              </h2>
              <form onSubmit={handleGrantCaregiver} className="mt-3 space-y-2.5">
                <input
                  type="email"
                  required
                  placeholder="Caregiver email"
                  value={caregiverEmail}
                  onChange={(e) => setCaregiverEmail(e.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
                />
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="Relationship"
                    value={caregiverRel}
                    onChange={(e) => setCaregiverRel(e.target.value)}
                    className="min-h-11 flex-1 rounded-xl border border-slate-300 px-3 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={actionBusy}
                    className="min-h-11 rounded-xl bg-teal-700 px-4 text-sm font-semibold text-white hover:bg-teal-800"
                  >
                    Approve
                  </button>
                </div>
              </form>

              <ul className="mt-4 space-y-2">
                {caregivers.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div>
                      <p className="font-bold text-slate-900">{r.relationship} ({r.permission_status})</p>
                      <p className="text-slate-600">ID: {r.caregiver_id}</p>
                    </div>
                    <div className="flex gap-1.5">
                      {r.permission_status !== 'approved' && (
                        <button
                          type="button"
                          onClick={async () => { await updateCaregiverConsent(r.id, 'approved'); await loadPatientExtras() }}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-100 px-2.5 py-1 font-semibold text-emerald-900"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                        </button>
                      )}
                      {r.permission_status !== 'revoked' && (
                        <button
                          type="button"
                          onClick={async () => { await updateCaregiverConsent(r.id, 'revoked'); await loadPatientExtras() }}
                          className="inline-flex items-center gap-1 rounded-lg bg-rose-100 px-2.5 py-1 font-semibold text-rose-900"
                        >
                          <XCircle className="h-3.5 w-3.5" /> Revoke
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>

            {/* Doctor Access Consent */}
            <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
              <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
                <ShieldCheck className="h-5 w-5 text-sky-700" />
                Doctor Access Consent
              </h2>
              <form onSubmit={handleGrantDoctor} className="mt-3 flex gap-2">
                <input
                  type="email"
                  required
                  placeholder="Doctor email"
                  value={doctorEmail}
                  onChange={(e) => setDoctorEmail(e.target.value)}
                  className="min-h-11 flex-1 rounded-xl border border-slate-300 px-3 text-sm"
                />
                <button
                  type="submit"
                  disabled={actionBusy}
                  className="min-h-11 rounded-xl bg-sky-700 px-4 text-sm font-semibold text-white hover:bg-sky-800"
                >
                  Approve
                </button>
              </form>

              <ul className="mt-4 space-y-2">
                {doctors.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div>
                      <p className="font-bold text-slate-900">Status: {r.access_status}</p>
                      <p className="text-slate-600">ID: {r.doctor_id}</p>
                    </div>
                    <div className="flex gap-1.5">
                      {r.access_status !== 'approved' && (
                        <button
                          type="button"
                          onClick={async () => { await updateDoctorConsent(r.id, 'approved'); await loadPatientExtras() }}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-100 px-2.5 py-1 font-semibold text-emerald-900"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                        </button>
                      )}
                      {r.access_status !== 'revoked' && (
                        <button
                          type="button"
                          onClick={async () => { await updateDoctorConsent(r.id, 'revoked'); await loadPatientExtras() }}
                          className="inline-flex items-center gap-1 rounded-lg bg-rose-100 px-2.5 py-1 font-semibold text-rose-900"
                        >
                          <XCircle className="h-3.5 w-3.5" /> Revoke
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  )
}
