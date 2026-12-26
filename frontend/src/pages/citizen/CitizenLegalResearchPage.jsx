import KanoonAttribution, { hasProviderData } from "../../components/KanoonAttribution";
import { useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useLanguage } from "../../context/LanguageContext";
import { searchResearchCases } from "../../services/researchService";
import { useSearchResultTranslation } from "../../hooks/useSearchResultTranslation";
import { SearchTranslationControls, SearchTranslationStatus, displayLegalTitle, searchDocumentType } from "../../components/SearchTranslationControls";
import TransliterationBar from "../../components/TransliterationBar";
import { Search, Scale, Building2, Calendar, Tag, AlertCircle, FileSearch, Download } from "lucide-react";

function ResultCard({ item, display, onOpen, t }) {
  const title = displayLegalTitle(item.title, display.title, t);
  const description = display.description || item.description || item.matched_snippet;
  const summary = display.summary || (item.summary !== (item.description || item.matched_snippet) ? item.summary : null);
  const docId = item.reader_id || item.doc_id || item.external_id;
  return (
    <div
      className={`card p-5 space-y-3 transition-colors ${docId ? "cursor-pointer hover:border-gold-400" : ""}`}
      onClick={event => !event.target.closest("details") && docId && onOpen(docId)}
      onKeyDown={(event) => {
        if (event.target === event.currentTarget && docId && (event.key === "Enter" || event.key === " ")) onOpen(docId);
      }}
      role={docId ? "button" : undefined}
      tabIndex={docId ? 0 : undefined}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <h2 className="font-bold text-navy-600 text-sm leading-snug">{title}</h2>
          {title !== item.title && <p className="text-xs text-gray-500 mt-1">{item.title}</p>}
          <div className="flex flex-wrap items-center gap-3 mt-2">
            {item.origin && <span className="text-xs font-semibold">{t("hybrid."+item.origin)}</span>}
            {item.court && (
              <span className="flex items-center gap-1 text-xs text-gray-500"><Building2 size={11} />{display.court || item.court}</span>
            )}
            {item.year && (
              <span className="flex items-center gap-1 text-xs text-gray-500"><Calendar size={11} />{item.year}</span>
            )}
            <span className="flex items-center gap-1 text-xs text-gray-500">
              <Tag size={12} /> {searchDocumentType(item, t)}
            </span>
            {item.citation && <span className="text-xs text-gray-500">{item.citation}</span>}
          </div>
        </div>
        <div className="w-9 h-9 bg-emerald-50 rounded-xl flex items-center justify-center shrink-0">
          <Scale size={16} className="text-emerald-600" />
        </div>
      </div>
      <SearchTranslationStatus status={display.status} t={t} />
      {description && <p className="text-sm text-gray-600 leading-relaxed line-clamp-3">{description}</p>}
      {summary && (
        <details className="text-sm text-gray-600">
          <summary className="cursor-pointer font-medium">{t("legalSearchOutput.summary")}</summary>
          <p className="mt-1 whitespace-pre-line">{summary}</p>
        </details>
      )}
      {item.matched_terms?.length > 0 && <p className="text-xs text-navy-700">
        {t("legalSearchOutput.evidence")} · {item.matched_terms.join(" · ")}
      </p>}
      {item.match_reason && <p className="text-xs text-gray-500">{display.match_reason || item.match_reason}</p>}
      {docId && (
        <button
          onClick={(event) => { event.stopPropagation(); onOpen(docId); }}
          className="btn-primary w-full py-2.5 rounded-xl text-sm"
        >
          {t("legalSearchOutput.viewDocument")} <Download size={14} />
        </button>
      )}
    </div>
  );
}

function SkeletonCard() {
  return (
    <div className="card p-5 space-y-3 animate-pulse">
      <div className="h-4 bg-gray-200 rounded w-3/4" />
      <div className="h-3 bg-gray-100 rounded w-1/2" />
      <div className="h-3 bg-gray-100 rounded w-full" />
      <div className="h-3 bg-gray-100 rounded w-5/6" />
    </div>
  );
}

