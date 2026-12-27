/**
 * Digital Health Records Service
 * BACKEND_STATUS: partially_implemented
 * - Patient Profile (/patient/profile) and Medicine Safety Reports (/medicine/reports) are LIVE.
 * - Uploaded health documents & ABDM/ABHA consent endpoints are NOT implemented yet.
 */

export const HEALTH_RECORDS_BACKEND_STATUS = 'partially_implemented'

export const PREVIEW_DOCUMENTS = [
  {
    id: 'preview-doc-1',
    isPreviewMock: true,
    title: 'Complete Blood Count (Sample Preview)',
    category: 'Lab Report',
    uploadedAt: '2026-12-10',
  },
]

export async function uploadHealthDocument() {
  throw new Error('Health document upload endpoint is pending backend implementation. No file was saved.')
}
