import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import api from "../api/axios";

export default function RepositoryStats() {
  const { t, i18n } = useTranslation();
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(false);
  const [revision, refresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api.get("/documents/stats", { signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setStats(data.data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [revision]);

  const label = key => t("repoStats." + key);
  const locale = i18n.resolvedLanguage || "en";
  const number = n => n == null ? label("unknown") : n.toLocaleString(locale);
  const date = value => value ? new Date(value).toLocaleString(locale, {
    timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short"
  }) + " IST" : label("unknown");

  return (
    <details className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-700">
      <summary className="cursor-pointer font-semibold text-navy-900">
        {label("title")}
        {stats && <span className="ml-3 font-normal">{label("indexed")} · {number(stats.indexed)} / {number(stats.acquired)}</span>}
      </summary>
      <div className="mt-4 flex items-center justify-between gap-3">
        <span role="status">{error ? label("error") : stats ? label("scope") : label("loading")}</span>
        <button type="button" className="rounded-lg border px-3 py-2" disabled={!stats && !error}
          onClick={() => { setStats(null); setError(false); refresh(n => n + 1); }}>{label("refresh")}</button>
      </div>
      {stats && <>
        <dl className="my-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          {["acquired", "indexed", "pending", "failed", "chunks", "aliases", "duplicatesSkipped"].map(key =>
            <div key={key} className="rounded-lg bg-slate-50 p-3">
              <dt>{label(key)}</dt><dd className="mt-1 font-semibold text-navy-900">{number(stats[key])}</dd>
            </div>)}
        </dl>
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div><dt>{label("state")}</dt><dd>{label(stats.syncState)}</dd></div>
          {["latestAcquisition", "lastSyncAttempt", "lastSuccessfulSync"].map(key =>
            <div key={key}><dt>{label(key)}</dt><dd>{date(stats[key])}</dd></div>)}
        </dl>
        <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {["sources", "categories", "courts", "years"].map(key =>
            <section key={key}>
              <h3 className="mb-2 font-semibold">{label(key)}</h3>
              <dl className="max-h-56 overflow-auto">
                {(stats[key] || []).map(({ value, count }) =>
                  <div key={value ?? "missing"} className="flex justify-between gap-3 border-t py-2 pr-2">
                    <dt>{value == null ? label("unknown") : ["sources", "categories"].includes(key) ? label(value) : value}</dt>
                    <dd>{number(count)}</dd>
                  </div>)}
              </dl>
            </section>)}
        </div>
      </>}
    </details>
  );
}
