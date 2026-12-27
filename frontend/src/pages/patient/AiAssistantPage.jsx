import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Bot,
  ExternalLink,
  FileText,
  Loader2,
  Mic,
  Plus,
  Send,
  Square,
  Trash2,
  Volume2,
} from 'lucide-react'
import { useLanguage } from '../../context/LanguageContext'
import { getApiErrorMessage } from '../../services/apiClient'
import { sendAssistantMessage } from '../../services/aiAssistantService'
import {
  getVoiceStatus,
  speechToTextViaBhashini,
  textToSpeechViaBhashini,
} from '../../services/bhashiniService'
import { listPrescriptions } from '../../services/prescriptionService'
import { StatusBanner } from '../../components/common/StatusBanner'

const LANGUAGE_OPTIONS = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी (Hindi)' },
  { code: 'gu', label: 'ગુજરાતી (Gujarati)' },
]

const QUICK_PROMPTS = {
  en: [
    'Explain my latest prescription',
    'What are the precautions for my medicines?',
    'What is diabetes?',
  ],
  hi: [
    'मेरी नवीनतम पर्ची समझाएं',
    'मेरी दवाओं के लिए क्या सावधानियां हैं?',
    'मधुमेह (डायबिटीज) क्या है?',
  ],
  gu: [
    'મારી તાજેતરની પ્રિસ્ક્રિપ્શન સમજાવો',
    'મારી દવાઓ માટે કઈ સાવચેતી રાખવી?',
    'ડાયાબિટીસ શું છે?',
  ],
}

const WELCOME_MESSAGES = {
  en: 'Hello! Ask me about your saved prescriptions, medicines, or general health topics in simple English.',
  hi: 'नमस्ते! आप अपनी सहेजी गई पर्ची, दवाओं या सामान्य स्वास्थ्य विषयों के बारे में सरल हिंदी में पूछ सकते हैं।',
  gu: 'નમસ્તે! તમે તમારી સાચવેલી પ્રિસ્ક્રિપ્શન, દવાઓ અથવા સામાન્ય આરોગ્ય વિષયો વિશે સરળ ગુજરાતીમાં પૂછી શકો છો.',
}

