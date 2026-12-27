import { apiClient } from './apiClient'

export async function listDoctorPatients() {
  const { data } = await apiClient.get('/doctor/patients')
  return data
}

export async function requestDoctorAccess({ patientEmail }) {
  const { data } = await apiClient.post('/doctor/requests', {
    patient_email: patientEmail,
  })
  return data
}

export async function getDoctorPatientRecords(patientId) {
  const { data } = await apiClient.get(`/doctor/patients/${patientId}/records`)
  return data
}
