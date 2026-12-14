import { useState } from "react";
import { useTranslation } from "react-i18next";
import api from "../api/axios";

export default function RepositorySearch({ onResults }) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  function reset() {
    setQuery("");
    setNotice("");
    onResults(null);
  }

  async function search(event) {
    event.preventDefault();
    if (!query.trim()) return reset();
    setBusy(true);
    setNotice("");
    onResults([]);
    try {
      const { data } = await api.post("/research/multilingual-search",
        { query: query.trim(), top_k: 50 }, { timeout: 90000 });
      onResults(data.results.map(row => row.document_id));
      if (!data.results.length) setNotice(data.status || "insufficient");
    } catch {
      setNotice("modelUnavailable");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="flex flex-wrap gap-2 mb-4" onSubmit={search}>
      <input type="search" className="flex-1 rounded border p-2" value={query}
        disabled={busy} aria-label={t("common.search")} placeholder={t("common.search")}
        onChange={event => setQuery(event.target.value)} />
      <button disabled={busy} className="rounded bg-slate-800 text-white px-4">
        {t(busy ? "common.loading" : "common.search")}
      </button>
      <button disabled={busy} type="button" onClick={reset}>{t("common.viewAll")}</button>
      {notice && <p role="status" className="w-full">{t("legalSearchOutput." + notice)}</p>}
    </form>
  );
}
