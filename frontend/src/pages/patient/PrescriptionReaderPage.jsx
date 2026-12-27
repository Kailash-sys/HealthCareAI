import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  History,
  Image as ImageIcon,
  Loader2,
  Upload,
} from 'lucide-react'
import {
  listPrescriptions,
  uploadAndReadPrescription,
} from '../../services/prescriptionService'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../../components/common/StatusBanner'
import { PrescriptionMedicineCard } from '../../components/prescription/PrescriptionMedicineCard'

export function PrescriptionReaderPage() {
  const [file, setFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [resultImageUrl, setResultImageUrl] = useState('')
  const [processing, setProcessing] = useState(false)
  const [activeResult, setActiveResult] = useState(null)
  const [history, setHistory] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [error, setError] = useState('')

  const loadHistory = async () => {
    setLoadingHistory(true)
    try {
      const res = await listPrescriptions()
      setHistory(res?.prescriptions || [])
    } catch {
      // Non-blocking if prescriptions table is not yet created
    } finally {
      setLoadingHistory(false)
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])

  const handleFileSelect = (e) => {
    const selected = e.target.files?.[0]
    if (!selected) return
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    const objUrl = selected.type.startsWith('image/') ? URL.createObjectURL(selected) : ''
    setFile(selected)
    setPreviewUrl(objUrl)
    setError('')
  }

  const handleScan = async () => {
    if (!file) return
    setError('')
    setProcessing(true)
    try {
      const res = await uploadAndReadPrescription(file)
      setActiveResult(res)
      setResultImageUrl(previewUrl)
      await loadHistory()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to read prescription image.'))
    } finally {
      setProcessing(false)
    }
  }

  const handleSelectHistory = (rx) => {
    setActiveResult({ ...rx, prescription_id: rx.id, success: true })
    setResultImageUrl('')
    setError('')
  }

  const medicines = activeResult?.medicines || []
  const unclearCount = medicines.filter((m) => m.is_unclear).length
  const unverifiedCount = medicines.filter((m) => m.match_status !== 'verified').length

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-sky-50 text-sky-700">
              <FileText className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">AI Prescription Reader</h1>
              <p className="text-base text-slate-600">
                Upload a prescription photo to extract doctor instructions and view easy-to-read medicine information.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
            Qwen2.5-VL OCR + Medicine Knowledge
          </span>
        </div>

        <div className="mt-6">
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-sky-300 bg-sky-50/40 p-6 text-center hover:bg-sky-50">
            <Upload className="h-9 w-9 text-sky-700" aria-hidden="true" />
            <span className="mt-2 text-lg font-bold text-slate-900">Select Prescription Image</span>
            <span className="mt-1 text-sm text-slate-600">Supports JPG, JPEG, PNG, WEBP (max 10 MB)</span>
            <input
              type="file"
              accept=".jpg,.jpeg,.png,.webp"
              onChange={handleFileSelect}
              className="sr-only"
            />
          </label>
        </div>

        {file && (
          <div className="mt-5 space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <p className="font-semibold text-slate-900">Selected: {file.name}</p>
            {previewUrl && (
              <img
                src={previewUrl}
                alt="Selected prescription preview"
                className="max-h-72 rounded-xl border border-slate-200 object-contain"
              />
            )}
            <button
              type="button"
              disabled={processing}
              onClick={handleScan}
              className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-teal-700 px-6 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {processing ? <Loader2 className="h-5 w-5 animate-spin" /> : <FileText className="h-5 w-5" />}
              <span>{processing ? 'Analyzing Prescription & Medicines...' : 'Upload & Read Prescription'}</span>
            </button>

            {processing && (
              <StatusBanner type="info" title="Processing Prescription">
                Running Qwen2.5-VL OCR, verifying each medicine against regulatory sources, and generating simple explanations. This may take up to a minute.
              </StatusBanner>
            )}
          </div>
        )}

        {error && <StatusBanner type="error" className="mt-4">{error}</StatusBanner>}

        {activeResult && (
          <div className="mt-6 space-y-6 border-t border-slate-200 pt-6">
            {/* Prescription Summary Header */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-xl font-bold text-slate-900">Prescription Summary &amp; Medicine Guide</h2>
              <div className="flex flex-wrap items-center gap-2">
                {unclearCount > 0 ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-950">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    {unclearCount} Unclear Item(s) — Verify Handwriting
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-3 py-1 text-xs font-bold text-sky-900">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    OCR Reading Complete
                  </span>
                )}
                {activeResult.prescription_id && (
                  <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                    Saved to Health Records
                  </span>
                )}
              </div>
            </div>

            {/* Original Prescription Image + Summary Metadata */}
            <div className="grid gap-4 lg:grid-cols-3">
              {resultImageUrl && (
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-bold tracking-wide text-slate-600 uppercase">
                    <ImageIcon className="h-3.5 w-3.5" aria-hidden="true" />
                    Uploaded Prescription
                  </p>
                  <img
                    src={resultImageUrl}
                    alt="Uploaded prescription"
                    className="max-h-64 w-full rounded-xl border border-slate-200 bg-white object-contain"
                  />
                </div>
              )}

              <div className={`space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 ${resultImageUrl ? 'lg:col-span-2' : 'lg:col-span-3'}`}>
                <div className="grid gap-2 text-sm sm:grid-cols-2">
                  <p>
                    <strong>Patient:</strong> {activeResult.patient_name || 'Not printed'}
                  </p>
                  <p>
                    <strong>Doctor:</strong> {activeResult.doctor_name || 'Not printed'}
                  </p>
                  <p>
                    <strong>File:</strong> {activeResult.filename || 'Prescription image'}
                  </p>
                  <p>
                    <strong>Medicines Detected:</strong> {medicines.length}
                  </p>
                </div>

                {medicines.length > 0 && (
                  <div>
                    <p className="text-xs font-bold tracking-wide text-slate-500 uppercase">
                      Extracted Medicine Names
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-2">
                      {medicines.map((m, i) => (
                        <span
                          key={i}
                          className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                            m.is_unclear
                              ? 'border-amber-300 bg-amber-100 text-amber-950'
                              : 'border-slate-200 bg-white text-slate-800'
                          }`}
                        >
                          {m.medicine_name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* OCR / Verification Warnings */}
            {(unclearCount > 0 || unverifiedCount > 0) && (
              <StatusBanner type="warning" title="Handwriting &amp; Verification Notice">
                {unclearCount > 0 && (
                  <p>
                    {unclearCount} medicine entry(ies) had unclear handwriting or low OCR confidence and were not auto-matched to avoid wrong medicine information.
                  </p>
                )}
                {unverifiedCount > 0 && (
                  <p>
                    Some medicines have unverified or partial product matches. Always confirm the exact brand, strength, and dose with your doctor or pharmacist.
                  </p>
                )}
              </StatusBanner>
            )}

            {/* Expandable Medicine Cards */}
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-lg font-bold text-slate-900">
                  Medicines &amp; Detailed Information ({medicines.length})
                </h3>
                <p className="text-xs text-slate-500">
                  Click any medicine card to expand or collapse details
                </p>
              </div>

              {medicines.length === 0 ? (
                <StatusBanner type="warning">
                  No structured medicines were detected. Review the raw extracted text below or consult your pharmacist.
                </StatusBanner>
              ) : (
                <div className="space-y-3">
                  {medicines.map((item, idx) => (
                    <PrescriptionMedicineCard
                      key={`${item.medicine_name}-${idx}`}
                      item={item}
                      index={idx}
                      defaultExpanded={idx === 0}
                    />
                  ))}
                </div>
              )}
            </div>

            {activeResult.other_instructions?.length > 0 && (
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="font-bold text-slate-900">Other Prescription Instructions</p>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {activeResult.other_instructions.map((note, i) => (
                    <li key={i}>{note}</li>
                  ))}
                </ul>
              </div>
            )}

            {activeResult.extracted_text && (
              <details className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
                <summary className="cursor-pointer font-semibold text-slate-900">
                  Original Extracted OCR Text
                </summary>
                <p className="mt-2 whitespace-pre-wrap">{activeResult.extracted_text}</p>
              </details>
            )}

            <StatusBanner type="warning" title="Professional Confirmation Required">
              {activeResult.disclaimer}
            </StatusBanner>
          </div>
        )}
      </div>

      {/* Saved Prescription History */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-teal-700" aria-hidden="true" />
          <h2 className="text-xl font-bold text-slate-900">Saved Prescription History</h2>
        </div>

        {loadingHistory ? (
          <p className="mt-4 text-base text-slate-600">Loading prescriptions...</p>
        ) : history.length === 0 ? (
          <p className="mt-3 text-base text-slate-600">No saved prescriptions yet.</p>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {history.map((rx) => (
              <button
                key={rx.id}
                type="button"
                onClick={() => handleSelectHistory(rx)}
                className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-teal-300"
              >
                <p className="font-bold text-slate-900">
                  {rx.doctor_name ? `Dr. ${rx.doctor_name}` : rx.filename}
                </p>
                <p className="mt-1 text-sm text-slate-600">
                  {(rx.medicines || []).length} medicine(s) •{' '}
                  {rx.created_at ? new Date(rx.created_at).toLocaleString() : 'Saved'}
                </p>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
