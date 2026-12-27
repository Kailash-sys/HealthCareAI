import { useEffect, useState } from 'react'
import { Bell, BellOff, Loader2, Send } from 'lucide-react'
import {
  disableBrowserPushNotifications,
  enableBrowserPushNotifications,
  getNotificationPreferences,
  sendTestPush,
  updateNotificationPreferences,
} from '../../services/notificationService'
import { getApiErrorMessage } from '../../services/apiClient'
import { StatusBanner } from '../common/StatusBanner'

export function NotificationPreferencesCard({ role = 'patient' }) {
  const [permission, setPermission] = useState(() =>
    typeof Notification !== 'undefined' ? Notification.permission : 'unsupported'
  )
  const [isSubscribed, setIsSubscribed] = useState(false)
  const [prefs, setPrefs] = useState({
    push_enabled: true,
    reminder_notifications_enabled: true,
    missed_dose_alerts_enabled: true,
    caregiver_alerts_enabled: true,
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    getNotificationPreferences()
      .then((res) => {
        if (res) setPrefs(res)
      })
      .catch(() => {})

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker
        .getRegistration('/sw-push.js')
        .then((reg) => reg?.pushManager?.getSubscription())
        .then((sub) => setIsSubscribed(Boolean(sub)))
        .catch(() => {})
    }
  }, [])

  const handleEnablePush = async () => {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await enableBrowserPushNotifications()
      setPermission(typeof Notification !== 'undefined' ? Notification.permission : 'granted')
      setIsSubscribed(true)
      setSuccess('Browser push notifications enabled on this device.')
    } catch (err) {
      setPermission(typeof Notification !== 'undefined' ? Notification.permission : 'default')
      setError(getApiErrorMessage(err, 'Unable to enable browser push notifications.'))
    } finally {
      setBusy(false)
    }
  }

  const handleDisablePush = async () => {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await disableBrowserPushNotifications()
      setIsSubscribed(false)
      setSuccess('Browser push notifications disabled for this device.')
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to disable browser push notifications.'))
    } finally {
      setBusy(false)
    }
  }

  const handleTestPush = async () => {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const res = await sendTestPush()
      if (res?.success) {
        setSuccess(res.message)
      } else {
        setError(res?.message || 'Test push could not be delivered.')
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to send test push notification.'))
    } finally {
      setBusy(false)
    }
  }

  const togglePref = async (key) => {
    const nextVal = !prefs[key]
    setPrefs((p) => ({ ...p, [key]: nextVal }))
    setError('')
    try {
      const updated = await updateNotificationPreferences({ [key]: nextVal })
      if (updated) setPrefs(updated)
    } catch (err) {
      setPrefs((p) => ({ ...p, [key]: !nextVal }))
      setError(getApiErrorMessage(err, 'Unable to update notification preference.'))
    }
  }

  const isSecureContext = typeof window !== 'undefined' ? window.isSecureContext : true

  return (
    <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Notification &amp; Push Settings</h2>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-600">
            <span>Status:</span>
            {permission === 'denied' ? (
              <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-bold text-rose-900">
                Blocked in Browser
              </span>
            ) : permission === 'granted' && isSubscribed ? (
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-900">
                Enabled
              </span>
            ) : permission === 'unsupported' ? (
              <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-bold text-slate-700">
                Unsupported
              </span>
            ) : (
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-950">
                Not Enabled ({permission})
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy || permission === 'unsupported' || permission === 'denied'}
            onClick={handleEnablePush}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Bell className="h-4 w-4" />}
            Enable Push Notifications
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleDisablePush}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <BellOff className="h-4 w-4" />
            Disable
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleTestPush}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-sky-300 bg-sky-50 px-3.5 text-sm font-semibold text-sky-900 hover:bg-sky-100"
          >
            <Send className="h-4 w-4" />
            Test Push
          </button>
        </div>
      </div>

      {!isSecureContext && (
        <StatusBanner type="warning" className="mt-4">
          Browser Push requires HTTPS (or <code>localhost</code> / <code>127.0.0.1</code> in local development).
        </StatusBanner>
      )}
      {error && <StatusBanner type="error" className="mt-4">{error}</StatusBanner>}
      {success && <StatusBanner type="success" className="mt-4">{success}</StatusBanner>}

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-sm font-medium text-slate-800">
          <span>Browser Push Delivery</span>
          <input
            type="checkbox"
            checked={Boolean(prefs.push_enabled)}
            onChange={() => togglePref('push_enabled')}
            className="h-5 w-5 accent-teal-700"
          />
        </label>

        {role === 'patient' && (
          <label className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-sm font-medium text-slate-800">
            <span>Medicine Reminder Alerts</span>
            <input
              type="checkbox"
              checked={Boolean(prefs.reminder_notifications_enabled)}
              onChange={() => togglePref('reminder_notifications_enabled')}
              className="h-5 w-5 accent-teal-700"
            />
          </label>
        )}

        <label className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-sm font-medium text-slate-800">
          <span>Missed-Dose Alerts</span>
          <input
            type="checkbox"
            checked={Boolean(prefs.missed_dose_alerts_enabled)}
            onChange={() => togglePref('missed_dose_alerts_enabled')}
            className="h-5 w-5 accent-teal-700"
          />
        </label>

        {role === 'caregiver' && (
          <label className="flex items-center justify-between rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-sm font-medium text-slate-800">
            <span>Caregiver Family Alerts</span>
            <input
              type="checkbox"
              checked={Boolean(prefs.caregiver_alerts_enabled)}
              onChange={() => togglePref('caregiver_alerts_enabled')}
              className="h-5 w-5 accent-teal-700"
            />
          </label>
        )}
      </div>
    </section>
  )
}