export default function CitizenLegalResearchPage() {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { language } = useLanguage();
  const [query, setQuery]                         = useState("");
  const [originalQuery, setOriginalQuery]         = useState("");
  const [results, setResults]                     = useState([]);
  const [loading, setLoading]                     = useState(false);
  const [error, setError]                         = useState("");
  const [notice, setNotice] = useState("");
  const [searched, setSearched]                   = useState(false);
  const [submittedOriginal, setSubmittedOriginal] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [showOriginal, setShowOriginal] = useState(false);
  const [transliterationPending, setTransliterationPending] = useState(false);
  const { rows, canTranslate, retry } = useSearchResultTranslation(results, language, !showOriginal && !loading);
  const inputRef = useRef(null);

  const handleAccept = (converted) => {
    setOriginalQuery(query);
    setQuery(converted);
  };

  const handleQueryChange = (e) => {
    setQuery(e.target.value);
    setOriginalQuery("");
  };

  const handleSearch = async (e) => {
    e?.preventDefault();
    if (!query.trim() || loading || transliterationPending) return;
    setError("");
    setNotice("");
    setResults([]);
    setLoading(true);
    setSearched(true);
    setSubmittedOriginal(originalQuery);
    setSubmittedQuery(query.trim());
    try {
      const res = await searchResearchCases(query.trim(), { originalQuery });
      setResults(res.data.results || []);
      const status = res.data.status === "found" ? res.data.warnings?.[0] : res.data.status;
      if (status) setNotice("legalSearchOutput." + status);
    } catch (err) {
      setError(err.response?.status === 503 ? "legalSearchOutput.modelUnavailable" : "errors.searchFailed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="nyaya-hero p-7 sm:p-9">
        <div className="absolute -right-8 -top-8 w-40 h-40 rounded-full bg-white/5 pointer-events-none" />
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-2">
            <Search size={15} className="text-navy-300" />
            <span className="text-navy-300 text-xs font-semibold uppercase tracking-widest">{t("citizen.researchPage.eyebrow")}</span>
          </div>
          <h1 className="text-3xl font-normal text-white">{t("citizen.researchPage.title")}</h1>
          <p className="text-navy-200 text-sm mt-1">{t("citizen.researchPage.description")}</p>
        </div>
      </div>

      <div className="card p-4 sm:p-5 border-gold-200/60">
        <form onSubmit={handleSearch} className="flex gap-3">
          <div className="relative flex-1">
            <Search size={17} className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
            <input
              ref={inputRef}
              className="input-field pl-11 py-3 text-base"
              placeholder={t("citizen.researchPage.placeholder")}
              value={query}
              onChange={handleQueryChange}
            />
          </div>
          <button
            type="submit"
            disabled={loading || transliterationPending || !query.trim()}
            className="btn-primary px-7 py-3 rounded-xl shrink-0"
          >
            {loading ? <span className="spinner" /> : <Search size={16} />}
            {loading ? t("citizen.researchPage.searching") : t("citizen.researchPage.search")}
          </button>
        </form>
        <TransliterationBar
          key={JSON.stringify([language, query])}
          query={query}
          disabled={loading}
          onPendingChange={setTransliterationPending}
          onAccept={handleAccept}
          inputRef={inputRef}
        />
      </div>

      {!loading && searched && submittedOriginal && submittedOriginal !== submittedQuery && (
        <p className="text-xs text-gray-400 italic">
          {t("transliteration.searchedAs", { original: submittedOriginal, converted: submittedQuery })}
        </p>
      )}

      {error && (
        <div className="flex items-center gap-2.5 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
          <AlertCircle size={16} className="shrink-0" />{t(error)}
        </div>
      )}

      {results?.some(hasProviderData) && (
        <KanoonAttribution textOnly />
      )}
      {!loading && searched && results.length > 0 && (
        <p className="text-sm text-gray-500 font-medium">
          {t("citizen.researchPage.resultsFound", { count: results.length, query: submittedQuery })}
        </p>
      )}

      {loading && (
        <div className="space-y-4">{[1, 2, 3].map((i) => <SkeletonCard key={i} />)}</div>
      )}

      {!loading && results.length > 0 && (
        <div className="space-y-4">
          {canTranslate && <SearchTranslationControls showOriginal={showOriginal} setShowOriginal={setShowOriginal} t={t} />}
          {rows.some((row) => Object.keys(row).some((field) => field !== "status")) &&
            <p className="text-xs text-gray-500">{t("documentReader.unofficial")}</p>}
          {rows.some((row) => row.status === "unavailable") && (
            <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={retry}>
              {t("legalSearchOutput.retry")}
            </button>
          )}
          {results.map((item, i) => (
            <ResultCard key={item.doc_id || item.id || i} item={item} display={rows[i]} t={t} onOpen={(id) =>
              navigate(item.reader_id ? `/documents/${id}/read` : `/research/case/${id}`, { state: { fromCitizenResearch: true } })} />
          ))}
        </div>
      )}

      {!loading && notice && <p className="card p-4 text-sm" role="status">{t(notice)}</p>}
      {!loading && !notice && !error && results.length === 0 && (
        <div className="text-center py-20 card">
          <div className="w-16 h-16 bg-emerald-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
            <FileSearch size={28} className="text-emerald-400" />
          </div>
          <p className="font-semibold text-navy-600 mb-1">
            {searched ? t("citizen.researchPage.emptyTitle") : t("citizen.researchPage.initialTitle")}
          </p>
          <p className="text-sm text-gray-400 max-w-xs mx-auto">
            {searched
              ? t("citizen.researchPage.emptyDescription")
              : t("citizen.researchPage.initialDescription")}
          </p>
        </div>
      )}
    </div>
  );
}
