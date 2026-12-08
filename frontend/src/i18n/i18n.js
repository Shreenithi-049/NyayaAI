import i18n from 'i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import { initReactI18next } from 'react-i18next';

import en from './translations/en.json';
import ta from './translations/ta.json';
import hi from './translations/hi.json';

i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: {
      en: { translation: en },
      ta: { translation: ta },
      hi: { translation: hi },
    },
    fallbackLng: 'en',
    supportedLngs: ['en', 'ta', 'hi'],
    load: 'languageOnly',
    detection: {
      order: ['localStorage'],
      lookupLocalStorage: 'nyayaai_language',
      caches: [],
    },
    interpolation: {
      escapeValue: false,
    },
  });

export default i18n;