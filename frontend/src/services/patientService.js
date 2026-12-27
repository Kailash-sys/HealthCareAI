import { apiClient } from './apiClient'

export async function getPatientProfile() {
  const { data } = await apiClient.get('/patient/profile')
  return data
}

export async function createPatientProfile(payload) {
  const { data } = await apiClient.post('/patient/profile', payload)
  return data
}

export async function updatePatientProfile(payload) {
  const { data } = await apiClient.put('/patient/profile', payload)
  return data
}

export async function listEmergencyContacts() {
  const { data } = await apiClient.get('/patient/emergency-contacts')
  return data
}

export async function createEmergencyContact(payload) {
  const { data } = await apiClient.post('/patient/emergency-contacts', payload)
  return data
}

export async function deleteEmergencyContact(contactId) {
  const { data } = await apiClient.delete(`/patient/emergency-contacts/${contactId}`)
  return data
}

export async function listMyCaregivers() {
  const { data } = await apiClient.get('/patient/caregivers')
  return data
}

export async function grantCaregiverConsent({ caregiverEmail, relationship }) {
  const { data } = await apiClient.post('/patient/caregivers/consent', {
    caregiver_email: caregiverEmail,
    relationship,
  })
  return data
}

export async function updateCaregiverConsent(relationshipId, status) {
  const { data } = await apiClient.patch(`/patient/caregivers/${relationshipId}`, { status })
  return data
}

export async function listMyDoctors() {
  const { data } = await apiClient.get('/patient/doctors')
  return data
}

export async function grantDoctorConsent({ doctorEmail }) {
  const { data } = await apiClient.post('/patient/doctors/consent', {
    doctor_email: doctorEmail,
  })
  return data
}

export async function updateDoctorConsent(relationshipId, status) {
  const { data } = await apiClient.patch(`/patient/doctors/${relationshipId}`, { status })
  return data
}
