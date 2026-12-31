import { apiClient } from './apiClient'

export async function checkPrescriptionAiHealth() {
  const { data } = await apiClient.get('/prescription/health')
  return data
}

export async function uploadAndReadPrescription(file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await apiClient.post('/prescription/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  })
  return data
}

export async function listPrescriptions() {
  const { data } = await apiClient.get('/prescription')
  return data
}

export async function getPrescriptionById(prescriptionId) {
  const { data } = await apiClient.get(`/prescription/${prescriptionId}`)
  return data
}

export async function verifyPrescriptionMedicine(prescriptionId, medicineIndex, payload) {
  const { data } = await apiClient.patch(
    `/prescription/${prescriptionId}/medicines/${medicineIndex}/verify`,
    payload
  )
  return data
}
