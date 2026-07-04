import { createContext, useContext, useState } from 'react'
import en from './en'
import fr from './fr'

const translations = { en, fr }

const LanguageContext = createContext(null)

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    const stored = localStorage.getItem('afras_lang')
    return stored === 'fr' ? 'fr' : 'en'
  })

  const setLang = (newLang) => {
    localStorage.setItem('afras_lang', newLang)
    setLangState(newLang)
  }

  return (
    <LanguageContext.Provider value={{ lang, setLang }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage() {
  const ctx = useContext(LanguageContext)
  if (!ctx) throw new Error('useLanguage must be used within LanguageProvider')
  return ctx
}

export function useT() {
  const { lang } = useLanguage()
  return function t(key) {
    const keys = key.split('.')
    let value = translations[lang]
    for (const k of keys) {
      value = value?.[k]
      if (value === undefined) break
    }
    if (value === undefined) {
      // fall back to English
      let fallback = translations.en
      for (const k of keys) {
        fallback = fallback?.[k]
        if (fallback === undefined) break
      }
      return fallback ?? key
    }
    return value
  }
}
