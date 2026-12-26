import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import OutputLanguageControl from "../../components/OutputLanguageControl";
import { useLocalizedOutput } from "../../hooks/useLocalizedOutput";
import { DISCOVERY_PROSE } from "../../config/outputProse";
import { AlertCircle, ArrowLeft, ArrowRight, BriefcaseBusiness, ExternalLink, FileText, Filter, MapPin, Search, ShieldCheck } from "lucide-react";
import { getCitizenCase, getCitizenLawyer, searchCitizenLawyers } from "../../services/citizenLawyerService";

function CounselList({ items, t }) {
  const groups = new Map();
  for (const item of items) {
    for (const name of item.name ? [item.name] : item.advocates || []) {
      const key = name.trim().toLowerCase();
      if (!key) continue;
      if (!groups.has(key)) groups.set(key, { name, cases: new Map() });
      groups.get(key).cases.set(item.cnr, item);
    }
  }
  return Array.from(groups, ([key, { name, cases }]) => (
    <article key={key} className="card p-4 flex gap-3 items-start">
      <Avatar name={name} />
      <div className="min-w-0 flex-1">
        <h3 className="font-bold text-navy-700 break-words">{name}</h3>
        <details className="text-sm text-gray-600 mt-1">
          <summary className="cursor-pointer">{t("discovery.recordOnly")}</summary>
          <p className="text-xs my-2">{t("legalSearchOutput.identityLimit")}</p>
          {Array.from(cases.values(), item => (
            <Link key={item.cnr} className="block py-1 underline break-words"
              to={"/find-lawyer/case/" + encodeURIComponent(item.cnr)}>
              {[item.display_court || item.court, item.cnr].filter(Boolean).join(" · ")}
            </Link>
          ))}
        </details>
      </div>
    </article>
  ));
}

