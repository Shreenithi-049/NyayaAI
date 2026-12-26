import { useEffect, useMemo, useRef, useState } from "react";
import { useLanguage } from "../context/LanguageContext";
import { queueTextTranslation, translateResultText } from "../services/researchService";
import { resultLanguage } from "../utils/resultLanguage";
import { splitReaderText } from "../utils/documentReader";

const IDENTIFIERS = new Set([
  "id", "title", "case", "case_title", "caseTitle", "case_name", "full_case_name",
  "court", "citation", "source_citation", "case_number", "caseNumber", "cnr",
  "judge", "judges", "bench", "party", "name", "petitioner", "petitioners", "filingNumber", "barId",
  "respondent", "respondents", "appellant", "address", "contact", "subject",
]);

function identifiers(source) {
  const terms = new Set();
  function visit(value, key) {
    if (Array.isArray(value)) {
      value.forEach((item) => visit(item, key));
    } else if (value && typeof value === "object") {
      Object.entries(value).forEach(([name, child]) => {
        if (((name === "title" || name === "case_title" || name === "case_name") && value.display_title === child) || (name === "court" && value.display_court === child)) {
          if ((name === "title" || name === "case_title" || name === "case_name") && typeof child === "string" && /\s+(?:vs?\.?|versus)\s+/i.test(child)) {
            child.replace(/\s+on\s+\d.*$/i, "").split(/\s+(?:vs?\.?|versus)\s+/i)
              .filter((part) => part && part.length <= 300).forEach((part) => terms.add(part));
          }
          return;
        }
        visit(child, name);
      });
    } else if (typeof value === "string" && IDENTIFIERS.has(key)) {
      const term = value.trim();
      if (term && term.length <= 300) terms.add(term);
      if (/(?:title|case_name)$/i.test(key)) {
        term.replace(/\s+on\s+\d.*$/i, "").split(/\s+(?:vs?\.?|versus)\s+/i)
          .filter((name) => name && name.length <= 300).forEach((name) => terms.add(name));
      }
    }
  }
  visit(source, "");
  return [...terms].sort((a, b) => b.length - a.length);
}

function mapProse(value, allowed, replace, key = "") {
  if (Array.isArray(value)) return value.map((element) => mapProse(element, allowed, replace, key));
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([name, element]) => [
      name, mapProse(element, allowed, replace, name),
    ]));
  }
  return typeof value === "string" && allowed.has(key) && !IDENTIFIERS.has(key) ? replace(value) : value;
}

function withDisplayNames(value) {
  if (Array.isArray(value)) return value.map(withDisplayNames);
  if (!value || typeof value !== "object") return value;
  const object = Object.fromEntries(Object.entries(value).map(([key, child]) => [key, withDisplayNames(child)]));
  const title = object.title || object.case_title || object.case_name;
  if (typeof title === "string" && object.display_title === undefined) object.display_title = title;
  if (typeof object.court === "string" && object.display_court === undefined) object.display_court = object.court;
  return object;
}

function planOutput(data, fields, language) {
  const allowed = new Set(fields);
  const terms = identifiers(data);
  const plans = new Map();
  const candidates = new Set();
  const protectedSet = new Set(terms);
  mapProse(data, allowed, (text) => {
    if (!/\p{L}/u.test(text) || protectedSet.has(text.trim())) return text;
    const chunks = splitReaderText(text, terms);
    plans.set(text, chunks);
    for (const chunk of chunks) {
      const body = chunk.trim();
      if (/\p{L}/u.test(body) && !protectedSet.has(body) && resultLanguage(body) !== language) candidates.add(body);
    }
    return text;
  });
  return { allowed, plans, candidates: [...candidates], pendingTexts: candidates, terms };
}

export function useLocalizedOutput(data, fields, enabled = true, target, privateReview = false) {
  const { language: locale } = useLanguage();
  const language = target || locale;
  const displayData = useMemo(() => fields.includes("display_title") ? withDisplayNames(data) : data, [data, fields]);
  const plan = useMemo(() => planOutput(displayData, fields, language), [displayData, fields, language]);
  const [showOriginal, setShowOriginal] = useState(false);
  useEffect(() => { setShowOriginal(false); }, [language]);
  const [snapshot, setSnapshot] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const cache = useRef({ source: null, locales: new Map() });
  const active = enabled && !showOriginal && plan.candidates.length > 0;

  useEffect(() => {
    if (!active) return undefined;
    const runState = { current: true };
    if (cache.current.source !== data) cache.current = { source: data, locales: new Map() };
    const currentCache = cache.current.locales.get(language) || new Map();
    cache.current.locales.set(language, currentCache);
    const publish = (failed = false) => {
      if (runState.current) setSnapshot({ plan, values: new Map(currentCache), failed });
    };

    async function run() {
      publish();
      let failed = false;
      let consecutiveFailures = 0;
      const groups = [];
      for (let index = 0; index < plan.candidates.length;) {
        const size = index === 0 && plan.allowed.has("statutory_text") ? 1 : 3;
        groups.push(plan.candidates.slice(index, index + size));
        index += size;
      }
      for (let index = 0; index < groups.length && runState.current; index += 1) {
        const group = groups[index];
        try {
          await queueTextTranslation(async () => {
            if (!runState.current) return;
            const missing = group.filter((text) => !currentCache.has(text));
            if (!missing.length) return;
            const terms = plan.terms.filter((term) => missing.some((text) => text.includes(term))).slice(0, 40);
            const results = privateReview
              ? await translateResultText(missing, language, terms, true)
              : await translateResultText(missing, language, terms);
            missing.forEach((text, position) => currentCache.set(text, results[position]));
          });
          consecutiveFailures = 0;
          publish(failed);
        } catch (error) {
          // A single rejected segment must not discard its neighbours or
          // prevent later sections from rendering. Bound retries on outages.
          if (group.length > 1 && error.response?.status === 503 && !consecutiveFailures) {
            groups.splice(index + 1, 0, ...group.map((text) => [text]));
            continue;
          }
          failed = true;
          publish(true);
          consecutiveFailures += 1;
          if (consecutiveFailures >= 3 || !error.response || error.response.status === 504) return;
        }
      }
    }

    run();
    return () => { runState.current = false; };
  }, [active, attempt, data, language, plan, privateReview]);

  const values = active && snapshot?.plan === plan ? snapshot.values : null;
  const failed = active && snapshot?.plan === plan && snapshot.failed;
  const localized = values?.size ? mapProse(displayData, plan.allowed, (text) => {
    const chunks = plan.plans.get(text);
    if (!chunks) return text;
    return chunks.map((chunk) => {
      const body = chunk.trim();
      if (!values.has(body)) return chunk;
      return chunk.slice(0, chunk.length - chunk.trimStart().length)
        + values.get(body) + chunk.slice(chunk.trimEnd().length);
    }).join("");
  }) : displayData;

  return {
    fieldStatus(text) {
      if (!active) return null;
      const pending = plan.plans.get(text)?.some((chunk) =>
        plan.pendingTexts.has(chunk.trim()) && !values?.has(chunk.trim()));
      return pending ? (failed ? "unavailable" : "loading") : null;
    },
    data: localized, canTranslate: enabled && plan.candidates.length > 0,
    showOriginal, setShowOriginal, hasTranslations: Boolean(values?.size),
    retry: () => { setSnapshot(null); setAttempt((value) => value + 1); },
    status: active && (failed ? "unavailable" : (values?.size || 0) < plan.candidates.length ? "loading" : null),
  };
}
