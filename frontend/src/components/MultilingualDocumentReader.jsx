import KanoonAttribution from "./KanoonAttribution";
import OpenCourtSource from "./OpenCourtSource";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLanguage } from "../context/LanguageContext";
import DocumentIntelligence from "./DocumentIntelligence";
import { getReaderDocument, downloadOriginalDocument } from "../services/documentReaderService";
import { queueTextTranslation, translateResultText } from "../services/researchService";
import { resultLanguage } from "../utils/resultLanguage";
import { useLocalizedOutput } from "../hooks/useLocalizedOutput";
import { displayLegalTitle, SearchTranslationStatus } from "./SearchTranslationControls";
import { documentParagraphs, translatedParagraph, translatedPrintHtml, READER_FONTS } from "../utils/documentReader";

const ROWS_PER_VIEW = 6;
const PARTS_PER_REQUEST = 3;
const MODES = ["original", "translated", "sideBySide"];
const NONE = {};
const HEADER_FIELDS = ["display_title", "display_court"];

function Reader({ source, attributed, textAttribution, examine, withOriginalDownload, preferTranslated }) {
  const { t } = useTranslation();
  const label = (key, values) => t(`documentReader.${key}`, values);
  const { language } = useLanguage();
  const [override, setOverride] = useState("");
  const [selectedMode, setMode] = useState(null);
  const [find, setFind] = useState("");
  const [page, setPage] = useState(0);
  const [outputs, setOutputs] = useState({});
  const [running, setRunning] = useState(null);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState(false);
  const activeJob = useRef(null);
  const lastAutomaticView = useRef(null);
  const target = override || language;
  const protectedTerms = useMemo(() => {
    // Older reader responses include the entire display title and court.
    // Keep party names and identifiers without freezing the heading.
    const terms = (source.protected_terms || []).filter((term) => term !== source.title && term !== source.court);
    const parties = source.title?.replace(/\s+on\s+\d.*$/i, "").split(/\s+(?:vs?\.?|versus)\s+/i);
    if (parties?.length > 1) terms.push(...parties.filter((name) => name && name.length <= 300 && source.text.includes(name)));
    return [...new Set(terms)].slice(0, 40);
  }, [source]);
  const needsTranslation = useMemo(() => source.text.split(/\r?\n/).some((line) =>
    /\p{L}/u.test(line) && resultLanguage(line) !== target), [source.text, target]);
  const mode = selectedMode || (preferTranslated && needsTranslation ? "translated" : "original");
  const metadata = useMemo(() => ({ title: source.title, court: source.court, citation: source.citation }), [source]);
  const header = useLocalizedOutput(metadata, HEADER_FIELDS, withOriginalDownload && preferTranslated && mode !== "original", target, !!source.generated_pdf);
  const rows = useMemo(() => documentParagraphs(source.text,
    [...(source.reference_terms || []), ...protectedTerms]), [source, protectedTerms]);
  const segments = useMemo(() => rows.flatMap((row) => row.parts), [rows]);
  const protectedValues = useMemo(() => new Set([...(source.reference_terms || []), ...protectedTerms]), [source, protectedTerms]);
  const visible = useMemo(() => rows.slice(page * ROWS_PER_VIEW, (page + 1) * ROWS_PER_VIEW), [page, rows]);
  const pageCount = Math.ceil(rows.length / ROWS_PER_VIEW);
  const matches = useMemo(() => {
    const needle = find.trim().toLocaleLowerCase();
    if (!needle) return [];
    return [...new Set(rows.filter(row => row.original.toLocaleLowerCase().includes(needle))
      .map(row => Math.floor(row.index / ROWS_PER_VIEW)))];
  }, [find, rows]);
  const translated = outputs[target] || NONE;
  const firstTitle = rows[0]?.original === source.title ? translated[rows[0]?.parts[0]?.key] : null;
  const displayTitle = displayLegalTitle(source.title,
    mode === "original" ? source.title : firstTitle || header.data.display_title, t);
  const complete = segments.filter((part) => Object.hasOwn(translated, part.key)).length;
  const inProgress = running === target;

  useEffect(() => {
    setRunning(null);
    setError("");
    return () => {
      activeJob.current = null;
      lastAutomaticView.current = null;
    };
  }, [target]);

  function stop() {
    activeJob.current = null;
    setRunning(null);
  }

  function setView(next) {
    if (next === "original") stop();
    setMode(next);
  }

  const translate = useCallback(async (parts) => {
    if (activeJob.current) return;
    const job = { target };
    activeJob.current = job;
    setRunning(target);
    setError("");
    try {
      const pending = parts.filter((part) => !Object.hasOwn(translated, part.key));
      for (let start = 0; start < pending.length;) {
        if (activeJob.current !== job) break;
        const size = pending[start].value.trim() === source.title ? 1 : PARTS_PER_REQUEST;
        const batch = pending.slice(start, start + size);
        start += size;
        const texts = [...new Set(batch.map(({ value }) => value.trim()).filter((body) =>
          body && !protectedValues.has(body) && resultLanguage(body) !== target))];
        const values = texts.length ? await queueTextTranslation(() => activeJob.current === job
          ? (source.generated_pdf ? translateResultText(texts, target, protectedTerms, true) : translateResultText(texts, target, protectedTerms))
          : null) : [];
        if (activeJob.current !== job || !values) break;
        const byText = new Map(texts.map((text, index) => [text, values[index]]));
        const completed = Object.fromEntries(batch.map((part) => {
          const localized = byText.get(part.value.trim());
          if (localized === undefined) return [part.key, part.value];
          return [part.key, part.value.slice(0, part.value.length - part.value.trimStart().length)
            + localized + part.value.slice(part.value.trimEnd().length)];
        }));
        setOutputs((previous) => ({
          ...previous,
          [target]: { ...previous[target], ...completed },
        }));
      }
    } catch {
      if (activeJob.current === job) setError("translationFailed");
    } finally {
      if (activeJob.current === job) {
        activeJob.current = null;
        setRunning(null);
      }
    }
  }, [protectedTerms, protectedValues, source, target, translated]);

  useEffect(() => {
    if (mode === "original") {
      activeJob.current = null;
      lastAutomaticView.current = null;
      setRunning(null);
      return;
    }
    const key = `${target}:${page}`;
    if (!preferTranslated || activeJob.current || lastAutomaticView.current === key) return;
    lastAutomaticView.current = key;
    translate(visible.flatMap((row) => row.parts));
  }, [mode, page, preferTranslated, running, target, translate, visible]);

  async function printTranslation() {
    const popup = window.open("", "_blank");
    if (!popup) {
      setError("printBlocked");
      return;
    }
    popup.opener = null;
    popup.document.open();
    popup.document.write(translatedPrintHtml({
      source: { ...source, title: displayTitle, court: header.data.display_court }, language: target, rows, translations: translated,
      notice: label("unofficial", { lng: target }),
      pageLabel: (number) => label("sourcePage", { number, lng: target }),
    }));
    popup.document.close();
    await popup.document.fonts?.ready;
    if (!popup.closed) popup.print();
  }

  async function downloadOriginal() {
    setDownloading(true);
    setError("");
    try {
      await downloadOriginalDocument(source.id, source.title);
    } catch {
      setError("downloadFailed");
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="space-y-4">
      {!attributed && source.provider === "indian_kanoon" && <KanoonAttribution textOnly={textAttribution} />}
      {withOriginalDownload && <header className="space-y-2">
        <h1 className="text-xl font-bold" title={source.title}>{displayTitle}</h1>
        <p className="text-sm text-gray-600">{[header.data.display_court, source.date || source.year, source.case_number, source.citation].filter(Boolean).join(" · ")}</p>
        <SearchTranslationStatus status={header.status} t={t} />
        {header.status === "unavailable" && <button type="button" onClick={header.retry}>{t("legalSearchOutput.retry")}</button>}
        <OpenCourtSource doc={{ document_url: source.source_url }} />
        {source.judges && <p className="text-sm text-gray-600">{source.judges}</p>}
      </header>}
      {source.text_kind === "document" && source.text.trim().length >= 10 &&
        <DocumentIntelligence autoOpen={examine} key={target} id={source.id} language={target}
          transient={source.generated_pdf || source.text.length > 750000} />}
      {!source.text.trim() && <p role="status">{label("readerUnavailable")}</p>}
      {!!source.text.trim() && source.text_kind === "excerpt" && <p className="text-sm text-gray-600">{label("excerptOnly")}</p>}
      <div className="flex flex-wrap gap-2" role="group" aria-label={label("view")}>
        {MODES.map((value) => (
          <button key={value} type="button" aria-pressed={mode === value}
            className={`rounded-lg border px-3 py-2 text-sm ${mode === value ? "border-navy-600 bg-navy-50" : "border-gray-200"}`}
            onClick={() => setView(value)}>{label(value)}</button>
        ))}
      </div>
      {withOriginalDownload && source.has_pdf && (
        <button type="button" className="btn-outline px-3 py-2 text-sm"
          disabled={downloading} onClick={downloadOriginal}>{label(source.generated_pdf ? "downloadGenerated" : "downloadOriginal")}</button>
      )}
      {mode !== "original" && (
        <div className="space-y-3 rounded-xl border border-gray-200 p-3">
          <p className="font-semibold text-sm text-amber-800">{label("unofficial")}</p>
          <label className="flex flex-wrap items-center gap-2 text-sm">
            {label("language")}
            <select value={override} onChange={(event) => {
              const next = event.target.value;
              if ((next || language) !== target) stop();
              setOverride(next);
            }} className="rounded border p-1">
              <option value="">{label("siteLanguage")}</option>
              <option value="en" lang="en">English</option>
              <option value="ta" lang="ta">தமிழ்</option>
              <option value="hi" lang="hi">हिन्दी</option>
            </select>
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-primary px-3 py-2 text-sm" disabled={inProgress || !segments.length}
              onClick={() => translate(visible.flatMap((row) => row.parts))}>{label("translateVisible")}</button>
            <button type="button" className="btn-outline px-3 py-2 text-sm" disabled={inProgress || complete === segments.length}
              onClick={() => translate(segments)}>{label("translateAll")}</button>
            {inProgress && <button type="button" className="btn-outline px-3 py-2 text-sm" onClick={stop}>{label("stop")}</button>}
            <button type="button" className="btn-outline px-3 py-2 text-sm" disabled={!segments.length || complete !== segments.length}
              onClick={printTranslation}>{label("savePdf")}</button>
          </div>
          {segments.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-gray-600">
              <progress value={complete} max={segments.length} aria-label={label("progress", { complete, total: segments.length })} />
              <span role="status">{label("progress", { complete, total: segments.length })}</span>
            </div>
          )}
        </div>
      )}
      {error && (mode !== "original" || error === "downloadFailed") &&
        <p className="text-sm text-red-700" role="alert">{label(error)}</p>}
      {error === "translationFailed" && mode !== "original" && (
        <button type="button" className="btn-outline text-sm" onClick={() => translate(visible.flatMap((row) => row.parts))}>
          {t("legalSearchOutput.retry")}
        </button>
      )}
      {!rows.length && <p className="text-sm text-gray-600">{label("noText")}</p>}
      {mode === "sideBySide" && visible.length > 0 && (
        <div className="hidden gap-4 text-sm font-semibold sm:grid sm:grid-cols-2">
          <span>{label("original")}</span><span>{label("translated")}</span>
        </div>
      )}
      {rows.length > 0 && <div className="flex flex-wrap gap-2 items-center text-sm">
        {pageCount > 1 && <label>{label("jump")} <input className="border rounded p-1 w-24" type="number"
          min={1} max={pageCount} key={page} defaultValue={page + 1}
          onKeyDown={event => { if (event.key === "Enter") event.currentTarget.blur(); }}
          onBlur={event => {
            const number = event.target.valueAsNumber;
            if (Number.isInteger(number) && number >= 1 && number <= pageCount) setPage(number - 1);
            else event.target.value = page + 1;
          }} /> / {pageCount}</label>}
        <input type="search" className="border p-1 rounded" placeholder={label("findText")} aria-label={label("findText")}
          value={find} onChange={event => setFind(event.target.value)} />
        {find.trim() && <button className="underline" disabled={!matches.length}
          onClick={() => setPage(matches.find(n => n > page) ?? matches[0])}>{label("next")} ({matches.length})</button>}
      </div>}
      {visible.map((row, index) => {
        const ready = row.parts.every((part) => Object.hasOwn(translated, part.key));
        const partial = row.parts.some((part) => Object.hasOwn(translated, part.key));
        return (
          <div key={row.index} className={find.trim() && row.original.toLocaleLowerCase().includes(find.trim().toLocaleLowerCase()) ? "space-y-2 bg-amber-50" : "space-y-2"}>
            {row.page && row.page !== visible[index - 1]?.page && <h3 className="text-sm font-semibold">{label("sourcePage", { number: row.page })}</h3>}
            <div className={mode === "sideBySide" ? "grid gap-3 sm:grid-cols-2" : ""}>
              {mode !== "translated" && <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{row.original}</p>}
              {mode !== "original" && (
                <div className="border-l border-gray-200 pl-3">
                  {ready ? <p lang={target} style={{ fontFamily: READER_FONTS[target] }}
                    className="whitespace-pre-wrap break-words text-sm leading-relaxed">{row.original === source.title
                      ? displayLegalTitle(source.title, translatedParagraph(row, translated), t)
                      : translatedParagraph(row, translated)}</p>
                    : <><p className="text-xs text-gray-500">{inProgress ? t("legalSearchOutput.loading") : label("notTranslated")}</p>
                      {(mode === "translated" || partial) && <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                        {translatedParagraph(row, translated)}
                      </p>}
                    </>}
                </div>
              )}
            </div>
          </div>
        );
      })}
      {pageCount > 1 && (
        <div className="flex items-center justify-between gap-2 text-sm">
          <button type="button" className="btn-outline px-3 py-2" disabled={!page} onClick={() => setPage(page - 1)}>{label("previous")}</button>
          <span>{label("position", { current: page + 1, total: pageCount })}</span>
          <button type="button" className="btn-outline px-3 py-2" disabled={page + 1 >= pageCount} onClick={() => setPage(page + 1)}>{label("next")}</button>
        </div>
      )}
    </div>
  );
}

