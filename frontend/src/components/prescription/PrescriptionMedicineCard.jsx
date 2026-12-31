import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  BellPlus,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Edit3,
  ExternalLink,
  Info,
  Loader2,
  Package,
  Pill,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { StatusBanner } from '../common/StatusBanner'
import { verifyPrescriptionMedicine } from '../../services/prescriptionService'

const UNAVAILABLE = 'Information not available'

function formatValue(val) {
  if (val === null || val === undefined) return UNAVAILABLE
  if (Array.isArray(val)) {
    const cleaned = val.map((v) => String(v || '').trim()).filter(Boolean)
    return cleaned.length > 0 ? cleaned.join(', ') : UNAVAILABLE
  }
  const str = String(val).trim()
  if (!str || str.toLowerCase() === 'not available') return UNAVAILABLE
  return str
}

function MatchBadge({ status, isUnclear }) {
  if (isUnclear) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-200 px-3 py-1 text-xs font-bold text-amber-950">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        UNCLEAR OCR — Confirm Manually
      </span>
    )
  }
  if (status === 'verified') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-3 py-1 text-xs font-bold text-sky-900">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Reference Match Verified
      </span>
    )
  }
  if (status === 'possible') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-950">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        Possible Reference Match
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-3 py-1 text-xs font-bold text-slate-800">
      <Info className="h-3.5 w-3.5" aria-hidden="true" />
      Reference Unverified
    </span>
  )
}

function InfoBlock({ label, value, highlight = false }) {
  const display = formatValue(value)
  const isMissing = display === UNAVAILABLE
  return (
    <div
      className={`rounded-xl border p-3.5 ${
        highlight ? 'border-rose-200 bg-rose-50/70' : 'border-slate-200 bg-white'
      }`}
    >
      <p className="text-xs font-bold tracking-wide text-slate-500 uppercase">{label}</p>
      <p
        className={`mt-1 whitespace-pre-line text-sm leading-relaxed ${
          isMissing ? 'italic text-slate-500' : 'text-slate-800'
        }`}
      >
        {display}
      </p>
    </div>
  )
}

