import api from "../api/axios";

/**
 * POST /api/transliterate
 * @param {string} text
 * @param {"ta"|"hi"} targetLanguage
 * @returns {Promise<{original_text, transliterated_text, target_language, success}>}
 */
export const transliterateText = (text, targetLanguage, { signal } = {}) =>
  api.post("/transliterate", { text, target_language: targetLanguage }, { signal, timeout: 15000 });