const STATES = ["", "Andhra Pradesh", "Assam", "Bihar", "Delhi", "Gujarat", "Haryana", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan", "Tamil Nadu", "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Other"];
const STATE_TRANSLATION_KEYS = {
  "Andhra Pradesh": "andhraPradesh", Assam: "assam", Bihar: "bihar", Delhi: "delhi", Gujarat: "gujarat",
  Haryana: "haryana", Karnataka: "karnataka", Kerala: "kerala", "Madhya Pradesh": "madhyaPradesh",
  Maharashtra: "maharashtra", Odisha: "odisha", Punjab: "punjab", Rajasthan: "rajasthan",
  "Tamil Nadu": "tamilNadu", Telangana: "telangana", "Uttar Pradesh": "uttarPradesh",
  Uttarakhand: "uttarakhand", "West Bengal": "westBengal", Other: "other",
};
const OPTION_TRANSLATION_KEYS = {
  Criminal: "criminal", Civil: "civil", Constitutional: "constitutional", Commercial: "commercial",
  Family: "family", Property: "property", Labour: "labour", Other: "other",
  Pending: "pending", Disposed: "disposed", Admitted: "admitted", Hearing: "hearing",
};

function AuthorizedProfileInfo({ lawyer, t }) {
  const hasProfileData = lawyer.verified === true || lawyer.barCouncil || lawyer.barId || lawyer.about || lawyer.officeLocation || lawyer.practiceAreas?.length || lawyer.profileUrl;
  if (!hasProfileData) return null;

  return <div className="mt-5 border-t border-gray-100 pt-5">
    <h2 className="font-semibold text-navy-700">{t("citizen.lawyerSearchPage.lawyerProfile")}</h2>
    {lawyer.verified === true && <p className="text-sm text-emerald-700 mt-2 flex gap-1.5 items-center"><ShieldCheck size={15} /> {t("citizen.lawyerSearchPage.verifiedAdvocate")}</p>}
    <div className="grid gap-3 sm:grid-cols-2 mt-3 text-sm text-gray-600">
      {lawyer.barCouncil && <p><span className="text-xs uppercase tracking-wide text-gray-400 block">{t("citizen.lawyerSearchPage.barCouncil")}</span>{lawyer.barCouncil}</p>}
      {lawyer.barId && <p><span className="text-xs uppercase tracking-wide text-gray-400 block">{t("citizen.lawyerSearchPage.barId")}</span>{lawyer.barId}</p>}
      {lawyer.officeLocation && <p><span className="text-xs uppercase tracking-wide text-gray-400 block">{t("citizen.lawyerSearchPage.officeLocation")}</span>{lawyer.officeLocation}</p>}
    </div>
    {lawyer.about && <div className="mt-3 text-sm text-gray-600"><span className="text-xs uppercase tracking-wide text-gray-400 block mb-1">{t("citizen.lawyerSearchPage.about")}</span>{lawyer.about}</div>}
    {lawyer.practiceAreas?.length > 0 && <div className="mt-3"><span className="text-xs uppercase tracking-wide text-gray-400 block mb-1">{t("citizen.lawyerSearchPage.areasOfPractice")}</span><div className="flex flex-wrap gap-2">{lawyer.practiceAreas.map((area) => <span key={area} className="badge bg-navy-50 text-navy-700">{area}</span>)}</div></div>}
    {lawyer.profileUrl && <a href={lawyer.profileUrl} target="_blank" rel="noreferrer" className="btn-outline inline-flex mt-4 px-3 py-2 rounded-lg text-sm">{t("citizen.lawyerSearchPage.contactLawyer")} <ExternalLink size={14} /></a>}
  </div>;
}
const TYPES = ["", "Criminal", "Civil", "Constitutional", "Commercial", "Family", "Property", "Labour", "Other"];
const STATUSES = ["", "Pending", "Disposed", "Admitted", "Hearing"];

const Shell = ({ children, t }) => <div className="space-y-6">{children}<p className="text-xs text-gray-400">{t("citizen.lawyerSearchPage.sourceNote")}</p></div>;
const ErrorBox = ({ text, t }) => text ? <div className="flex gap-2 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm"><AlertCircle size={16} />{text}</div> : null;
const Avatar = ({ name }) => <div className="w-11 h-11 rounded-xl bg-gold-100 text-navy-700 flex items-center justify-center font-bold shrink-0">{(name || "Advocate").split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase()}</div>;
const Loading = () => <div className="space-y-3">{[1, 2, 3].map((item) => <div className="card p-4 animate-pulse flex gap-3" key={item}><div className="w-11 h-11 bg-gray-200 rounded-xl" /><div className="flex-1"><div className="h-4 bg-gray-200 rounded w-2/3 mb-2" /><div className="h-3 bg-gray-100 rounded w-1/2" /></div></div>)}</div>;
function Header({ t }) { return <section className="nyaya-hero p-7 sm:p-9 text-white"><p className="text-gold-300 text-[10px] font-bold uppercase tracking-[.18em] flex gap-2"><BriefcaseBusiness size={15} /> {t("citizen.lawyerSearchPage.eyebrow")}</p><h1 className="text-3xl font-normal mt-3">{t("citizen.lawyerSearchPage.title")}</h1><p className="text-navy-100 text-sm mt-2">{t("citizen.lawyerSearchPage.description")}</p></section>; }
function Filters({ filters, onChange, t }) { const set = (key, value) => onChange({ ...filters, [key]: value }); return <aside className="card p-4 space-y-3"><div className="font-semibold text-navy-700 flex gap-2"><Filter size={16} />{t("citizen.lawyerSearchPage.filters")}</div><label className="text-xs font-semibold text-gray-600 block">{t("citizen.lawyerSearchPage.state")}<select className="input-field mt-1 w-full text-sm" value={filters.state} onChange={(e) => set("state", e.target.value)}>{STATES.map((item) => <option key={item} value={item}>{item ? t(`citizen.lawyerSearchPage.states.${STATE_TRANSLATION_KEYS[item]}`) : t("citizen.lawyerSearchPage.allStates")}</option>)}</select></label><label className="text-xs font-semibold text-gray-600 block">{t("citizen.lawyerSearchPage.court")}<input className="input-field mt-1 w-full text-sm" value={filters.court} onChange={(e) => set("court", e.target.value)} placeholder={t("citizen.lawyerSearchPage.anyCourt")} /></label><label className="text-xs font-semibold text-gray-600 block">{t("citizen.lawyerSearchPage.caseType")}<select className="input-field mt-1 w-full text-sm" value={filters.case_type} onChange={(e) => set("case_type", e.target.value)}>{TYPES.map((item) => <option key={item} value={item}>{item ? t(`citizen.lawyerSearchPage.caseTypes.${OPTION_TRANSLATION_KEYS[item]}`) : t("citizen.lawyerSearchPage.allCaseTypes")}</option>)}</select></label><label className="text-xs font-semibold text-gray-600 block">{t("citizen.lawyerSearchPage.caseStatus")}<select className="input-field mt-1 w-full text-sm" value={filters.case_status} onChange={(e) => set("case_status", e.target.value)}>{STATUSES.map((item) => <option key={item} value={item}>{item ? t(`citizen.lawyerSearchPage.statuses.${OPTION_TRANSLATION_KEYS[item]}`) : t("citizen.lawyerSearchPage.allStatuses")}</option>)}</select></label><label className="text-xs font-semibold text-gray-600 block">{t("citizen.lawyerSearchPage.sort")}<select className="input-field mt-1 w-full text-sm" value={filters.sort} onChange={(e) => set("sort", e.target.value)}><option value="relevant">{t("citizen.lawyerSearchPage.sortOptions.relevant")}</option><option value="related">{t("citizen.lawyerSearchPage.sortOptions.related")}</option><option value="recent">{t("citizen.lawyerSearchPage.sortOptions.recent")}</option><option value="name">{t("citizen.lawyerSearchPage.sortOptions.name")}</option></select></label></aside>; }
function Card({ lawyer, returnTo, t }) { const go = useNavigate(); return <article className="card p-4 flex flex-col sm:flex-row sm:items-center gap-3"><Avatar name={lawyer.name} /><div className="flex-1 min-w-0"><h3 className="font-bold text-navy-700 truncate">{lawyer.name}</h3>{lawyer.about && <p className="text-xs text-gray-600 line-clamp-2">{lawyer.about}</p>}<p className="text-sm text-gray-500 mt-1">{lawyer.courts?.[0] || t("citizen.lawyerSearchPage.courtUnavailable")}</p><p className="text-xs text-gray-400 mt-1 flex gap-1"><MapPin size={12} />{lawyer.locations?.join(", ") || t("citizen.lawyerSearchPage.locationUnavailable")}</p></div><button type="button" className="btn-outline px-4 py-2 rounded-xl text-sm" onClick={() => go(`/find-lawyer/${encodeURIComponent(lawyer.id)}`, { state: { returnTo } })}>{t("citizen.lawyerSearchPage.viewProfile")} <ArrowRight size={14} /></button></article>; }
function Pages({ meta, load, t }) { const last = Math.max(1, Math.ceil((meta.total || 0) / (meta.pageSize || 10))); if (last < 2) return null; const pages = [...new Set([1, meta.page - 1, meta.page, meta.page + 1, last].filter((item) => item > 0 && item <= last))].sort((a, b) => a - b); return <nav className="flex flex-wrap justify-center gap-1" aria-label={t("citizen.lawyerSearchPage.pagination")}><button className="btn-outline px-3 py-2 rounded-lg text-sm disabled:opacity-40" disabled={meta.page <= 1} onClick={() => load(meta.page - 1)}>{t("citizen.lawyerSearchPage.previous")}</button>{pages.map((page, index) => <span key={page}>{index > 0 && page - pages[index - 1] > 1 ? <span className="px-2 text-gray-400">...</span> : null}<button className={`px-3 py-2 rounded-lg text-sm ${page === meta.page ? "bg-navy-600 text-white" : "btn-outline"}`} onClick={() => load(page)} aria-current={page === meta.page ? "page" : undefined}>{page}</button></span>)}<button className="btn-outline px-3 py-2 rounded-lg text-sm disabled:opacity-40" disabled={!meta.hasNextPage && meta.page >= last} onClick={() => load(meta.page + 1)}>{t("citizen.lawyerSearchPage.next")}</button></nav>; }

export default function FindLawyerPage() {
  const { t, i18n } = useTranslation();
  const [form, setForm] = useState({ legal_issue: "", advocate_name: "", state: "", district: "", practice_area: "" });
  const [filters, setFilters] = useState({ state: "", court: "", case_type: "", case_status: "", sort: "relevant" });
  const [results, setResults] = useState([]); const [meta, setMeta] = useState({ page: 1, pageSize: 10, total: 0, hasNextPage: false }); const [searched, setSearched] = useState(false); const [loading, setLoading] = useState(false); const [error, setError] = useState("");
  const location = useLocation();
  const request = useRef(0);
  const [extending, setExtending] = useState(false);
  const locale = i18n.language.slice(0, 2);
  const invalidate = () => {
    request.current += 1;
    setMeta({});
    setResults([]);
    setSearched(false);
    setLoading(false);
    setExtending(false);
    setError("");
  };
  useEffect(() => {
    invalidate();
    return () => { request.current += 1; };
  }, [locale]);
  const update = (key, value) => {
    invalidate();
    setForm(current => ({ ...current, [key]: value }));
  };

  const search = async (page = 1, selected = filters, continuation = "") => {
    const id = ++request.current;
    setError("");
    setSearched(true);
    if (!continuation) {
      setMeta({ page, total: 0, hasNextPage: false });
      setResults([]);
    }
    setExtending(Boolean(continuation));
    if (!form.legal_issue.trim() && !form.advocate_name.trim() && !form.practice_area.trim() && !selected.case_type) {
      setError("legalSearchOutput.clarify");
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const response = await searchCitizenLawyers({ ...form, ...selected, state: selected.state || form.state, locale, page, page_size: 10, continuation });
      if (id !== request.current) return;
      if (response.data.status === "clarify") setError("legalSearchOutput.clarify");
      if (response.data.status === "expired") setError("discovery.expired");
      setResults(response.data.results || []);
      setMeta(response.data);
    } catch (err) {
      if (id === request.current) setError(err.response?.data?.detail === "modelUnavailable"
        ? "legalSearchOutput.modelUnavailable" : "legalSearchOutput.sourceUnavailable");
    } finally {
      if (id === request.current) { setLoading(false); setExtending(false); }
    }
  };
  const shown = results;
  const records = meta.appearances?.length ? meta.appearances
    : !shown.length && meta.relatedCases?.length ? meta.relatedCases : null;
  const profiles = useLocalizedOutput(shown, DISCOVERY_PROSE);
  const filterPanel = <Filters filters={filters} t={t} onChange={next => {
    invalidate();
    setFilters(next);
    if (next.court === filters.court && (form.legal_issue.trim() || form.advocate_name.trim() || form.practice_area.trim() || next.case_type)) {
      search(1, next);
    }
  }} />;
  const returnTo = `${location.pathname}${location.search}`;
  return <Shell t={t}><Header t={t} /><div className="text-xs text-gray-500"><Link to="/dashboard">{t("citizen.lawyerSearchPage.home")}</Link> / {t("citizen.lawyerSearchPage.title")}</div><form className="card p-4" onSubmit={(e) => { e.preventDefault(); search(1); }}><div className="flex flex-col gap-3 sm:flex-row"><div className="relative flex-1"><Search size={17} className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" /><input className="input-field pl-11 py-3 text-base" value={form.legal_issue} onChange={(e) => update("legal_issue", e.target.value)} maxLength={300} placeholder={t("legalSearchOutput.issueField")} aria-label={t("legalSearchOutput.issueField")} /></div><input className="input-field sm:max-w-xs" value={form.advocate_name} maxLength={160} onChange={(e) => update("advocate_name", e.target.value)} placeholder={t("legalSearchOutput.advocateName")} aria-label={t("legalSearchOutput.advocateName")} /><button className="btn-primary px-6 py-3 rounded-xl" disabled={loading}>{loading ? t("citizen.lawyerSearchPage.searching") : t("citizen.lawyerSearchPage.search")}</button></div>
    <div className="grid sm:grid-cols-2 gap-3 mt-3">
      {["practice_area","district"].map(key => <label key={key} className="text-xs font-semibold text-gray-600">
        {t(key === "checkedCases" ? "legalSearchOutput.checkedCases" : "discovery."+key)}
        <input className="input-field w-full mt-1" maxLength={100} value={form[key]} onChange={e => update(key,e.target.value)} />
      </label>)}
    </div>
    <p className="text-xs text-gray-400 mt-2">{t("citizen.lawyerSearchPage.searchHint")}</p></form><ErrorBox text={error && t(error)} />
  <div className="grid gap-5 lg:grid-cols-[220px_1fr]">
    <div>{filterPanel}</div>
    <section className="space-y-3 min-w-0" aria-busy={loading}>
      {loading && <p role="status">{t("citizen.lawyerSearchPage.searching")}</p>}
      {loading && !extending && <Loading />}
      {!loading && !searched && <div className="card p-10 text-center">
        <ShieldCheck size={32} className="mx-auto text-emerald-500 mb-3" />
        <h2 className="font-bold text-navy-700">{t("citizen.lawyerSearchPage.initialTitle")}</h2>
        <p className="text-sm text-gray-500">{t("citizen.lawyerSearchPage.initialDescription")}</p>
      </div>}
      {searched && (!loading || extending) && (!error || meta.continuation) && <>
    {meta.warning && <p role="status">{t(["credits","noProgress","rateLimited"].includes(meta.warning) ? "discovery."+meta.warning : "legalSearchOutput." + meta.warning)}</p>}
    {shown.length > 0 && <>
      <OutputLanguageControl output={profiles} />
      {profiles.data.map(lawyer => <div key={lawyer.id}>
        <p className="text-xs text-emerald-800 font-semibold">{t(lawyer.contactVerified ? "discovery.contact" : "discovery.professional")}</p>
        <Card lawyer={lawyer} t={t} returnTo={returnTo} />
      </div>)}
      <Pages meta={meta} load={search} t={t} />
    </>}
    {records && <>
      <CounselList items={records} t={t} />
    </>}
    {!records && !shown.length && !meta.warning && <div className="card p-8 text-center">
      <FileText size={30} className="mx-auto text-gray-400 mb-3" />
      <p>{t("discovery.emptyList")}</p>
    </div>}
    {meta.hasMore && meta.continuation && <button type="button" disabled={loading}
      className="btn-primary w-full py-3 rounded-xl disabled:opacity-50"
      onClick={() => search(1,filters,meta.continuation)}>
      {t(loading ? "citizen.lawyerSearchPage.searching" : "discovery.load")}
    </button>}
    </>}
  </section></div></Shell>;
}

function CaseCard({ item, onOpen, t }) {
  const caseTitle = item.display_title || item.title || [item.petitioners, item.respondents].filter(Boolean).join(` ${t(`citizen.lawyerSearchPage.caseVersus`)} `) || t(`citizen.lawyerSearchPage.caseTitleUnavailable`);
  return (
    <button type="button" onClick={onOpen} className="card p-4 text-left w-full hover:border-gold-400">
      <h3 className="font-semibold text-navy-700">{caseTitle}</h3>
      <p className="text-xs text-gray-500 mt-1">{item.display_court || item.court || t(`citizen.lawyerSearchPage.courtUnavailable`)} · {item.caseType || t(`citizen.lawyerSearchPage.caseTypeUnavailable`)}</p>
      <p className="text-xs text-gray-500 mt-3">{t(`citizen.lawyerSearchPage.cnr`)}: {item.cnr || t(`citizen.lawyerSearchPage.notAvailable`)} · {item.status || t(`citizen.lawyerSearchPage.statusUnavailable`)}</p>
      <span className="text-xs text-navy-600 mt-2 inline-block">{t(`citizen.lawyerSearchPage.viewCase`)} <ArrowRight size={13} className="inline" /></span>
    </button>
  );
}

export function LawyerProfilePage() {
  const { t } = useTranslation();
  const { lawyerId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [sourceOutput, setLawyer] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, DISCOVERY_PROSE);
  const lawyer = localizedOutput.data;
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setLawyer(null);
    setError("");
    getCitizenLawyer(lawyerId)
      .then((response) => { if (current) setLawyer(response.data); })
      .catch(() => { if (current) setError("citizen.lawyerSearchPage.loadFailed"); });
    return () => { current = false; };
  }, [lawyerId]);

  const back = () => location.state?.returnTo ? navigate(location.state.returnTo) : navigate(`/find-lawyer`);
  if (error) return <Shell t={t}><ErrorBox text={t(error)} /></Shell>;
  if (!lawyer) return <Shell t={t}><Loading /></Shell>;

  const contacts = [
    [t(`citizen.lawyerSearchPage.contactLabels.email`), lawyer.email, lawyer.email && `mailto:${lawyer.email}`],
    [t(`citizen.lawyerSearchPage.contactLabels.phone`), lawyer.phone, lawyer.phone && `tel:${lawyer.phone}`],
    [t(`citizen.lawyerSearchPage.contactLabels.whatsapp`), lawyer.whatsapp, lawyer.whatsapp?.startsWith(`https://`) ? lawyer.whatsapp : null],
  ].filter(([, value]) => value);

  return (
    <Shell t={t}>
      <button className="btn-outline px-3 py-2 rounded-lg text-sm" onClick={back}><ArrowLeft size={14} className="inline" /> {t(`citizen.lawyerSearchPage.backToResults`)}</button>
      <div className="text-xs text-gray-500"><Link to={`/dashboard`}>{t(`citizen.lawyerSearchPage.home`)}</Link> / <Link to={location.state?.returnTo || `/find-lawyer`}>{t(`citizen.lawyerSearchPage.title`)}</Link> / {lawyer.name}</div>
      <OutputLanguageControl output={localizedOutput} />
      <section className="card p-5">
        <div className="flex items-start gap-4"><Avatar name={lawyer.name} /><div><h1 className="text-2xl font-bold text-navy-700">{lawyer.name}</h1><p className="text-sm text-gray-500 mt-1">{lawyer.locations?.join(`, `) || t(`citizen.lawyerSearchPage.locationUnavailableFromRecords`)}</p></div></div>
        <div className="grid gap-3 sm:grid-cols-3 mt-5">
          <p><b>{lawyer.relatedCaseCount || 0}</b><span className="block text-xs text-gray-500">{t(`citizen.lawyerSearchPage.relatedCases`)}</span></p>
          <p><b>{lawyer.courtActivity?.pendingCases || 0}</b><span className="block text-xs text-gray-500">{t(`citizen.lawyerSearchPage.pending`)}</span></p>
          <p><b>{lawyer.courtActivity?.disposedCases || 0}</b><span className="block text-xs text-gray-500">{t(`citizen.lawyerSearchPage.disposed`)}</span></p>
        </div>
        <AuthorizedProfileInfo lawyer={lawyer} t={t} />
        <div className="mt-5">
          <h2 className="font-semibold text-navy-700">{t(`citizen.lawyerSearchPage.contactInformation`)}</h2>
          {contacts.length ? contacts.map(([label, value, href]) => href ? <a className="block text-sm text-navy-600 hover:text-gold-600 mt-2" href={href} key={label}>{label}: {value}</a> : <p className="text-sm text-gray-600 mt-2" key={label}>{label}: {value}</p>) : <p className="text-sm text-gray-500 mt-2">{t(`citizen.lawyerSearchPage.contactUnavailable`)}</p>}
        </div>
        <div className="flex flex-wrap gap-2 mt-5">{lawyer.courts?.map((court) => <span key={court} className="badge bg-navy-50 text-navy-700">{court}</span>)}</div>
      </section>
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-navy-700">{t(`citizen.lawyerSearchPage.casesRepresented`, { name: lawyer.name })}</h2>
        {lawyer.cases?.map((item, index) => <CaseCard key={`${item.cnr || `case`}-${index}`} item={item} t={t} onOpen={() => navigate(`/find-lawyer/case/${encodeURIComponent(item.cnr)}`, { state: { lawyerName: lawyer.name, profilePath: location.pathname, returnTo: location.state?.returnTo } })} />)}
      </section>
    </Shell>
  );
}

