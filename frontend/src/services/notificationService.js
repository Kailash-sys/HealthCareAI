import { apiClient } from './apiClient'

function urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = window.atob(base64)
  const outputArray = new Uint8Array(rawData.length)
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i)
  }
  return outputArray
}

export async function getVapidPublicKey() {
  const { data } = await apiClient.get('/notifications/vapid-public-key')
  return data
}

export async function listNotifications({ limit = 30, unreadOnly = false } = {}) {
  const { data } = await apiClient.get('/notifications', {
    params: { limit, unread_only: unreadOnly },
  })
  return data
}

export async function markNotificationRead(notificationId) {
  const { data } = await apiClient.patch(`/notifications/${notificationId}/read`)
  return data
}

export async function markAllNotificationsRead() {
  const { data } = await apiClient.patch('/notifications/read-all')
  return data
}

export async function deleteNotification(notificationId) {
  const { data } = await apiClient.delete(`/notifications/${notificationId}`)
  return data
}

export async function getNotificationPreferences() {
  const { data } = await apiClient.get('/notifications/preferences')
  return data
}

export async function updateNotificationPreferences(payload) {
  const { data } = await apiClient.put('/notifications/preferences', payload)
  return data
}

export async function sendTestPush() {
  const { data } = await apiClient.post('/notifications/test-push')
  return data
}

export async function enableBrowserPushNotifications() {
  if (!('Notification' in window) || !('serviceWorker' in navigator) || !('PushManager' in window)) {
    throw new Error('Browser push notifications are not supported on this device/browser.')
  }

  const permission = await Notification.requestPermission()
  if (permission !== 'granted') {
    throw new Error('Notification permission was not granted.')
  }

  let publicKey = (import.meta.env.VITE_VAPID_PUBLIC_KEY || '').trim()
  if (!publicKey) {
    const vapid = await getVapidPublicKey()
    if (vapid?.configured && vapid?.public_key) {
      publicKey = vapid.public_key
    }
  }
  if (!publicKey) {
    throw new Error('VITE_VAPID_PUBLIC_KEY is not configured (and backend VAPID public key is missing).')
  }

  const registration = await navigator.serviceWorker.register('/sw-push.js')
  await navigator.serviceWorker.ready

  let subscription = await registration.pushManager.getSubscription()
  if (!subscription) {
    subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(publicKey),
    })
  }

  const json = subscription.toJSON()
  const { data } = await apiClient.post('/notifications/subscribe', {
    endpoint: json.endpoint,
    keys: {
      p256dh: json.keys.p256dh,
      auth: json.keys.auth,
    },
    user_agent: navigator.userAgent.slice(0, 250),
  })
  return data
}

export async function disableBrowserPushNotifications() {
  if (!('serviceWorker' in navigator)) return
  const registration = await navigator.serviceWorker.getRegistration('/sw-push.js')
  if (!registration) return
  const subscription = await registration.pushManager.getSubscription()
  if (!subscription) return
  const endpoint = subscription.endpoint
  await subscription.unsubscribe()
  await apiClient.post('/notifications/unsubscribe', { endpoint })
}
