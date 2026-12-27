import { apiClient } from './apiClient'

export async function extractMedicinesFromImages(files) {
  const formData = new FormData()
  files.forEach((file) => {
    formData.append('files', file)
  })
  const { data } = await apiClient.post('/medicine/extract', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  })
  return data
}

export async function runMedicineSafetyCheck({ inputMode, medicines }) {
  const { data } = await apiClient.post('/medicine/safety-check', {
    input_mode: inputMode,
    medicines,
  })
  return data
}

export async function listMedicineReports() {
  const { data } = await apiClient.get('/medicine/reports')
  return data
}

export async function getMedicineReportById(reportId) {
  const { data } = await apiClient.get(`/medicine/reports/${reportId}`)
  return data
}
