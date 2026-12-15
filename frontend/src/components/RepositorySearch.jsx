import KanoonAttribution from "./KanoonAttribution";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import api from "../api/axios";

export default function RepositorySearch({ onResults }) {
  const { t } = useTranslation();
  const label = key => t("hybrid." + key);
  const [filters, setFilters] = useState({query:"", source:"all", court:"", start:"", end:"", kind:"all"});
  const [payload, setPayload] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  function change(key, value) {
    setFilters(old => ({...old, [key]: value}));
    setPayload(null);
    setError("");
    onResults(null);
  }
  async function search(page) {
    if (busy || !filters.query.trim()) return;
    setBusy(true);
    setError("");
    try {
      const params = Object.fromEntries(Object.entries({...filters,page}).filter(([,value]) => value !== ""));
      const { data } = await api.get("/research/search", {params, timeout:120000});
      setPayload(data);
      onResults(data.results.filter(r => r.origin === "local").map(r => r.document_id));
    } catch {
      setPayload(null);
      setError("errors.searchFailed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card p-4 space-y-3">
      <form onSubmit={e => { e.preventDefault(); search(0); }}>
        <fieldset disabled={busy} className="flex flex-wrap gap-2">
          <input type="search" className="input-field" value={filters.query} required
            aria-label={t("common.search")} placeholder={t("common.search")} onChange={e => change("query",e.target.value)} />
          {["source","kind"].map(key => (
            <select key={key} className="border rounded p-2" aria-label={label(key)} value={filters[key]} onChange={e => change(key,e.target.value)}>
              {(key === "source" ? ["all","local","live"] : ["all","judgment","act","statutory_provision","unclassified"])
                .map(v => <option key={v} value={v}>{label(v === "all" ? key : v)}</option>)}
            </select>
          ))}
          {["court","start","end"].map(key =>
            <input key={key} className="min-w-0 w-36 border rounded p-2" aria-label={label(key)} placeholder={label(key)}
              type={key === "court" ? "text" : "number"} min="1000" max="9999"
              value={filters[key]} onChange={e => change(key,e.target.value)} />)}
          <button type="submit" className="btn-primary px-5">{t(busy ? "common.loading" : "common.search")}</button>
          <button type="button" onClick={() => change("query","")}>{t("common.viewAll")}</button>
        </fieldset>
      </form>
      <p className="text-xs text-slate-600">{label("scope")}</p>
      {error && <p role="alert">{t(error)}</p>}
      {payload?.results?.some(row => row.origin === "live" || row.external_id) && <KanoonAttribution />}
      {payload && <>
        {payload.warnings.map(key => <p key={key} role="status">{t("legalSearchOutput."+key)}</p>)}
        {!payload.results.length && !payload.warnings.length && <p role="status">{t("legalSearchOutput."+payload.status)}</p>}
        {payload.results.map(row => (
          <article key={row.id} className="border-t py-3">
            <span className="text-xs font-bold text-slate-600">{label(row.origin)}</span>
            <Link className="block text-navy-800 font-semibold underline" to={`/documents/${row.reader_id}/read`}>{row.title}</Link>
            <p className="text-xs">{[row.court,row.date || row.year,row.citation].filter(Boolean).join(" · ")}</p>
            <p className="line-clamp-3 text-sm">{row.matched_snippet || row.description}</p>
          </article>
        ))}
        <div className="flex items-center gap-4">
          <button className="disabled:opacity-40" disabled={busy || !payload.page} onClick={() => search(payload.page-1)}>{label("previous")}</button>
          <span>{payload.page+1}</span>
          <button className="disabled:opacity-40" disabled={busy || !payload.has_next} onClick={() => search(payload.page+1)}>{label("next")}</button>
          {payload.provider_range && <small>Indian Kanoon · {payload.provider_range}</small>}
        </div>
      </>}
    </section>
  );
}
