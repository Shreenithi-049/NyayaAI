import { createContext, useContext, useState, useEffect } from 'react';
import i18n from '../i18n/i18n';

const SUPPORTED_LANGUAGES = ['en', 'ta', 'hi'];
const STORAGE_KEY = 'nyayaai_language';
const DEFAULT_LANGUAGE = 'en';

function getSavedLanguage() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && SUPPORTED_LANGUAGES.includes(saved)) return saved;
  } catch {
    // localStorage unavailable
  }
  return DEFAULT_LANGUAGE;
}

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(getSavedLanguage);

  // Keep the document locale and i18next aligned with the persisted preference.
  useEffect(() => {
    const updateDocumentLanguage = () => {
      document.documentElement.lang = language;
      document.title = `NyayaAI | ${i18n.t('footer.legalIntelligencePlatform')}`;
    };

    if (i18n.language !== language) {
      i18n.changeLanguage(language).then(updateDocumentLanguage).catch(() => {
        i18n.changeLanguage(DEFAULT_LANGUAGE).then(() => {
          document.documentElement.lang = DEFAULT_LANGUAGE;
          document.title = `NyayaAI | ${i18n.t('footer.legalIntelligencePlatform')}`;
        });
      });
      return;
    }

    updateDocumentLanguage();
  }, [language]);

  const changeLanguage = (lang) => {
    if (!SUPPORTED_LANGUAGES.includes(lang)) return;
    i18n.changeLanguage(lang)
      .then(() => {
        setLanguage(lang);
        try {
          localStorage.setItem(STORAGE_KEY, lang);
        } catch {
          // localStorage unavailable
        }
      })
      .catch(() => {
        // i18next error — keep current language
      });
  };

  return (
    <LanguageContext.Provider value={{ language, changeLanguage, supportedLanguages: SUPPORTED_LANGUAGES }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be used within a LanguageProvider');
  return ctx;
}
