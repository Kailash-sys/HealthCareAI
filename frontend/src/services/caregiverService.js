import { apiClient } from './apiClient'

export async function listCaregiverPatients() {
  const { data } = await apiClient.get('/caregiver/patients')
  return data
}

export async function requestCaregiverAccess({ patientEmail, relationship = 'Family' }) {
  const { data } = await apiClient.post('/caregiver/requests', {
    patient_email: patientEmail,
    relationship,
  })
  return data
}

export async function getCaregiverPatientOverview(patientId) {
  const { data } = await apiClient.get(`/caregiver/patients/${patientId}`)
  return data
}
