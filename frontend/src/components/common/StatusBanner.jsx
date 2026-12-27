import { AlertCircle, CheckCircle2, Info, AlertTriangle } from 'lucide-react'

const STYLES = {
  info: 'bg-sky-50 border-sky-200 text-sky-900',
  success: 'bg-emerald-50 border-emerald-200 text-emerald-900',
  warning: 'bg-amber-50 border-amber-300 text-amber-950',
  error: 'bg-rose-50 border-rose-300 text-rose-950',
}

const ICONS = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: AlertCircle,
}

export function StatusBanner({ type = 'info', title, children, className = '' }) {
  const Icon = ICONS[type] || Info
  return (
    <div
      role={type === 'error' ? 'alert' : 'status'}
      className={`flex items-start gap-3 rounded-2xl border p-4 text-base ${STYLES[type] || STYLES.info} ${className}`}
    >
      <Icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold">{title}</p>}
        <div className="text-sm leading-relaxed sm:text-base">{children}</div>
      </div>
    </div>
  )
}

export function MockPreviewBadge({ label = 'Preview Only — Backend Pending' }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900">
      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
      {label}
    </span>
  )
}
