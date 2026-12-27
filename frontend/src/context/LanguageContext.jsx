import { createContext, useContext, useEffect, useState } from 'react'

const STORAGE_KEY = 'hc_language'

const UI_STRINGS = {
  en: {
    appName: 'ArogyaSetu AI',
    dashboard: 'Dashboard',
    profile: 'My Profile',
    safetyChecker: 'Medicine Safety',
    prescriptionReader: 'Prescription Reader',
    reminders: 'Reminders',
    healthRecords: 'Health Records',
    aiAssistant: 'AI Assistant',
    doctorPortal: 'Doctor Portal',
    caregiverPortal: 'Caregiver Portal',
    logout: 'Sign Out',
    offlineNotice: 'You are offline. Live medical checks and records require internet access.',
    welcomeBack: 'Welcome back',
  },
  hi: {
    appName: 'आरोग्यसेतु AI',
    dashboard: 'डैशबोर्ड',
    profile: 'मेरी प्रोफ़ाइल',
    safetyChecker: 'दवा सुरक्षा जांच',
    prescriptionReader: 'पर्ची रीडर',
    reminders: 'दवा रिमाइंडर',
    healthRecords: 'स्वास्थ्य रिकॉर्ड',
    aiAssistant: 'AI सहायक',
    doctorPortal: 'डॉक्टर पोर्टल',
    caregiverPortal: 'देखभालकर्ता पोर्टल',
    logout: 'लॉग आउट',
    offlineNotice: 'आप ऑफ़लाइन हैं। लाइव जांच और रिकॉर्ड के लिए इंटरनेट आवश्यक है।',
    welcomeBack: 'वापसी पर स्वागत है',
  },
  gu: {
    appName: 'આરોગ્યસેતુ AI',
    dashboard: 'ડેશબોર્ડ',
    profile: 'મારી પ્રોફાઇલ',
    safetyChecker: 'દવા સુરક્ષા તપાસ',
    prescriptionReader: 'પ્રિસ્ક્રિપ્શન રીડર',
    reminders: 'દવા રિમાઇન્ડર',
    healthRecords: 'આરોગ્ય રેકોર્ડ્સ',
    aiAssistant: 'AI સહાયક',
    doctorPortal: 'ડૉક્ટર પોર્ટલ',
    caregiverPortal: 'સંભાળ રાખનાર પોર્ટલ',
    logout: 'લૉગ આઉટ',
    offlineNotice: 'તમે ઓફલાઇન છો. લાઇવ તપાસ અને રેકોર્ડ માટે ઇન્ટરનેટ જરૂરી છે.',
    welcomeBack: 'પાછા આવવા બદલ સ્વાગત છે',
  },
}

const LanguageContext = createContext(null)

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => {
    const saved = localStorage.getItem(STORAGE_KEY)
    return ['en', 'hi', 'gu'].includes(saved) ? saved : 'en'
  })

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, language)
  }, [language])

  const t = (key) => UI_STRINGS[language]?.[key] || UI_STRINGS.en[key] || key

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage() {
  const ctx = useContext(LanguageContext)
  if (!ctx) throw new Error('useLanguage must be used within LanguageProvider')
  return ctx
}
