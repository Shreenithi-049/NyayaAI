import api from "../api/axios";

export const recentResearch = () => api.get("/lawyer/recent");
export const advancedResearch = (query, filters, { originalQuery, queryLanguage } = {}) =>
  api.post("/lawyer/advanced-research", {
    query,
    filters,
    ...(originalQuery && originalQuery !== query ? { original_query: originalQuery } : {}),
    ...(queryLanguage ? { query_language: queryLanguage } : {}),
  });
export const analyzeArgument = (argument) => api.post("/lawyer/argument-research", { argument });
export const findCitations = (proposition) => api.post("/lawyer/citation-finder", { proposition });
export const getCaseBrief = (caseId) => api.get(`/lawyer/case-brief/${caseId}`);
export const findSimilarCases = (caseData) => api.post("/lawyer/case-similarity", caseData);
