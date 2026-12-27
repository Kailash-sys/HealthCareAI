import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  FilePlus2,
  History,
  Loader2,
  Plus,
  ShieldCheck,
  Trash2,
  Upload,
} from 'lucide-react'
import {
  extractMedicinesFromImages,
  listMedicineReports,
  runMedicineSafetyCheck,
} from '../../services/medicineService'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../../components/common/StatusBanner'

export function MedicineSafetyPage() {
  const [mode, setMode] = useState('manual') // 'manual' | 'image'
  const [manualMedicines, setManualMedicines] = useState([
    { name: '', strength: '' },
    { name: '', strength: '' },
  ])

  // Image flow state
  const [selectedFiles, setSelectedFiles] = useState([])
  const [previewUrls, setPreviewUrls] = useState([])
  const [extracting, setExtracting] = useState(false)
  const [extractedItems, setExtractedItems] = useState([])
  const [rawOcrLines, setRawOcrLines] = useState([])
  const [extractMessage, setExtractMessage] = useState('')

  // Safety check + reports state
  const [checking, setChecking] = useState(false)
  const [activeReport, setActiveReport] = useState(null)
  const [savedReports, setSavedReports] = useState([])
  const [loadingReports, setLoadingReports] = useState(false)
  const [error, setError] = useState('')

  const loadReports = async () => {
    setLoadingReports(true)
    try {
      const res = await listMedicineReports()
      setSavedReports(res?.reports || [])
    } catch {
      // Non-blocking on initial view if table is not created yet
    } finally {
      setLoadingReports(false)
    }
  }

  useEffect(() => {
    loadReports()
  }, [])

  useEffect(() => {
    return () => {
      previewUrls.forEach((url) => URL.revokeObjectURL(url))
    }
  }, [previewUrls])

  const handleFileChange = (e) => {
    const files = Array.from(e.target.files || [])
    previewUrls.forEach((url) => URL.revokeObjectURL(url))
    setSelectedFiles(files)
    setPreviewUrls(files.map((f) => URL.createObjectURL(f)))
    setExtractedItems([])
    setRawOcrLines([])
    setExtractMessage('')
    setError('')
  }

  const handleExtractImages = async () => {
    if (selectedFiles.length === 0) {
      setError('Please select at least one medicine image first.')
      return
    }
    setError('')
    setExtracting(true)
    try {
      const res = await extractMedicinesFromImages(selectedFiles)
      setRawOcrLines(res?.raw_ocr_lines || [])
      setExtractMessage(res?.message || '')
      const items = (res?.extracted_medicines || []).map((m) => ({
        name: m.normalized_name || m.raw_name || '',
        strength: m.strength || '',
        ocrConfidence: m.ocr_confidence,
        needsConfirmation: m.needs_confirmation,
        confirmed: !m.needs_confirmation,
      }))
      setExtractedItems(items)
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to extract medicines from image(s).'))
    } finally {
      setExtracting(false)
    }
  }

  const handleRunSafetyCheck = async (inputMode, list) => {
    const cleaned = list
      .map((item) => ({
        name: (item.name || '').trim(),
        strength: (item.strength || '').trim() || null,
      }))
      .filter((item) => item.name.length >= 2)

    if (cleaned.length === 0) {
      setError('Please enter at least one valid medicine name (minimum 2 characters).')
      return
    }

    setError('')
    setChecking(true)
    try {
      const res = await runMedicineSafetyCheck({
        inputMode,
        medicines: cleaned,
      })
      setActiveReport(res?.report || null)
      await loadReports()
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to complete medicine safety check.'))
    } finally {
      setChecking(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
              <ShieldCheck className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">Medicine Safety Checker</h1>
              <p className="text-base text-slate-600">
                Check FDA drug label details and potential interactions before taking medicines together.
              </p>
            </div>
          </div>

          <div className="flex rounded-2xl border border-slate-200 bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => {
                setMode('manual')
                setError('')
              }}
              className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                mode === 'manual' ? 'bg-white text-teal-800 shadow-xs' : 'text-slate-600'
              }`}
            >
              Enter Manually
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('image')
                setError('')
              }}
              className={`min-h-11 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                mode === 'image' ? 'bg-white text-teal-800 shadow-xs' : 'text-slate-600'
              }`}
            >
              Upload Images
            </button>
          </div>
        </div>

        {error && (
          <StatusBanner type="error" className="mt-5">
            {error}
          </StatusBanner>
        )}

        {/* MODE A: MANUAL ENTRY */}
        {mode === 'manual' && (
          <div className="mt-6 space-y-4">
            <p className="text-base text-slate-700">
              Add one or more medicine names (generic or brand) and optional printed strength:
            </p>

            {manualMedicines.map((item, idx) => (
              <div key={idx} className="grid gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-12">
                <div className="sm:col-span-6">
                  <label className="mb-1 block text-sm font-semibold text-slate-700">
                    Medicine Name #{idx + 1}
                  </label>
                  <input
                    type="text"
                    value={item.name}
                    onChange={(e) => {
                      const next = [...manualMedicines]
                      next[idx].name = e.target.value
                      setManualMedicines(next)
                    }}
                    placeholder="e.g., Warfarin, Aspirin, Paracetamol"
                    className="min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-base"
                  />
                </div>
                <div className="sm:col-span-4">
                  <label className="mb-1 block text-sm font-semibold text-slate-700">
                    Strength (Optional)
                  </label>
                  <input
                    type="text"
                    value={item.strength}
                    onChange={(e) => {
                      const next = [...manualMedicines]
                      next[idx].strength = e.target.value
                      setManualMedicines(next)
                    }}
                    placeholder="e.g., 500mg"
                    className="min-h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-base"
                  />
                </div>
                <div className="flex items-end sm:col-span-2">
                  <button
                    type="button"
                    disabled={manualMedicines.length <= 1}
                    onClick={() =>
                      setManualMedicines(manualMedicines.filter((_, i) => i !== idx))
                    }
                    className="flex min-h-12 w-full items-center justify-center rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-40"
                    aria-label={`Remove medicine ${idx + 1}`}
                  >
                    <Trash2 className="h-5 w-5" />
                  </button>
                </div>
              </div>
            ))}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => setManualMedicines([...manualMedicines, { name: '', strength: '' }])}
                className="inline-flex min-h-12 items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-base font-semibold text-slate-800 hover:bg-slate-100"
              >
                <Plus className="h-5 w-5" />
                <span>Add Another Medicine</span>
              </button>

              <button
                type="button"
                disabled={checking}
                onClick={() => handleRunSafetyCheck('manual', manualMedicines)}
                className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-teal-700 px-6 py-2.5 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
              >
                {checking ? <Loader2 className="h-5 w-5 animate-spin" /> : <ShieldCheck className="h-5 w-5" />}
                <span>{checking ? 'Checking FDA Labels...' : 'Check Medicine Safety'}</span>
              </button>
            </div>
          </div>
        )}

        {/* MODE B: IMAGE UPLOAD + CONFIRMATION */}
        {mode === 'image' && (
          <div className="mt-6 space-y-5">
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-teal-300 bg-teal-50/40 p-6 text-center hover:bg-teal-50">
              <Camera className="h-10 w-10 text-teal-700" aria-hidden="true" />
              <span className="mt-2 text-lg font-bold text-slate-900">
                Upload Medicine Strip or Bottle Photos
              </span>
              <span className="mt-1 text-sm text-slate-600">
                Supports JPG, JPEG, PNG, WEBP (up to 10 images)
              </span>
              <input
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.webp"
                onChange={handleFileChange}
                className="sr-only"
              />
            </label>

            {previewUrls.length > 0 && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {previewUrls.map((url, idx) => (
                    <div key={url} className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50">
                      <img
                        src={url}
                        alt={`Medicine preview ${idx + 1}`}
                        className="h-32 w-full object-cover"
                      />
                      <p className="truncate px-2 py-1.5 text-xs font-medium text-slate-600">
                        {selectedFiles[idx]?.name}
                      </p>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  disabled={extracting}
                  onClick={handleExtractImages}
                  className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-sky-700 px-6 py-3 text-base font-semibold text-white hover:bg-sky-800 disabled:opacity-60"
                >
                  {extracting ? <Loader2 className="h-5 w-5 animate-spin" /> : <Upload className="h-5 w-5" />}
                  <span>{extracting ? 'Scanning Image Text...' : 'Extract Medicine Names'}</span>
                </button>
              </div>
            )}

            {extractMessage && (
              <StatusBanner type="info" title="Please review before safety check">
                {extractMessage}
              </StatusBanner>
            )}

            {extractedItems.length > 0 && (
              <div className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-5">
                <h2 className="text-lg font-bold text-slate-900">
                  Confirm Extracted Medicines
                </h2>
                {extractedItems.map((item, idx) => (
                  <div
                    key={idx}
                    className={`grid gap-3 rounded-2xl border p-4 sm:grid-cols-12 ${
                      item.needsConfirmation
                        ? 'border-amber-300 bg-amber-50/70'
                        : 'border-slate-200 bg-white'
                    }`}
                  >
                    <div className="sm:col-span-5">
                      <label className="mb-1 flex items-center gap-2 text-sm font-semibold text-slate-800">
                        <span>Medicine Name</span>
                        {item.needsConfirmation && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-200 px-2 py-0.5 text-xs font-bold text-amber-950">
                            <AlertTriangle className="h-3 w-3" />
                            Verify OCR
                          </span>
                        )}
                      </label>
                      <input
                        type="text"
                        value={item.name}
                        onChange={(e) => {
                          const next = [...extractedItems]
                          next[idx].name = e.target.value
                          setExtractedItems(next)
                        }}
                        className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-base"
                      />
                    </div>
                    <div className="sm:col-span-4">
                      <label className="mb-1 block text-sm font-semibold text-slate-800">
                        Strength (Only if printed)
                      </label>
                      <input
                        type="text"
                        value={item.strength}
                        placeholder="Not detected"
                        onChange={(e) => {
                          const next = [...extractedItems]
                          next[idx].strength = e.target.value
                          setExtractedItems(next)
                        }}
                        className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-base"
                      />
                    </div>
                    <div className="flex items-end gap-2 sm:col-span-3">
                      <button
                        type="button"
                        onClick={() =>
                          setExtractedItems(extractedItems.filter((_, i) => i !== idx))
                        }
                        className="flex min-h-11 w-full items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-sm font-semibold text-slate-700 hover:bg-rose-50 hover:text-rose-700"
                      >
                        <Trash2 className="h-4 w-4" />
                        <span>Remove</span>
                      </button>
                    </div>
                  </div>
                ))}

                {rawOcrLines.length > 0 && (
                  <details className="rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-600">
                    <summary className="cursor-pointer font-semibold text-slate-800">
                      View raw OCR text ({rawOcrLines.length} lines)
                    </summary>
                    <p className="mt-2 whitespace-pre-wrap">{rawOcrLines.join(' | ')}</p>
                  </details>
                )}

                <button
                  type="button"
                  disabled={checking}
                  onClick={() => handleRunSafetyCheck('image_confirmed', extractedItems)}
                  className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-teal-700 px-6 py-3 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                >
                  {checking ? <Loader2 className="h-5 w-5 animate-spin" /> : <CheckCircle2 className="h-5 w-5" />}
                  <span>{checking ? 'Checking FDA Labels...' : 'Confirm & Run Safety Check'}</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* ACTIVE SAFETY REPORT RESULTS */}
      {activeReport && (
        <section className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
            <div>
              <h2 className="text-xl font-bold text-slate-900">Safety Check Results</h2>
              <p className="text-sm text-slate-600">
                Checked medicines: {(activeReport.medicines || []).map((m) => m.name).join(', ')}
              </p>
            </div>
            <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              Source: OpenFDA Drug Label API
            </span>
          </div>

          {/* Interactions */}
          <div className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">Pair-wise Interaction Check</h3>
            {(activeReport.interactions || []).length === 0 ? (
              <StatusBanner type="info">
                At least two medicines are needed to check pair-wise interactions. FDA medicine information is shown below.
              </StatusBanner>
            ) : (
              activeReport.interactions.map((inter, idx) => (
                <div
                  key={idx}
                  className={`rounded-2xl border p-4 ${
                    inter.interaction_found
                      ? 'border-rose-300 bg-rose-50/70'
                      : 'border-slate-200 bg-slate-50'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-lg font-bold text-slate-900">
                      {inter.drug_a} + {inter.drug_b}
                    </p>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        inter.interaction_found
                          ? 'bg-rose-200 text-rose-950'
                          : 'bg-slate-200 text-slate-800'
                      }`}
                    >
                      {inter.severity}
                    </span>
                  </div>
                  <p className="mt-2 text-base text-slate-800">{inter.description}</p>
                  {inter.evidence?.length > 0 && (
                    <ul className="mt-3 space-y-1.5 rounded-xl bg-white p-3 text-sm text-slate-700">
                      {inter.evidence.map((ev, eIdx) => (
                        <li key={eIdx}>{ev}</li>
                      ))}
                    </ul>
                  )}
                  <p className="mt-2 text-xs font-medium text-slate-500">Source: {inter.source}</p>
                </div>
              ))
            )}
          </div>

          {/* FDA Drug Details */}
          <div className="space-y-3">
            <h3 className="text-lg font-bold text-slate-900">FDA Medicine Information</h3>
            <div className="grid gap-4 md:grid-cols-2">
              {(activeReport.fda_details || []).map((drug, idx) => (
                <div key={idx} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-lg font-bold text-slate-900">{drug.query_name}</p>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        drug.found ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-900'
                      }`}
                    >
                      {drug.found ? `US: ${drug.normalized_us_name}` : 'No FDA label found'}
                    </span>
                  </div>
                  {drug.generic_names?.length > 0 && (
                    <p className="mt-1 text-xs font-medium text-slate-600">
                      Generic: {drug.generic_names.join(', ')}
                    </p>
                  )}
                  {drug.indications && (
                    <p className="mt-2 text-sm text-slate-700">
                      <strong>Uses:</strong> {drug.indications}
                    </p>
                  )}
                  {drug.warnings && (
                    <p className="mt-2 text-sm text-slate-700">
                      <strong>Warnings:</strong> {drug.warnings}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>

          <StatusBanner type="warning" title="Important Medical Notice">
            {activeReport.disclaimer}
          </StatusBanner>
        </section>
      )}

      {/* SAVED REPORT HISTORY */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-teal-700" />
          <h2 className="text-xl font-bold text-slate-900">Saved Safety Reports</h2>
        </div>

        {loadingReports ? (
          <p className="mt-4 text-base text-slate-600">Loading saved reports...</p>
        ) : savedReports.length === 0 ? (
          <p className="mt-3 text-base text-slate-600">No saved reports found yet.</p>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {savedReports.map((rep) => (
              <button
                key={rep.id}
                type="button"
                onClick={() => setActiveReport(rep)}
                className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-teal-300"
              >
                <div>
                  <p className="font-bold text-slate-900">
                    {(rep.medicines || []).map((m) => m.name).join(', ')}
                  </p>
                  <p className="mt-0.5 text-sm text-slate-600">
                    {rep.created_at ? new Date(rep.created_at).toLocaleString() : 'Saved report'}
                  </p>
                </div>
                <FilePlus2 className="h-5 w-5 text-teal-700" />
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
