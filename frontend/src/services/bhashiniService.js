import { apiClient } from './apiClient'

export async function getVoiceStatus() {
  const { data } = await apiClient.get('/assistant/voice/status')
  return data
}

export async function speechToTextViaBhashini({ audioBlob, language = 'en', filename = 'recording.webm' }) {
  const formData = new FormData()
  formData.append('file', audioBlob, filename)
  formData.append('language', language)
  const { data } = await apiClient.post('/assistant/voice/asr', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 45000,
  })
  return data
}

export async function textToSpeechViaBhashini({ text, language = 'en' }) {
  const { data } = await apiClient.post(
    '/assistant/voice/tts',
    { text, language },
    { timeout: 45000 }
  )
  return data
}

export async function translateMedicalTextViaBhashini({ text, sourceLanguage, targetLanguage }) {
  const { data } = await apiClient.post(
    '/assistant/translate',
    {
      text,
      source_language: sourceLanguage,
      target_language: targetLanguage,
    },
    { timeout: 30000 }
  )
  return data
}