export default function MultilingualDocumentReader({ id, attributed = false, textAttribution, fallbackText, examine = false, standalone = false, preferTranslated = false }) {
  const { t } = useTranslation();
  const [source, setSource] = useState(null);
  const [attempt, retry] = useState(0);
  const [loadFailed, setLoadFailed] = useState("");
  const again = <button className="btn-outline px-3 py-1" onClick={() => retry(n => n + 1)}>{t("citizen.questionPage.chatRetry")}</button>;

  useEffect(() => {
    let active = true;
    setSource(null);
    setLoadFailed("");
    getReaderDocument(id).then((result) => { if (active) setSource(result); })
      .catch(error => {
        const reason = error.response?.data?.detail || error.response?.data?.message;
        if (active) setLoadFailed(["budgetReached", "liveDisabled", "sourceUnavailable"].includes(reason)
          ? "legalSearchOutput." + reason : "documentReader.readerUnavailable");
      });
    return () => { active = false; };
  }, [id, attempt]);

  if (loadFailed) return (
    <div className="space-y-2">
      <p className="text-sm text-gray-600" role="status">{t(loadFailed)}</p>{again}
      {fallbackText && <p className="whitespace-pre-wrap break-words text-sm">{fallbackText}</p>}
    </div>
  );
  if (!source) return <p role="status" className="text-sm text-gray-600">{t("common.loading")}</p>;
  return (
    <div className="space-y-4">
      {source.warning && <div role="alert" className="text-sm text-amber-800">
        {t("legalSearchOutput." + source.warning)} {again}
      </div>}
      <Reader attributed={attributed} textAttribution={textAttribution} examine={examine} key={source.id} source={source} withOriginalDownload={standalone} preferTranslated={preferTranslated} />
    </div>
  );
}
