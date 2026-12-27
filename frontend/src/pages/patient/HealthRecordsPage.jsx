import { useEffect, useState } from 'react'
import { FolderHeart, Lock, ShieldCheck } from 'lucide-react'
import { getPatientProfile } from '../../services/patientService'
import { listMedicineReports } from '../../services/medicineService'
import { PREVIEW_DOCUMENTS, uploadHealthDocument } from '../../services/healthRecordService'
import { MockPreviewBadge, StatusBanner } from '../../components/common/StatusBanner'

export function HealthRecordsPage() {
  const [profile, setProfile] = useState(null)
  const [reports, setReports] = useState([])
  const [uploadMsg, setUploadMsg] = useState('')

  useEffect(() => {
    Promise.allSettled([getPatientProfile(), listMedicineReports()]).then(([p, r]) => {
      if (p.status === 'fulfilled') setProfile(p.value?.profile || null)
      if (r.status === 'fulfilled') setReports(r.value?.reports || [])
    })
  }, [])

  const handleUploadPreview = async () => {
    try {
      await uploadHealthDocument()
    } catch (err) {
      setUploadMsg(err.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-3">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
            <FolderHeart className="h-6 w-6" />
          </span>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Digital Health Records</h1>
            <p className="text-base text-slate-600">
              Your verified patient profile, saved medicine safety reports, and document consent controls.
            </p>
          </div>
        </div>
      </div>

      {/* Live Profile & Reports */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-xl font-bold text-slate-900">Patient Profile (Live)</h2>
          {profile ? (
            <dl className="mt-4 space-y-2 text-base">
              <div><dt className="inline font-semibold">Name: </dt><dd className="inline">{profile.full_name}</dd></div>
              <div><dt className="inline font-semibold">Age / Gender: </dt><dd className="inline">{profile.age} yrs, {profile.gender}</dd></div>
              <div><dt className="inline font-semibold">Phone: </dt><dd className="inline">{profile.phone}</dd></div>
              <div><dt className="inline font-semibold">Address: </dt><dd className="inline">{profile.address}</dd></div>
            </dl>
          ) : (
            <p className="mt-3 text-base text-slate-600">No profile created yet.</p>
          )}
        </section>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-xl font-bold text-slate-900">Medicine Safety Reports (Live)</h2>
          {reports.length === 0 ? (
            <p className="mt-3 text-base text-slate-600">No safety reports saved yet.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {reports.map((r) => (
                <li key={r.id} className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
                  <ShieldCheck className="h-4 w-4 text-teal-700" />
                  <span className="font-semibold">{(r.medicines || []).map((m) => m.name).join(', ')}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Documents & ABDM Modular Placeholder */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold text-slate-900">Uploaded Health Documents &amp; ABDM Consent</h2>
          <MockPreviewBadge label="Document Upload & ABDM Pending Backend" />
        </div>

        {uploadMsg && <StatusBanner type="warning" className="mt-4">{uploadMsg}</StatusBanner>}

        <div className="mt-4 space-y-3">
          {PREVIEW_DOCUMENTS.map((doc) => (
            <div key={doc.id} className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <div>
                <p className="font-semibold text-slate-900">{doc.title}</p>
                <p className="text-sm text-slate-600">{doc.category} • {doc.uploadedAt}</p>
              </div>
              <span className="text-xs font-semibold text-amber-800">Sample Preview</span>
            </div>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-200 bg-sky-50 p-4">
          <div className="flex items-start gap-3">
            <Lock className="mt-0.5 h-5 w-5 text-sky-800" />
            <div>
              <p className="font-bold text-sky-950">ABDM / ABHA Consent Module (Not Connected)</p>
              <p className="text-sm text-sky-900">
                Modular placeholder ready for future ABHA ID linking and patient-controlled consent artifacts.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleUploadPreview}
            className="min-h-11 rounded-xl bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800"
          >
            Upload Document
          </button>
        </div>
      </section>
    </div>
  )
}