export function PrescriptionMedicineCard({
  item,
  index,
  prescriptionId = null,
  onMedicineUpdated = null,
  defaultExpanded = false,
}) {
  const [expanded, setExpanded] = useState(defaultExpanded)
  const [showSources, setShowSources] = useState(false)
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false)

  // Medicine editing state (independent of verification dialog)
  const [isEditing, setIsEditing] = useState(false)
  const [editForm, setEditForm] = useState({
    medicine_name: item.medicine_name || '',
    extracted_strength: item.extracted_strength || '',
    extracted_dosage_form: item.extracted_dosage_form || '',
    dosage: item.dosage || '',
    frequency: item.frequency || '',
    duration: item.duration || '',
    instructions: item.instructions || '',
  })
  const [savingEdit, setSavingEdit] = useState(false)
  const [editError, setEditError] = useState('')
  const [editSuccess, setEditSuccess] = useState('')

  const verificationStatus = item.verification_status || 'pending_verification'
  const prescribed = item.prescribed_instructions || {
    medicine_name_as_written: item.medicine_name,
    prescribed_strength: item.extracted_strength,
    prescribed_dosage_form: item.extracted_dosage_form,
    prescribed_frequency: item.frequency,
    prescribed_timing: '',
    prescribed_duration: item.duration,
    instructions: item.instructions,
    is_unclear: item.is_unclear,
  }

  const refInfo = item.reference_medicine_info || null
  const ai = item.ai_explanation || null
  const safety = refInfo?.safety_and_risks || {}
  const sources = refInfo?.sources || []
  const sourceUrls = refInfo?.source_urls || []

  const hasBoxedWarning =
    refInfo?.boxed_warnings && formatValue(refInfo.boxed_warnings) !== UNAVAILABLE

  const openEditor = () => {
    setEditForm({
      medicine_name: item.medicine_name || '',
      extracted_strength: item.extracted_strength || '',
      extracted_dosage_form: item.extracted_dosage_form || '',
      dosage: item.dosage || '',
      frequency: item.frequency || '',
      duration: item.duration || '',
      instructions: item.instructions || '',
    })
    setEditError('')
    setEditSuccess('')
    setIsEditing(true)
    setExpanded(true)
  }

  const handleSaveEdit = async () => {
    if (!prescriptionId) {
      setEditError('Prescription must be saved before editing medicines.')
      return
    }
    if (!editForm.medicine_name.trim()) {
      setEditError('Medicine name cannot be empty.')
      return
    }

    setSavingEdit(true)
    setEditError('')
    setEditSuccess('')
    try {
      const res = await verifyPrescriptionMedicine(prescriptionId, index, {
        action: 'verify',
        medicine_name: editForm.medicine_name.trim(),
        extracted_strength: editForm.extracted_strength.trim() || null,
        extracted_dosage_form: editForm.extracted_dosage_form.trim() || null,
        dosage: editForm.dosage.trim(),
        frequency: editForm.frequency.trim(),
        duration: editForm.duration.trim(),
        instructions: editForm.instructions.trim(),
      })
      if (res?.medicine && onMedicineUpdated) {
        onMedicineUpdated(index, res.medicine)
      }
      setIsEditing(false)
      setEditSuccess('Medicine details updated.')
    } catch (err) {
      setEditError(
        err?.response?.data?.detail || err?.message || 'Unable to save medicine details.'
      )
    } finally {
      setSavingEdit(false)
    }
  }

  return (
    <article
      className={`overflow-hidden rounded-2xl border transition-colors ${
        item.is_unclear ? 'border-amber-300 bg-amber-50/40' : 'border-slate-200 bg-white'
      }`}
    >
      {/* Expandable Card Header */}
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-slate-50/80 sm:p-5"
      >
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 text-sm font-bold text-teal-800">
              {index + 1}
            </span>
            <h4 className="text-xl font-bold text-slate-900">
              {item.medicine_name || 'Unnamed Medicine'}
            </h4>
            <MatchBadge status={item.match_status} isUnclear={item.is_unclear} />
          </div>
          <p className="text-base text-slate-700">
            <strong>Prescribed:</strong> {item.dosage || UNAVAILABLE} • {item.frequency || UNAVAILABLE} •{' '}
            {item.duration || UNAVAILABLE}
          </p>
        </div>

        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-slate-700">
          {expanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
        </span>
      </button>

      {expanded && (
        <div className="space-y-5 border-t border-slate-200 bg-slate-50/50 p-4 sm:p-6">
          {editSuccess && <StatusBanner type="success">{editSuccess}</StatusBanner>}
          {editError && <StatusBanner type="error">{editError}</StatusBanner>}

          {/* Section A: Extracted Prescription Details + Independent Edit */}
          <section className="rounded-2xl border border-sky-200 bg-sky-50/60 p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h5 className="flex items-center gap-2 text-base font-bold text-sky-950">
                <Pill className="h-5 w-5 text-sky-700" aria-hidden="true" />
                Extracted Prescription Details (Section A)
              </h5>
              <div className="flex flex-wrap items-center gap-2">
                {prescriptionId && !isEditing && (
                  <button
                    type="button"
                    onClick={openEditor}
                    className="inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                  >
                    <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                    Edit Details
                  </button>
                )}
                {verificationStatus === 'verified' && prescriptionId && (
                  <Link
                    to={`/patient/reminders?prescriptionId=${encodeURIComponent(prescriptionId)}&medicineIndex=${index}`}
                    className="inline-flex min-h-9 items-center gap-1.5 rounded-xl bg-teal-700 px-3 text-xs font-semibold text-white hover:bg-teal-800"
                  >
                    <BellPlus className="h-3.5 w-3.5" aria-hidden="true" />
                    Create Reminder
                  </Link>
                )}
              </div>
            </div>

            {isEditing ? (
              <div className="mt-4 space-y-3 rounded-xl border border-sky-200 bg-white p-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Medicine Name</label>
                    <input
                      type="text"
                      value={editForm.medicine_name}
                      onChange={(e) => setEditForm({ ...editForm, medicine_name: e.target.value })}
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Strength</label>
                    <input
                      type="text"
                      value={editForm.extracted_strength}
                      onChange={(e) => setEditForm({ ...editForm, extracted_strength: e.target.value })}
                      placeholder="e.g., 650mg"
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Dosage Form</label>
                    <input
                      type="text"
                      value={editForm.extracted_dosage_form}
                      onChange={(e) => setEditForm({ ...editForm, extracted_dosage_form: e.target.value })}
                      placeholder="e.g., tablet"
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Prescribed Dosage</label>
                    <input
                      type="text"
                      value={editForm.dosage}
                      onChange={(e) => setEditForm({ ...editForm, dosage: e.target.value })}
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Frequency</label>
                    <input
                      type="text"
                      value={editForm.frequency}
                      onChange={(e) => setEditForm({ ...editForm, frequency: e.target.value })}
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Duration</label>
                    <input
                      type="text"
                      value={editForm.duration}
                      onChange={(e) => setEditForm({ ...editForm, duration: e.target.value })}
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-sm font-semibold text-slate-800">Special Instructions &amp; Timing</label>
                    <input
                      type="text"
                      value={editForm.instructions}
                      onChange={(e) => setEditForm({ ...editForm, instructions: e.target.value })}
                      className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-base"
                    />
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    disabled={savingEdit}
                    onClick={handleSaveEdit}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-teal-700 px-4 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    {savingEdit && <Loader2 className="h-4 w-4 animate-spin" />}
                    Save Changes
                  </button>
                  <button
                    type="button"
                    disabled={savingEdit}
                    onClick={() => setIsEditing(false)}
                    className="inline-flex min-h-10 items-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-3 grid gap-3 text-base text-slate-800 sm:grid-cols-2 lg:grid-cols-3">
                <p><strong>Medicine Name:</strong> {item.medicine_name || UNAVAILABLE}</p>
                <p><strong>Active Ingredient:</strong> {formatValue(refInfo?.active_ingredients)}</p>
                <p><strong>Strength:</strong> {item.extracted_strength || formatValue(refInfo?.strength)}</p>
                <p><strong>Dosage Form:</strong> {item.extracted_dosage_form || formatValue(refInfo?.dosage_form)}</p>
                <p><strong>Prescribed Dosage:</strong> {item.dosage || UNAVAILABLE}</p>
                <p><strong>Frequency:</strong> {item.frequency || UNAVAILABLE}</p>
                <p><strong>Timing:</strong> {prescribed.prescribed_timing || item.instructions || UNAVAILABLE}</p>
                <p><strong>Duration:</strong> {item.duration || UNAVAILABLE}</p>
                <p className="sm:col-span-2 lg:col-span-3">
                  <strong>Special Instructions:</strong> {item.instructions || UNAVAILABLE}
                </p>
              </div>
            )}

            <p className="mt-2 text-xs text-sky-900">
              Always follow your doctor&apos;s exact prescription instructions. Reference label information below does not replace your prescribed dose.
            </p>
          </section>

          {/* If Reference Info Unavailable */}
          {!refInfo ? (
            <StatusBanner type="info" title="Medicine not available in local database">
              Medicine not available in local database for <strong>{item.medicine_name}</strong>. Please confirm this medicine directly with your doctor or pharmacist.
            </StatusBanner>
          ) : (
            <>
              {hasBoxedWarning && (
                <StatusBanner type="error" title="Important Boxed Warning">
                  <p className="whitespace-pre-line">{formatValue(refInfo.boxed_warnings)}</p>
                </StatusBanner>
              )}

              {ai && (
                <section className="rounded-2xl border border-teal-200 bg-teal-50/50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h5 className="flex items-center gap-2 text-base font-bold text-teal-950">
                      <Sparkles className="h-4 w-4 text-teal-700" aria-hidden="true" />
                      Simple Medicine Explanation (Section B)
                    </h5>
                    <span className="rounded-full bg-teal-100 px-2.5 py-0.5 text-xs font-semibold text-teal-900">
                      Easy-to-Read Summary
                    </span>
                  </div>

                  {ai.verification_note && (
                    <p className="mt-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs font-medium text-amber-950">
                      {ai.verification_note}
                    </p>
                  )}

                  <div className="mt-3 space-y-3 text-sm leading-relaxed text-slate-800">
                    {ai.summary && (
                      <div>
                        <p className="font-bold text-slate-900">What This Medicine Is</p>
                        <p>{ai.summary}</p>
                      </div>
                    )}

                    <div className="grid gap-3 sm:grid-cols-2">
                      {ai.what_it_is_used_for && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <p className="font-bold text-slate-900">Why It Is Used</p>
                          <p className="mt-1">{ai.what_it_is_used_for}</p>
                        </div>
                      )}
                      {ai.active_ingredients_explained && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <p className="font-bold text-slate-900">Active Ingredients</p>
                          <p className="mt-1">{ai.active_ingredients_explained}</p>
                        </div>
                      )}
                      {ai.safety_warnings_explained && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <p className="font-bold text-slate-900">Important Precautions &amp; Warnings</p>
                          <p className="mt-1">{ai.safety_warnings_explained}</p>
                        </div>
                      )}
                      {(ai.how_typically_taken_explained || refInfo.how_typically_taken) && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <p className="font-bold text-slate-900">How It Is Typically Taken (General Label Info)</p>
                          <p className="mt-1">
                            {ai.how_typically_taken_explained || formatValue(refInfo.how_typically_taken)}
                          </p>
                        </div>
                      )}
                      {ai.storage_instructions_explained && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <p className="font-bold text-slate-900">Storage Instructions</p>
                          <p className="mt-1">{ai.storage_instructions_explained}</p>
                        </div>
                      )}
                      {ai.emergency_and_overdose_explained && (
                        <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-3">
                          <p className="font-bold text-rose-950">Emergency &amp; Overdose Warnings</p>
                          <p className="mt-1 text-rose-950">{ai.emergency_and_overdose_explained}</p>
                        </div>
                      )}
                    </div>
                  </div>
                </section>
              )}

              {/* 10 Structured Medicine Reference Fields */}
              <section className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h5 className="flex items-center gap-2 text-base font-bold text-slate-900">
                    <BookOpen className="h-4 w-4 text-slate-700" aria-hidden="true" />
                    Reference Medicine Details
                  </h5>
                  <button
                    type="button"
                    onClick={() => setShowTechnicalDetails((prev) => !prev)}
                    className="text-xs font-semibold text-teal-700 hover:underline"
                  >
                    {showTechnicalDetails ? 'Hide Full Label Details' : 'Show Full Label Details'}
                  </button>
                </div>

                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <InfoBlock label="1. Medicine Name" value={refInfo.matched_product} />
                  <InfoBlock label="2. Manufacturer" value={refInfo.manufacturer} />
                  <InfoBlock label="3. Active Ingredient" value={refInfo.active_ingredients} />
                  <InfoBlock label="4. Strength" value={refInfo.strength} />
                  <InfoBlock label="5. Dosage Form" value={refInfo.dosage_form} />
                  {refInfo.typical_dosage && (
                    <InfoBlock label="Typical Label Dosage" value={refInfo.typical_dosage} />
                  )}
                </div>

                {(showTechnicalDetails || !ai) && (
                  <div className="grid gap-3">
                    <InfoBlock label="6. What It Is Used For" value={refInfo.used_for} />
                    <InfoBlock
                      label="7. Safety Warnings & Precautions"
                      value={[
                        safety.boxed_warnings && safety.boxed_warnings !== 'Not available'
                          ? `Boxed Warning: ${safety.boxed_warnings}`
                          : null,
                        safety.warnings && safety.warnings !== 'Not available'
                          ? safety.warnings
                          : null,
                        refInfo.contraindications ? `Contraindications: ${refInfo.contraindications}` : null,
                      ]
                        .filter(Boolean)
                        .join('\n\n')}
                    />
                    <InfoBlock
                      label="8. Common Side Effects"
                      value={refInfo.side_effects || safety.side_effects}
                    />
                    <InfoBlock
                      label="9. How It Is Typically Taken (General Label Reference)"
                      value={refInfo.how_typically_taken}
                    />
                    <InfoBlock label="10. Storage and Handling" value={refInfo.storage_and_handling} />
                    <InfoBlock
                      label="11. Emergency Information"
                      value={refInfo.emergency_info}
                      highlight={Boolean(refInfo.emergency_info)}
                    />
                    {refInfo.overdose_information && (
                      <InfoBlock
                        label="12. Overdose Information"
                        value={refInfo.overdose_information}
                        highlight
                      />
                    )}
                  </div>
                )}
              </section>

              {/* View Sources Section */}
              <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                <button
                  type="button"
                  onClick={() => setShowSources((prev) => !prev)}
                  className="flex w-full items-center justify-between text-sm font-semibold text-slate-800"
                >
                  <span className="flex items-center gap-2">
                    <Package className="h-4 w-4 text-slate-600" aria-hidden="true" />
                    View Sources ({sources.length || sourceUrls.length})
                  </span>
                  {showSources ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </button>

                {showSources && (
                  <div className="mt-3 space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-700">
                    {sources.map((src, idx) => (
                      <div key={idx} className="rounded-lg bg-slate-50 p-2.5">
                        <p className="font-semibold text-slate-900">
                          {src.name}
                          {src.label_date ? ` • Label Date: ${src.label_date}` : ''}
                        </p>
                        {src.url && (
                          <a
                            href={src.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1 inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
                          >
                            Open Source Reference
                            <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}

          <p className="flex items-start gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-600">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
            <span>
              Educational information only — this does not replace medical advice or your doctor&apos;s instructions.
            </span>
          </p>
        </div>
      )}
    </article>
  )
}
