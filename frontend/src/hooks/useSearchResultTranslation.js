import { useEffect, useMemo, useRef, useState } from "react";
import { queueTextTranslation, translateResultText } from "../services/researchService";
import { resultLanguage } from "../utils/resultLanguage";
import { splitReaderText } from "../utils/documentReader";

function planFor(item, language, titleOnly) {
  const recommendation = ["unclassified", "judgment", "order", "appeal"].includes(item.display_document_type)
    || !item.display_document_type ? item.decision_support?.recommendation : null;
  const description = item.description || item.matched_snippet;
  const candidates = titleOnly ? { title: item.title, court: item.court } : {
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
    .map((value) => value.trim()))].sort().slice(0, 40);
  const fields = Object.entries(candidates)
    .filter(([, value]) => typeof value === "string" && value.trim())
    .map(([name, value]) => [name, splitReaderText(value, protectedTerms)]);
  const texts = [...new Set(fields.flatMap(([, parts]) => parts.map((part) => part.trim()))
    .filter((text) => /\p{L}/u.test(text) && !protectedTerms.includes(text) && resultLanguage(text) !== language))];
  if (!texts.length) return null;
  return { fields, texts, protectedTerms, transient: item.origin === "live", key: JSON.stringify([language, fields, protectedTerms]) };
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

    async function translatePlan(plan) {
      const values = [];
      for (let i = 0; i < plan.texts.length; i += 3) {
        const batch = await queueTextTranslation(() => wanted.current.has(plan.key)
          ? translateResultText(plan.texts.slice(i, i + 3), language, plan.protectedTerms, ...(plan.transient ? [true] : []))
          : null);
        if (!batch) return null;
        values.push(...batch);
        if (current && values.length < plan.texts.length) {
          const partial = values.slice();
          setOutcomes((previous) => ({ ...previous, [plan.key]: partial }));
        }
      }
      return values;
    }

    async function run() {
      for (const plan of plans) {
        if (!current) break;
        if (!plan) continue;
        let entry = cache.current.get(plan.key);
        if (!entry) {
          entry = translatePlan(plan);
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
    const translated = new Map(values.map((value, index) => [plan.texts[index], value]));
    const row = Object.fromEntries(plan.fields.map(([key, parts]) => [key, parts.map((part) =>
      translated.has(part.trim()) ? part.replace(part.trim(), () => translated.get(part.trim())) : part
    ).join("")]));
    if (values.length < plan.texts.length) row.status = "loading";
    return row;
  });
  return { rows, canTranslate: plans.some(Boolean), retry: () => setAttempt((value) => value + 1) };
}
