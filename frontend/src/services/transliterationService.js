import api from "../api/axios";

/**
 * POST /api/transliterate
 * @param {string} text
 * @param {"ta"|"hi"} targetLanguage
 * @returns {Promise<{original_text, transliterated_text, target_language, success}>}
 */
export const transliterateText = (text, targetLanguage) =>
  api.post("/transliterate", { text, target_language: targetLanguage });