export function LawyerCaseDetailPage() {
  const { t } = useTranslation();
  const { cnr } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [sourceOutput, setItem] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, DISCOVERY_PROSE);
  const item = localizedOutput.data;
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setItem(null);
    setError("");
    getCitizenCase(cnr)
      .then((response) => { if (current) setItem(response.data); })
      .catch(() => { if (current) setError("citizen.lawyerSearchPage.loadFailed"); });
    return () => { current = false; };
  }, [cnr]);

  const back = () => location.state?.profilePath
    ? navigate(location.state.profilePath, { state: { returnTo: location.state.returnTo } })
    : navigate(`/find-lawyer`);
  if (error) return <Shell t={t}><ErrorBox text={t(error)} /></Shell>;
  if (!item) return <Shell t={t}><Loading /></Shell>;

  const caseTitle = item.display_title || item.title || [item.petitioners, item.respondents].filter(Boolean).join(` ${t(`citizen.lawyerSearchPage.caseVersus`)} `) || t(`citizen.lawyerSearchPage.caseDetails`);
  const fields = [
    [`courtLabel`, item.court], [`caseTypeLabel`, item.caseType], [`caseNumber`, item.caseNumber],
    [`filingNumber`, item.filingNumber], [`cnr`, item.cnr], [`status`, item.status],
    [`category`, item.category], [`filingDate`, item.filingDate], [`decisionDate`, item.decisionDate],
    [`nextHearing`, item.nextHearingDate], [`actsSections`, item.acts],
  ];

  return (
    <Shell t={t}>
      <button className="btn-outline px-3 py-2 rounded-lg text-sm" onClick={back}><ArrowLeft size={14} className="inline" /> {!location.state?.lawyerName ? t("citizen.lawyerSearchPage.title") : t(`citizen.lawyerSearchPage.backToProfile`, { name: location.state?.lawyerName || t(`citizen.lawyerSearchPage.lawyerProfile`) })}</button>
      <div className="text-xs text-gray-500"><Link to={`/dashboard`}>{t(`citizen.lawyerSearchPage.home`)}</Link> / <Link to={location.state?.returnTo || `/find-lawyer`}>{t(`citizen.lawyerSearchPage.title`)}</Link> / {location.state?.lawyerName ? <><Link to={location.state.profilePath}>{location.state.lawyerName}</Link> / </> : null}{t(`citizen.lawyerSearchPage.caseDetails`)}</div>
      <OutputLanguageControl output={localizedOutput} />
      <section className="card p-5">
        <h1 className="text-2xl font-bold text-navy-700">{caseTitle}</h1>
        {(item.description || item.summary || item.remarks) && <p className="text-sm text-gray-600 mt-3">{item.description || item.summary || item.remarks}</p>}
        <div className="grid gap-3 mt-5 sm:grid-cols-2">{fields.filter(([, value]) => value).map(([labelKey, value]) => <div key={labelKey}><p className="text-xs uppercase tracking-wide text-gray-400">{t(`citizen.lawyerSearchPage.${labelKey}`)}</p><p className="text-sm text-navy-700 mt-1">{String(value)}</p></div>)}</div>
      </section>
    </Shell>
  );
}
