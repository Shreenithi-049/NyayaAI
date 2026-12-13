import api from "../api/axios";
import { resultLanguage } from "../utils/resultLanguage";

const SEARCH_TIMEOUT_MS = 45000;
const CASE_DETAIL_TIMEOUT_MS = 30000;

export const searchCases = async (query, { originalQuery, queryLanguage } = {}) =>
  api.get("/research/search", {
    timeout: SEARCH_TIMEOUT_MS,
    params: {
      query,
      ...(originalQuery && originalQuery !== query ? { original_query: originalQuery } : {}),
      ...(queryLanguage ? { query_language: queryLanguage } : {}),
    },
  });

// Retrieval follows the query script. The display locale is handled after ranking.
export async function searchResearchCases(query, { originalQuery } = {}) {
  const queryLanguage = resultLanguage(query);
  if (queryLanguage === "en") return searchCases(query, { originalQuery, queryLanguage });
  const response = await api.post("/research/multilingual-search", {
    query, query_language: queryLanguage,
  }, { timeout: SEARCH_TIMEOUT_MS });
  return {
    ...response,
    data: {
      ...response.data,
      results: (response.data.results || []).map((item) => ({
        ...item, id: item.document_id, similarity: item.similarity_percent,
      })),
    },
  };
}

// Both search and reader use the same local inference lane.
let translationLane = Promise.resolve();

export function queueTextTranslation(run) {
  const next = translationLane.then(run);
  translationLane = next.catch(() => {});
  return next;
}

export async function translateResultText(texts, language, protectedTerms) {
  const response = await api.post("/translation", {
    texts,
    source_language: "auto",
    target_language: language,
    protected_terms: protectedTerms,
  }, { timeout: 120000 });
  const translations = response.data.translations;
  if (response.data.target_language !== language || !Array.isArray(translations)
    || translations.length !== texts.length || translations.some((value) => typeof value !== "string" || !value.trim())) {
    throw new Error("Invalid translation response");
  }
  return translations;
}

export const getCaseDetail = async (externalId, { signal } = {}) =>
  api.get(`/research/case/${externalId}`, { timeout: CASE_DETAIL_TIMEOUT_MS, signal });

export const addCaseToRepository = async (externalId) =>
  api.post(`/research/case/${externalId}/add-to-repository`);

export const getCasePdfUrl = (externalId) =>
  `http://localhost:8000/api/research/case/${externalId}/download`;
