import { useEffect, useState } from 'react'
import { WifiOff } from 'lucide-react'
import { useLanguage } from '../../context/LanguageContext'

export function OfflineBanner() {
  const [isOnline, setIsOnline] = useState(navigator.onLine)
  const { t } = useLanguage()

  useEffect(() => {
    const onOnline = () => setIsOnline(true)
    const onOffline = () => setIsOnline(false)
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    return () => {
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
    }
  }, [])

  if (isOnline) return null

  return (
    <div
      role="alert"
      className="flex items-center justify-center gap-2 bg-amber-600 px-4 py-2.5 text-sm font-semibold text-white"
    >
      <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{t('offlineNotice')}</span>
    </div>
  )
}
