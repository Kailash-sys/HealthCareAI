import { apiClient } from './apiClient'

export async function sendAssistantMessage({
  message,
  language = 'en',
  conversationId = null,
  prescriptionId = null,
  history = [],
}) {
  const { data } = await apiClient.post(
    '/assistant/chat',
    {
      message,
      language,
      conversation_id: conversationId,
      prescription_id: prescriptionId,
      history,
    },
    { timeout: 60000 }
  )
  return data
}
