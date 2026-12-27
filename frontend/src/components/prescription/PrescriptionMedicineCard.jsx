import { useState } from 'react'
import {
  AlertOctagon,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Info,
  Package,
  Pill,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { StatusBanner } from '../common/StatusBanner'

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
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-900">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Verified Product Match
      </span>
    )
  }
  if (status === 'possible') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-950">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        Possible Match — Verify Brand/Strength
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-3 py-1 text-xs font-bold text-slate-800">
      <Info className="h-3.5 w-3.5" aria-hidden="true" />
      Unverified Match
    </span>
  )
}

function InfoBlock({ label, value, highlight = false }) {
  const display = formatValue(value)
  const isMissing = display === UNAVAILABLE
  return (
    <div
      className={`rounded-xl border p-3.5 ${
        highlight
          ? 'border-rose-200 bg-rose-50/70'
          : 'border-slate-200 bg-white'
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

export function PrescriptionMedicineCard({ item, index, defaultExpanded = false }) {
  const [expanded, setExpanded] = useState(defaultExpanded)
  const [showSources, setShowSources] = useState(false)
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false)

  const prescribed = item.prescribed_instructions || {
    medicine_name_as_written: item.medicine_name,
    prescribed_strength: item.extracted_strength,
    prescribed_dosage_form: item.extracted_dosage_form,
    prescribed_frequency: item.frequency,
    prescribed_duration: item.duration,
    instructions: item.instructions,
    is_unclear: item.is_unclear,
  }

  const refInfo = item.reference_medicine_info || null
  const ai = item.ai_explanation || null
  const warnings = item.verification_warnings || []
  const conflicts = refInfo?.source_conflicts || []
  const safety = refInfo?.safety_and_risks || {}
  const sources = refInfo?.sources || []
  const sourceUrls = refInfo?.source_urls || []

  const hasBoxedWarning =
    refInfo?.boxed_warnings &&
    formatValue(refInfo.boxed_warnings) !== UNAVAILABLE

  return (
    <article
      className={`overflow-hidden rounded-2xl border transition-colors ${
        item.is_unclear
          ? 'border-amber-300 bg-amber-50/40'
          : item.match_status === 'verified'
            ? 'border-slate-200 bg-white'
            : 'border-amber-200 bg-white'
      }`}
    >
      {/* Expandable Card Header */}
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-slate-50/80 sm:p-5"
      >
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-teal-50 text-xs font-bold text-teal-800">
              {index + 1}
            </span>
            <h4 className="text-lg font-bold text-slate-900">
              {item.medicine_name || 'Unnamed Medicine'}
            </h4>
            <MatchBadge status={item.match_status} isUnclear={item.is_unclear} />
            {item.strength_match === false && (
              <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-bold text-rose-900">
                <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                Strength Mismatch
              </span>
            )}
          </div>
          <p className="text-sm text-slate-600">
            <strong>Prescribed:</strong> {item.dosage || UNAVAILABLE} • {item.frequency || UNAVAILABLE} •{' '}
            {item.duration || UNAVAILABLE}
          </p>
        </div>

        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-slate-700">
          {expanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
        </span>
      </button>

      {expanded && (
        <div className="space-y-5 border-t border-slate-200 bg-slate-50/50 p-4 sm:p-5">
          {/* Verification & Product Match Warnings */}
          {(warnings.length > 0 || conflicts.length > 0) && (
            <StatusBanner
              type={item.is_unclear || item.strength_match === false ? 'error' : 'warning'}
              title="Verification & Product Match Notice"
            >
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
                {conflicts.map((c, i) => (
                  <li key={`c-${i}`}>
                    <strong>{c.field}:</strong> {c.details}
                  </li>
                ))}
              </ul>
            </StatusBanner>
          )}

          {/* Section A: Doctor-Prescribed Instructions (OCR) */}
          <section className="rounded-2xl border border-sky-200 bg-sky-50/60 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h5 className="flex items-center gap-2 text-base font-bold text-sky-950">
                <Pill className="h-4 w-4 text-sky-700" aria-hidden="true" />
                Doctor-Prescribed Instructions (From Your Prescription)
              </h5>
              <span className="rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-900">
                OCR Extracted
              </span>
            </div>
            <div className="mt-3 grid gap-2 text-sm text-slate-800 sm:grid-cols-2 lg:grid-cols-3">
              <p>
                <strong>Written Name:</strong> {prescribed.medicine_name_as_written || UNAVAILABLE}
              </p>
              <p>
                <strong>Dosage / Strength:</strong> {item.dosage || prescribed.prescribed_strength || UNAVAILABLE}
              </p>
              <p>
                <strong>Frequency:</strong> {item.frequency || UNAVAILABLE}
              </p>
              <p>
                <strong>Duration:</strong> {item.duration || UNAVAILABLE}
              </p>
              <p className="sm:col-span-2">
                <strong>Instructions:</strong> {item.instructions || UNAVAILABLE}
              </p>
            </div>
            <p className="mt-2 text-xs text-sky-900">
              Always follow your doctor&apos;s exact prescription instructions. Reference label information below does not replace your prescribed dose.
            </p>
          </section>

          {/* If Reference Info Unavailable */}
          {!refInfo ? (
            <StatusBanner type="info" title="Reference Medicine Information Unavailable">
              Could not confidently identify or retrieve reference medicine details for{' '}
              <strong>{item.medicine_name}</strong>. Please confirm this medicine directly with your doctor or pharmacist.
            </StatusBanner>
          ) : (
            <>
              {/* Boxed Warning if present */}
              {hasBoxedWarning && (
                <StatusBanner type="error" title="Important Boxed Warning">
                  <p className="whitespace-pre-line">{formatValue(refInfo.boxed_warnings)}</p>
                </StatusBanner>
              )}

              {/* Simple Patient-Friendly Explanation (Groq) */}
              {ai && (
                <section className="rounded-2xl border border-teal-200 bg-teal-50/50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h5 className="flex items-center gap-2 text-base font-bold text-teal-950">
                      <Sparkles className="h-4 w-4 text-teal-700" aria-hidden="true" />
                      Simple Medicine Explanation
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

                    {(ai.common_side_effects?.length > 0 || ai.serious_side_effects?.length > 0) && (
                      <div className="grid gap-3 sm:grid-cols-2">
                        {ai.common_side_effects?.length > 0 && (
                          <div className="rounded-xl border border-slate-200 bg-white p-3">
                            <p className="font-bold text-slate-900">Common Side Effects</p>
                            <ul className="mt-1 list-disc space-y-0.5 pl-4">
                              {ai.common_side_effects.map((s, idx) => (
                                <li key={idx}>{s}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {ai.serious_side_effects?.length > 0 && (
                          <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-3">
                            <p className="font-bold text-rose-950">Serious Side Effects (Seek Medical Care)</p>
                            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-rose-950">
                              {ai.serious_side_effects.map((s, idx) => (
                                <li key={idx}>{s}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    )}

                    {ai.contraindications_explained && (
                      <div className="rounded-xl border border-slate-200 bg-white p-3">
                        <p className="font-bold text-slate-900">Who Should Avoid This Medicine</p>
                        <p className="mt-1">{ai.contraindications_explained}</p>
                      </div>
                    )}

                    {ai.missing_information?.length > 0 && (
                      <p className="text-xs text-slate-600">
                        <strong>Information not available in retrieved sources:</strong>{' '}
                        {ai.missing_information.join(', ')}
                      </p>
                    )}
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

                {/* Core 5 identity fields always visible */}
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <InfoBlock label="1. Medicine Name" value={refInfo.matched_product} />
                  <InfoBlock
                    label="2. Medication Type"
                    value={refInfo.medication_type || refInfo.dosage_form}
                  />
                  <InfoBlock label="3. Active Ingredient" value={refInfo.active_ingredients} />
                  <InfoBlock label="4. Strength" value={refInfo.strength} />
                  <InfoBlock label="5. Dosage Form" value={refInfo.dosage_form} />
                  {refInfo.manufacturer && (
                    <InfoBlock
                      label="Manufacturer / Country"
                      value={`${refInfo.manufacturer}${refInfo.country ? ` (${refInfo.country})` : ''}`}
                    />
                  )}
                </div>

                {/* Remaining 5 clinical reference fields (shown when expanded or if no AI summary) */}
                {(showTechnicalDetails || !ai) && (
                  <div className="grid gap-3">
                    <InfoBlock label="6. What It Is Used For" value={refInfo.used_for} />
                    <InfoBlock
                      label="7. Safety and Risks"
                      value={[
                        safety.boxed_warnings && safety.boxed_warnings !== 'Not available'
                          ? `Boxed Warning: ${safety.boxed_warnings}`
                          : null,
                        safety.warnings && safety.warnings !== 'Not available'
                          ? `Warnings: ${safety.warnings}`
                          : null,
                        refInfo.contraindications
                          ? `Contraindications: ${refInfo.contraindications}`
                          : null,
                        refInfo.side_effects
                          ? `Side Effects: ${refInfo.side_effects}`
                          : null,
                        safety.drug_interactions && safety.drug_interactions !== 'Not available'
                          ? `Drug Interactions: ${safety.drug_interactions}`
                          : null,
                        safety.precautions && safety.precautions !== 'Not available'
                          ? `Precautions: ${safety.precautions}`
                          : null,
                      ]
                        .filter(Boolean)
                        .join('\n\n')}
                    />
                    <InfoBlock
                      label="8. How It Is Typically Taken (General Label Reference — Does Not Replace Doctor's Dose)"
                      value={refInfo.how_typically_taken}
                    />
                    <InfoBlock label="9. Storage and Handling" value={refInfo.storage_and_handling} />
                    <InfoBlock
                      label="10. Emergency Information"
                      value={refInfo.emergency_info}
                      highlight={Boolean(refInfo.emergency_info)}
                    />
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
                    {sources.length === 0 && sourceUrls.length === 0 ? (
                      <p className="italic text-slate-500">No external source URLs available.</p>
                    ) : (
                      <>
                        {sources.map((src, idx) => (
                          <div key={idx} className="rounded-lg bg-slate-50 p-2.5">
                            <p className="font-semibold text-slate-900">
                              {src.name}
                              {src.label_date ? ` • Label Date: ${src.label_date}` : ''}
                            </p>
                            {src.matched_via && (
                              <p className="text-slate-600">Matched via: {src.matched_via}</p>
                            )}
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
                        {sources.length === 0 &&
                          sourceUrls.map((url, idx) => (
                            <a
                              key={idx}
                              href={url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="block truncate font-medium text-teal-700 hover:underline"
                            >
                              {url}
                            </a>
                          ))}
                      </>
                    )}
                  </div>
                )}
              </div>
            </>
          )}

          {/* Educational Disclaimer */}
          <p className="flex items-start gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-600">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
            <span>
              Educational information only — this does not replace medical advice or your doctor&apos;s or pharmacist&apos;s instructions.
            </span>
          </p>
        </div>
      )}
    </article>
  )
}