export function AiAssistantPage() {
  const { language, setLanguage } = useLanguage()
  const [input, setInput] = useState('')
  const [conversationId, setConversationId] = useState(null)
  const [messages, setMessages] = useState([
    { role: 'assistant', content: WELCOME_MESSAGES[language] || WELCOME_MESSAGES.en, isWelcome: true },
  ])
  const [prescriptions, setPrescriptions] = useState([])
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Voice recording & TTS state
  const [voiceStatus, setVoiceStatus] = useState(null)
  const [isRecording, setIsRecording] = useState(false)
  const [transcribing, setTranscribing] = useState(false)
  const [playingIdx, setPlayingIdx] = useState(null)

  const mediaRecorderRef = useRef(null)
  const audioChunksRef = useRef([])
  const audioPlayerRef = useRef(null)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    listPrescriptions()
      .then((res) => setPrescriptions(res?.prescriptions || []))
      .catch(() => {})
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const handleLanguageChange = (newLang) => {
    setLanguage(newLang)
    setError('')
    setMessages((prev) => {
      if (prev.length === 1 && prev[0].isWelcome) {
        return [{ role: 'assistant', content: WELCOME_MESSAGES[newLang] || WELCOME_MESSAGES.en, isWelcome: true }]
      }
      return prev
    })
  }

  const handleNewConversation = () => {
    setConversationId(null)
    setError('')
    setMessages([
      { role: 'assistant', content: WELCOME_MESSAGES[language] || WELCOME_MESSAGES.en, isWelcome: true },
    ])
  }

  const handleClearHistory = () => {
    handleNewConversation()
    setInput('')
  }

  const submitMessage = async (textToSend) => {
    const trimmed = (textToSend || '').trim()
    if (!trimmed || loading) return

    const historyForApi = messages
      .filter((m) => !m.isWelcome && (m.role === 'user' || m.role === 'assistant'))
      .slice(-10)
      .map((m) => ({ role: m.role, content: m.content }))

    setMessages((prev) => [...prev, { role: 'user', content: trimmed }])
    setInput('')
    setError('')
    setLoading(true)

    try {
      const res = await sendAssistantMessage({
        message: trimmed,
        language,
        conversationId,
        prescriptionId: selectedPrescriptionId || null,
        history: historyForApi,
      })

      if (res.conversation_id) setConversationId(res.conversation_id)
      if (Array.isArray(res.available_prescriptions) && res.available_prescriptions.length > 0) {
        setPrescriptions(res.available_prescriptions)
      }

      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.assistant_response,
          sources: res.relevant_sources || [],
          safetyWarning: res.safety_warning || null,
        },
      ])
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to reach the AI Health Assistant. Please try again.'))
    } finally {
      setLoading(false)
    }
  }

  const handleSend = (e) => {
    e.preventDefault()
    submitMessage(input)
  }

  const startRecording = async () => {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Voice recording is not supported in this browser. Please type your question.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      audioChunksRef.current = []

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data)
        }
      }

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop())
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        if (blob.size === 0) {
          setError('No audio was captured. Please try speaking again or type your question.')
          return
        }
        setTranscribing(true)
        try {
          const asr = await speechToTextViaBhashini({
            audioBlob: blob,
            language,
            filename: 'voice.webm',
          })
          if (asr?.text) {
            setInput((prev) => (prev ? `${prev} ${asr.text}` : asr.text))
          } else {
            setError('Could not recognize speech. Please try again or type your question.')
          }
        } catch (err) {
          setError(
            getApiErrorMessage(
              err,
              'BHASHINI voice transcription is unavailable. Falling back to text input.'
            )
          )
        } finally {
          setTranscribing(false)
        }
      }

      mediaRecorderRef.current = recorder
      recorder.start()
      setIsRecording(true)
    } catch {
      setError('Microphone permission was denied or unavailable. Please type your question.')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
    }
  }

  const handlePlayAudio = async (text, idx) => {
    setError('')
    if (audioPlayerRef.current) {
      audioPlayerRef.current.pause()
      audioPlayerRef.current = null
    }
    if (playingIdx === idx) {
      setPlayingIdx(null)
      return
    }

    setPlayingIdx(idx)
    try {
      const res = await textToSpeechViaBhashini({ text, language })
      const audioSrc = `data:audio/${res.audio_format || 'wav'};base64,${res.audio_base64}`
      const audio = new Audio(audioSrc)
      audioPlayerRef.current = audio
      audio.onended = () => setPlayingIdx(null)
      audio.onerror = () => {
        setPlayingIdx(null)
        setError('Unable to play synthesized audio.')
      }
      await audio.play()
    } catch (err) {
      setPlayingIdx(null)
      setError(
        getApiErrorMessage(
          err,
          'BHASHINI voice playback is unavailable. Please read the text response above.'
        )
      )
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      {/* Header & Controls */}
      <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
              <Bot className="h-6 w-6" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">AI Health Assistant</h1>
              <p className="text-sm text-slate-600 sm:text-base">
                Ask about your prescriptions, medicines, or health topics in English, Hindi, or Gujarati.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleNewConversation}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              New Chat
            </button>
            <button
              type="button"
              onClick={handleClearHistory}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Clear
            </button>
          </div>
        </div>

        {/* Language & Prescription Context Selectors */}
        <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2">
          <div>
            <label htmlFor="assistant-lang" className="block text-xs font-bold tracking-wide text-slate-500 uppercase">
              Conversation Language
            </label>
            <select
              id="assistant-lang"
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="mt-1 min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-base font-medium text-slate-900"
            >
              {LANGUAGE_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="assistant-rx" className="block text-xs font-bold tracking-wide text-slate-500 uppercase">
              Prescription Context (Optional)
            </label>
            <select
              id="assistant-rx"
              value={selectedPrescriptionId}
              onChange={(e) => setSelectedPrescriptionId(e.target.value)}
              className="mt-1 min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-base text-slate-900"
            >
              <option value="">Auto (Latest Saved Prescription)</option>
              {prescriptions.map((rx) => (
                <option key={rx.id} value={rx.id}>
                  {rx.doctor_name ? `Dr. ${rx.doctor_name}` : rx.filename || 'Prescription'} —{' '}
                  {rx.created_at ? new Date(rx.created_at).toLocaleDateString() : 'Saved'}
                </option>
              ))}
            </select>
          </div>
        </div>

        <p className="mt-3 text-xs text-slate-500">
          Voice input &amp; spoken playback: Coming Soon. Text chat works in English, Hindi, and Gujarati.
        </p>
      </div>

      {error && <StatusBanner type="warning">{error}</StatusBanner>}

      {/* Chat Window */}
      <div className="rounded-3xl border border-slate-200 bg-white p-4 shadow-xs sm:p-6">
        {/* Quick Prompts */}
        <div className="mb-4 flex flex-wrap gap-2">
          {(QUICK_PROMPTS[language] || QUICK_PROMPTS.en).map((prompt, i) => (
            <button
              key={i}
              type="button"
              disabled={loading}
              onClick={() => submitMessage(prompt)}
              className="rounded-full border border-teal-200 bg-teal-50/70 px-3.5 py-1.5 text-xs font-semibold text-teal-900 hover:bg-teal-100 disabled:opacity-60 sm:text-sm"
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Messages */}
        <div className="max-h-[28rem] space-y-4 overflow-y-auto pr-1">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`rounded-2xl p-4 text-base leading-relaxed ${
                m.role === 'user'
                  ? 'ml-6 bg-teal-700 text-white sm:ml-14'
                  : 'mr-4 border border-slate-200 bg-slate-50 text-slate-900 sm:mr-12'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <p className="whitespace-pre-line">{m.content}</p>
                {m.role === 'assistant' && !m.isWelcome && (
                  <button
                    type="button"
                    disabled
                    aria-label="Voice playback coming soon"
                    title="Voice playback — Coming Soon"
                    className="inline-flex h-10 w-10 shrink-0 cursor-not-allowed items-center justify-center rounded-xl border border-slate-200 bg-slate-100 text-slate-400"
                  >
                    <Volume2 className="h-5 w-5" />
                  </button>
                )}
              </div>

              {m.safetyWarning && (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{m.safetyWarning}</span>
                </div>
              )}

              {m.sources?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-200 pt-2.5">
                  {m.sources.map((src, sIdx) => (
                    <span
                      key={sIdx}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700"
                    >
                      <FileText className="h-3 w-3 text-teal-700" aria-hidden="true" />
                      {src.title}
                      {src.url && (
                        <a
                          href={src.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="ml-1 text-teal-700 hover:underline"
                          aria-label={`Open ${src.title}`}
                        >
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="mr-12 flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-base text-slate-700">
              <Loader2 className="h-5 w-5 animate-spin text-teal-700" aria-hidden="true" />
              <span>Thinking and checking your medical references...</span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Recording / Transcribing Banner */}
        {(isRecording || transcribing) && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm font-semibold text-rose-900">
            <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-rose-600" />
            <span>
              {isRecording
                ? 'Recording voice... Tap the Stop button when finished.'
                : 'Transcribing your voice via BHASHINI...'}
            </span>
          </div>
        )}

        {/* Input Bar */}
        <form onSubmit={handleSend} className="mt-4 flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled
            aria-label="Voice input coming soon"
            title="Voice input — Coming Soon"
            className="inline-flex min-h-14 items-center gap-1.5 rounded-2xl border border-slate-200 bg-slate-100 px-3.5 text-xs font-semibold text-slate-500 cursor-not-allowed"
          >
            <Mic className="h-5 w-5" aria-hidden="true" />
            <span className="hidden sm:inline">Voice (Coming Soon)</span>
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type or speak your health question..."
            disabled={loading}
            className="min-h-14 flex-1 rounded-2xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none"
          />

          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex min-h-14 items-center gap-2 rounded-2xl bg-teal-700 px-6 text-base font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />}
            <span>Send</span>
          </button>
        </form>

        <p className="mt-3 text-xs text-slate-500">
          For educational support only. ArogyaSetu AI does not diagnose conditions, prescribe medicines, or replace your doctor.
        </p>
      </div>
    </div>
  )
}
