import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLanguage } from "../context/LanguageContext";
import { getReaderDocument, downloadOriginalDocument } from "../services/documentReaderService";
import { queueTextTranslation, translateResultText } from "../services/researchService";
import { resultLanguage } from "../utils/resultLanguage";
import { documentParagraphs, translatedParagraph, translatedPrintHtml, READER_FONTS } from "../utils/documentReader";

const ROWS_PER_VIEW = 6;
const PARTS_PER_REQUEST = 3;
const MODES = ["original", "translated", "sideBySide"];
const NONE = {};

function Reader({ source, withOriginalDownload, preferTranslated }) {
  const { t } = useTranslation();
  const label = (key, values) => t(`documentReader.${key}`, values);
  const { language } = useLanguage();
  const [override, setOverride] = useState("");
  const [selectedMode, setMode] = useState(null);
  const [page, setPage] = useState(0);
  const [outputs, setOutputs] = useState({});
  const [running, setRunning] = useState(null);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState(false);
  const activeJob = useRef(null);
  const lastAutomaticView = useRef(null);
  const target = override || language;
  const mode = selectedMode || (preferTranslated && target !== "en" ? "translated" : "original");
  const rows = useMemo(() => documentParagraphs(source.text,
    [...(source.reference_terms || []), ...(source.protected_terms || [])]), [source]);
  const segments = useMemo(() => rows.flatMap((row) => row.parts), [rows]);
  const protectedValues = useMemo(() => new Set([...(source.reference_terms || []), ...(source.protected_terms || [])]), [source]);
  const visible = useMemo(() => rows.slice(page * ROWS_PER_VIEW, (page + 1) * ROWS_PER_VIEW), [page, rows]);
  const pageCount = Math.ceil(rows.length / ROWS_PER_VIEW);
  const translated = outputs[target] || NONE;
  const complete = segments.filter((part) => Object.hasOwn(translated, part.key)).length;
  const inProgress = running === target;

  useEffect(() => {
    setRunning(null);
    setError("");
    return () => { activeJob.current = null; };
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
      for (let start = 0; start < pending.length; start += PARTS_PER_REQUEST) {
        if (activeJob.current !== job) break;
        const batch = pending.slice(start, start + PARTS_PER_REQUEST);
        const texts = [...new Set(batch.map(({ value }) => value.trim()).filter((body) =>
          body && !protectedValues.has(body) && resultLanguage(body) !== target))];
        const values = texts.length ? await queueTextTranslation(() => activeJob.current === job
          ? translateResultText(texts, target, source.protected_terms || [])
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
  }, [protectedValues, source, target, translated]);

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
      source, language: target, rows, translations: translated,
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
      {source.text_kind === "excerpt" && <p className="text-sm text-gray-600">{label("excerptOnly")}</p>}
      <div className="flex flex-wrap gap-2" role="group" aria-label={label("view")}>
        {MODES.map((value) => (
          <button key={value} type="button" aria-pressed={mode === value}
            className={`rounded-lg border px-3 py-2 text-sm ${mode === value ? "border-navy-600 bg-navy-50" : "border-gray-200"}`}
            onClick={() => setView(value)}>{label(value)}</button>
        ))}
      </div>
      {withOriginalDownload && source.has_pdf && (
        <button type="button" className="btn-outline px-3 py-2 text-sm"
          disabled={downloading} onClick={downloadOriginal}>{label("downloadOriginal")}</button>
      )}
      {mode !== "original" && (
        <div className="space-y-3 rounded-xl border border-gray-200 p-3">
          <p className="font-semibold text-sm text-amber-800">{label("unofficial")}</p>
          <label className="flex flex-wrap items-center gap-2 text-sm">
            {label("language")}
            <select value={override} onChange={(event) => { stop(); setOverride(event.target.value); }} className="rounded border p-1">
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
      {error && <p className="text-sm text-red-700" role="alert">{label(error)}</p>}
      {!rows.length && <p className="text-sm text-gray-600">{label("noText")}</p>}
      {mode === "sideBySide" && visible.length > 0 && (
        <div className="hidden gap-4 text-sm font-semibold sm:grid sm:grid-cols-2">
          <span>{label("original")}</span><span>{label("translated")}</span>
        </div>
      )}
      {visible.map((row, index) => {
        const ready = row.parts.every((part) => Object.hasOwn(translated, part.key));
        return (
          <div key={row.index} className="space-y-2">
            {row.page && row.page !== visible[index - 1]?.page && <h3 className="text-sm font-semibold">{label("sourcePage", { number: row.page })}</h3>}
            <div className={mode === "sideBySide" ? "grid gap-3 sm:grid-cols-2" : ""}>
              {mode !== "translated" && <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{row.original}</p>}
              {mode !== "original" && (
                <div className="border-l border-gray-200 pl-3">
                  {ready ? <p lang={target} style={{ fontFamily: READER_FONTS[target] }}
                    className="whitespace-pre-wrap break-words text-sm leading-relaxed">{translatedParagraph(row, translated)}</p>
                    : <><p className="text-xs text-gray-500">{label("notTranslated")}</p>
                      {mode === "translated" && <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{row.original}</p>}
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

export default function MultilingualDocumentReader({ id, fallbackText, standalone = false, preferTranslated = false }) {
  const { t } = useTranslation();
  const [source, setSource] = useState(null);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    let active = true;
    getReaderDocument(id).then((result) => { if (active) setSource(result); })
      .catch(() => { if (active) setLoadFailed(true); });
    return () => { active = false; };
  }, [id]);

  if (loadFailed) return (
    <div className="space-y-2">
      <p className="text-sm text-gray-600" role="status">{t("documentReader.readerUnavailable")}</p>
      {fallbackText && <p className="whitespace-pre-wrap break-words text-sm">{fallbackText}</p>}
    </div>
  );
  if (!source) return <p role="status" className="text-sm text-gray-600">{t("common.loading")}</p>;
  return (
    <div className="space-y-4">
      {standalone && <header className="space-y-2">
        <h1 className="text-xl font-bold">{source.title}</h1>
        <p className="text-sm text-gray-600">{[source.court, source.year, source.citation].filter(Boolean).join(" · ")}</p>
        {/^https?:\/\//i.test(source.source_url || "") &&
          <a className="text-sm underline" href={source.source_url} target="_blank" rel="noreferrer">{t("documentReader.source")}</a>}
      </header>}
      <Reader key={source.id} source={source} withOriginalDownload={standalone} preferTranslated={preferTranslated} />
    </div>
  );
}
