import { apiClient } from './apiClient'

export async function listReminders({ patientId = null, status = null } = {}) {
  const params = {}
  if (patientId) params.patient_id = patientId
  if (status) params.status = status
  const { data } = await apiClient.get('/reminders', { params })
  return data
}

export async function createReminder(payload) {
  const { data } = await apiClient.post('/reminders', payload)
  return data
}

export async function updateReminder(reminderId, payload) {
  const { data } = await apiClient.put(`/reminders/${reminderId}`, payload)
  return data
}

export async function pauseReminder(reminderId) {
  const { data } = await apiClient.patch(`/reminders/${reminderId}/pause`)
  return data
}

export async function resumeReminder(reminderId) {
  const { data } = await apiClient.patch(`/reminders/${reminderId}/resume`)
  return data
}

export async function deleteReminder(reminderId) {
  const { data } = await apiClient.delete(`/reminders/${reminderId}`)
  return data
}

export async function getTodaysSchedule({ patientId = null } = {}) {
  const params = patientId ? { patient_id: patientId } : {}
  const { data } = await apiClient.get('/reminders/schedule/today', { params })
  return data
}

export async function getUpcomingSchedule({ patientId = null, days = 7 } = {}) {
  const params = { days }
  if (patientId) params.patient_id = patientId
  const { data } = await apiClient.get('/reminders/schedule/upcoming', { params })
  return data
}

export async function recordDoseStatus(reminderId, { scheduledAt, status, notes = null }) {
  const { data } = await apiClient.post(`/reminders/${reminderId}/doses`, {
    scheduled_at: scheduledAt,
    status,
    notes: notes || null,
  })
  return data
}

export async function getDoseHistory({ patientId = null, reminderId = null, limit = 50 } = {}) {
  const params = { limit }
  if (patientId) params.patient_id = patientId
  if (reminderId) params.reminder_id = reminderId
  const { data } = await apiClient.get('/reminders/doses/history', { params })
  return data
}

export async function getPrescriptionReminderCandidates(prescriptionId, { patientId = null } = {}) {
  const params = patientId ? { patient_id: patientId } : {}
  const { data } = await apiClient.get(`/reminders/from-prescription/${prescriptionId}`, { params })
  return data
}
