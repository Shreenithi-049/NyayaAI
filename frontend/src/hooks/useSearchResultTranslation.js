import { useEffect, useMemo, useRef, useState } from "react";
import { queueTextTranslation, translateResultText } from "../services/researchService";
import { resultLanguage } from "../utils/resultLanguage";

function preview(value) {
  if (value.length <= 500) return value;
  const clipped = value.slice(0, 500);
  const boundary = clipped.lastIndexOf(" ");
  return `${clipped.slice(0, boundary > 350 ? boundary : 500)}…`;
}

function planFor(item, language, titleOnly) {
  const recommendation = ["unclassified", "judgment", "order", "appeal"].includes(item.display_document_type)
    || !item.display_document_type ? item.decision_support?.recommendation : null;
  const description = item.description || item.matched_snippet;
  const candidates = titleOnly ? { title: item.title } : {
    title: item.title,
    court: item.court,
    description,
    summary: item.summary !== description ? item.summary : null,
    recommendation,
    match_reason: item.match_reason,
  };
  const metadata = [item.case_name !== item.title ? item.case_name : null, item.citation, item.case_number, item.doc_id,
    item.external_id, item.source_url, item.document_url];
  // Preserve the names on either side of a conventional case caption.
  if (item.title && /\s+(?:vs?\.?|versus)\s+/i.test(item.title)) {
    metadata.push(...item.title.replace(/\s+on\s+\d.*$/i, "").split(/\s+(?:vs?\.?|versus)\s+/i));
  }
  const protectedTerms = [...new Set(metadata
    .filter((value) => typeof value === "string" && value.trim() && value.trim().length <= 300)
    .map((value) => value.trim()))].sort();
  const fields = Object.entries(candidates)
    .filter(([, value]) => typeof value === "string" && value.trim()
      && !protectedTerms.includes(value.trim()) && resultLanguage(value) !== language)
    .map(([name, value]) => [name, name === "title" ? value.slice(0, 4000) : preview(value)]);
  if (!fields.length) return null;
  const texts = [...new Set(fields.map(([, value]) => value))];
  return { fields, texts, protectedTerms, key: JSON.stringify([language, texts, protectedTerms]) };
}

export function useSearchResultTranslation(items, language, enabled, titleOnly = false) {
  const cache = useRef(new Map());
  const wanted = useRef(new Set());
  const [outcomes, setOutcomes] = useState({});
  const [attempt, setAttempt] = useState(0);
  const plans = useMemo(() => items.map((item) => planFor(item, language, titleOnly)),
    [items, language, titleOnly]);

  useEffect(() => {
    let current = true;
    const keys = enabled ? plans.filter(Boolean).map((plan) => plan.key) : [];
    wanted.current = new Set(keys);
    setOutcomes(Object.fromEntries(keys
      .filter((key) => Array.isArray(cache.current.get(key)))
      .map((key) => [key, cache.current.get(key)])));

    async function run() {
      for (const plan of plans) {
        if (!current) break;
        if (!plan) continue;
        let entry = cache.current.get(plan.key);
        if (!entry) {
          entry = queueTextTranslation(() => wanted.current.has(plan.key)
            ? translateResultText(plan.texts, language, plan.protectedTerms)
            : null);
          cache.current.set(plan.key, entry);
        }
        try {
          const values = await entry;
          if (values) {
            cache.current.set(plan.key, values);
            if (cache.current.size > 100) {
              const oldest = [...cache.current].find(([key, value]) => Array.isArray(value) && !wanted.current.has(key));
              if (oldest) cache.current.delete(oldest[0]);
            }
            if (current) setOutcomes((previous) => ({ ...previous, [plan.key]: values }));
          } else {
            if (cache.current.get(plan.key) === entry) cache.current.delete(plan.key);
            if (current) setOutcomes((previous) => ({ ...previous, [plan.key]: false }));
          }
        } catch {
          if (cache.current.get(plan.key) === entry) cache.current.delete(plan.key);
          if (current) setOutcomes((previous) => ({ ...previous, [plan.key]: false }));
        }
      }
    }
    if (enabled) run();
    return () => {
      current = false;
      wanted.current = new Set();
    };
  }, [attempt, enabled, language, plans]);

  const rows = plans.map((plan) => {
    if (!enabled || !plan) return {};
    const values = outcomes[plan.key];
    if (values === false) return { status: "unavailable" };
    if (!values) return { status: "loading" };
    return Object.fromEntries(plan.fields.map(([key, text]) => [key, values[plan.texts.indexOf(text)]]));
  });
  return { rows, canTranslate: plans.some(Boolean), retry: () => setAttempt((value) => value + 1) };
}
