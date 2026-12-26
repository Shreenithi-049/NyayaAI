import { caseReaderId } from "../../utils/documentReader";
import KanoonAttribution, { containsProviderData } from "../../components/KanoonAttribution";
import { Link } from "react-router-dom";
import { useState, useRef } from "react";
import { useTranslation } from "react-i18next";
import OutputLanguageControl from "../../components/OutputLanguageControl";
import { useLocalizedOutput } from "../../hooks/useLocalizedOutput";
import { LAWYER_REPORT_PROSE } from "../../config/outputProse";
import { AlertCircle, Brain, Sparkles } from "lucide-react";
import { advancedResearch, analyzeArgument, findCitations, findSimilarCases, getCaseBrief } from "../../services/lawyerService";
import { useLanguage } from "../../context/LanguageContext";
import TransliterationBar from "../../components/TransliterationBar";

const CASE_TYPE_KEYS = {
  Criminal: "criminal",
  Civil: "civil",
  Constitutional: "constitutional",
  Family: "family",
  Property: "property",
  Service: "service",
  Commercial: "commercial",
  Labour: "labour",
  Other: "other",
};

const Source = ({ source, t, link = true }) => source && (
  <p className="mt-3 text-xs text-navy-500">
    {t("lawyer.tools.sourceLabel")}: {source.display_title || source.case_name} · {source.display_court || source.court || t("lawyer.tools.courtUnavailable")} · {source.year || t("lawyer.tools.yearUnavailable")}{source.paragraph_number ? ` · ¶${source.paragraph_number}` : ""}{link && source.reader_id ? <Link className="underline" to={`/documents/${source.reader_id}/read`}> · {t("documentReader.open")}</Link> : link && caseReaderId(source.indian_kanoon_id) ? <a className="underline" href={`/documents/${caseReaderId(source.indian_kanoon_id)}/read`}> · {t("documentReader.open")}</a> : ""}
  </p>
);

const Error = ({ children }) => children ? (
  <div className="flex gap-2 p-4 rounded-xl border border-red-200 bg-red-50 text-red-700 text-sm">
    <AlertCircle size={16} />{children}
  </div>
) : null;

export function LawyerToolPage({ type }) {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const [namespace, setNamespace] = useState("");
  const [professional, setProfessional] = useState(false);
  const [value, setValue] = useState("");
  const [originalValue, setOriginalValue] = useState("");
  const [argumentForm, setArgumentForm] = useState({ case_issue: "", legal_argument: "", opposite_argument: "", case_type: "", relevant_law: "" });
  const [citationForm, setCitationForm] = useState({ legal_statement: "", legal_area: "", preferred_court: "", research_purpose: "" });
  const [caseForm, setCaseForm] = useState({ case_facts: "", legal_issue: "", relevant_law: "", case_type: "", preferred_court: "All Courts", start_year: "", end_year: "" });
  const [filters, setFilters] = useState({ court: "", legal_category: "", act: "", year: "" });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const advancedInputRef = useRef(null);

  const handleAdvancedAccept = (converted) => {
    setOriginalValue(value);
    setValue(converted);
  };

  const handleAdvancedChange = (e) => {
    setValue(e.target.value);
    setOriginalValue("");
  };

  const run = async () => {
    setResult(null);
    setLoading(true);
    setError("");
    try {
      const response = type === "advanced"
        ? await advancedResearch(value, filters, { originalQuery: originalValue, queryLanguage: language })
        : type === "argument"
        ? await analyzeArgument(argumentForm)
        : type === "citation"
        ? await findCitations(citationForm)
        : professional ? await getCaseBrief(namespace + value.trim()) : await findSimilarCases(caseForm);
      setResult(response.data.data);
    } catch (error) {
      setError(error.response?.status === 409 ? "lawWorkspace.ambiguous" : "lawyer.tools.requestFailed");
    } finally {
      setLoading(false);
    }
  };

  const toolKey = `lawyer.tools.${type}`;

  return (
    <div className="space-y-6">
      <section className="nyaya-hero p-7 sm:p-9 text-white">
        <div className="flex items-center gap-2 text-gold-300 text-[10px] font-bold uppercase tracking-[.18em]">
          <Brain size={15} /> {t("lawyer.tools.advocateAI")}
        </div>
        <h1 className="mt-3 text-3xl font-normal">{t(type==="brief" ? "lawWorkspace.title" : `${toolKey}.title`)}</h1>
        <p className="mt-2 text-sm text-navy-100 max-w-2xl">{t(`${toolKey}.description`)}</p>
      </section>

      <section className="card p-5">
        {type === "brief" && <div className="flex flex-wrap gap-2 mb-5">
          {[false,true].map(mode => <button key={String(mode)} disabled={loading}
            aria-pressed={professional === mode}
            className={(professional === mode ? "btn-primary" : "btn-outline")+" rounded-xl px-4 py-2"}
            onClick={() => { setProfessional(mode); setResult(null); setError(""); }}>
            {t(mode ? "lawWorkspace.brief" : "lawyer.tools.caseSimilarity.heading")}
          </button>)}
        </div>}
        {professional ? <form onSubmit={e => { e.preventDefault(); if (!loading) run(); }}>
          <select className="input-field mb-3 w-full" value={namespace} aria-label={t("lawyer.tools.sourceLabel")}
            onChange={e => {setNamespace(e.target.value); setError(""); setResult(null);}}>
            <option value="">{t("lawWorkspace.auto")}</option>
            <option value="local-">{t("lawWorkspace.localId")}</option>
            <option value="ik-">{t("lawWorkspace.providerId")}</option>
          </select>
          <label className="block text-sm font-semibold">{t("lawWorkspace.identifier")}
            <input className="input-field mt-2 w-full" value={value} onChange={e=>setValue(e.target.value)}
              inputMode="numeric" pattern="[1-9][0-9]{0,17}" required />
          </label>
          <button className="btn-primary rounded-xl px-4 py-2 mt-3" disabled={loading}>{t("lawWorkspace.brief")}</button>
        </form> : type === "argument" ? (
          <>
            <ArgumentBuilder form={argumentForm} setForm={setArgumentForm} t={t} />
            <button className="btn-primary px-5 py-3 rounded-xl mt-4 disabled:opacity-50" disabled={(!argumentForm.case_issue.trim() && !argumentForm.legal_argument.trim()) || loading} onClick={run}>
              {loading ? t("lawyer.tools.processing") : <span className="flex items-center gap-2"><Sparkles size={16} />{t("lawyer.tools.prepareReport")}</span>}
            </button>
          </>
        ) : type === "citation" ? (
          <>
            <CitationBuilder form={citationForm} setForm={setCitationForm} t={t} />
            <button className="btn-primary px-5 py-3 rounded-xl mt-4 disabled:opacity-50" disabled={!citationForm.legal_statement.trim() || loading} onClick={run}>
              {loading ? t("lawyer.tools.processing") : <span className="flex items-center gap-2"><Sparkles size={16} />{t("lawyer.tools.extractCitations")}</span>}
            </button>
          </>
        ) : type === "brief" ? (
          <>
            <CaseSimilarityBuilder form={caseForm} setForm={setCaseForm} t={t} />
            <button className="btn-primary px-5 py-3 rounded-xl mt-4 disabled:opacity-50" disabled={!caseForm.case_facts.trim() || !caseForm.legal_issue.trim() || loading} onClick={run}>
              {loading ? t("lawyer.tools.analyzing") : <span className="flex items-center gap-2"><Sparkles size={16} />{t("lawyer.tools.findSimilarCases")}</span>}
            </button>
          </>
        ) : (
          <>
            <label className="block mb-2 text-sm font-semibold text-navy-700">{t("lawyer.tools.yourLegalQuery")}</label>
            <div className="flex flex-col gap-3 md:flex-row">
              <textarea ref={advancedInputRef} className="input-field min-h-24 flex-1" value={value} onChange={handleAdvancedChange} placeholder={t(`${toolKey}.placeholder`)} />
              <button className="btn-primary px-5 py-3 rounded-xl self-end disabled:opacity-50" disabled={!value.trim() || loading} onClick={run}>
                {loading ? t("lawyer.tools.processing") : <span className="flex items-center gap-2"><Sparkles size={16} />{t("lawyer.tools.runAnalysis")}</span>}
              </button>
            </div>
            {type === "advanced" && (
              <TransliterationBar
                query={value}
                onAccept={handleAdvancedAccept}
                inputRef={advancedInputRef}
              />
            )}
            {type === "advanced" && <ResearchFilters filters={filters} setFilters={setFilters} t={t} />}
          </>
        )}
        {loading && <p className="mt-3 text-sm animate-pulse text-navy-600">{t("lawyer.tools.searchingMessage")}</p>}
      </section>

      <Error>{error && t(error)}</Error>
      {result && <LocalizedResults type={professional ? "professional" : type} result={result} t={t} />}
    </div>
  );
}

function LocalizedResults({ type, result, t }) {
  const localizedOutput = useLocalizedOutput(result, LAWYER_REPORT_PROSE, true, undefined,
    !!result.relevant_judgments?.some(item => item.origin === "live"));
  return <>
    <OutputLanguageControl output={localizedOutput} />
    {containsProviderData(result) && <KanoonAttribution textOnly />}
    <Results type={type} result={localizedOutput.data} t={t} />
  </>;
}

function Results({ type, result, t }) {
  if (type === "advanced") return <AdvancedResults result={result} t={t} />;
  if (type === "argument") return <ArgumentReport result={result} t={t} />;
  if (type === "citation") return <CitationReport result={result} t={t} />;
  if (type === "brief") return <CaseSimilarityReport result={result} t={t} />;

  const sections = [
    ["facts", result.facts],
    ["legalIssue", result.legal_issues],
    ["arguments", result.arguments],
    ["lawApplied", result.law_applied],
    ["courtReasoning", result.court_reasoning],
    ["ratioDecidendi", result.ratio_decidendi],
    ["obiterDicta", result.obiter_dicta],
    ["finalDecision", result.final_decision],
  ];

  return (
    <div className="space-y-4">
      <Panel title={t("lawyer.tools.results.caseInformation")} t={t}>
        {result.case_information.display_title || result.case_information.case_name} · {result.case_information.display_court || result.case_information.court} · {result.case_information.year}
      </Panel>
      {!!result.entities?.length && <Panel title={t("lawWorkspace.entities")} t={t}>
        <dl className="grid sm:grid-cols-2 gap-2">
          {result.entities.map((entity,i) => <div key={i} className="min-w-0 break-words">
            <dt className="text-xs">{entity.kind} · {entity.language} {entity.page && "· p. "+entity.page}</dt>
            <dd>{entity.value} {entity.uncertain && <span>{t("lawWorkspace.reviewEntity")}</span>}</dd>
          </div>)}
        </dl>
      </Panel>}
      {sections.map(([key, content]) => <Panel key={key} title={t(`lawyer.tools.results.${key}`)} t={t}>{content}</Panel>)}
      <Source source={result.source_citation} t={t} />
    </div>
  );
}

function ArgumentBuilder({ form, setForm, t }) {
  const fields = [
    ["case_issue", "caseIssueLabel", "caseIssuePlaceholder"],
    ["legal_argument", "myArgumentLabel", "myArgumentPlaceholder"],
    ["opposite_argument", "oppositeArgumentLabel", "oppositeArgumentPlaceholder"],
    ["relevant_law", "relevantLawLabel", "relevantLawPlaceholder"],
  ];

  return (
    <div className="space-y-4">
      <h2 className="font-bold text-navy-700">{t("lawyer.tools.argumentBuilder.heading")}</h2>
      {fields.map(([key, labelKey, placeholderKey]) => (
        <label key={key} className="block text-sm font-semibold text-navy-700">
          {t(`lawyer.tools.argumentBuilder.${labelKey}`)}
          <textarea className="input-field mt-1 min-h-20 w-full" value={form[key]} onChange={(event) => setForm((current) => ({ ...current, [key]: event.target.value }))} placeholder={t(`lawyer.tools.argumentBuilder.${placeholderKey}`)} />
        </label>
      ))}
      <label className="block text-sm font-semibold text-navy-700">
        {t("lawyer.tools.argumentBuilder.caseTypeLabel")}
        <select className="input-field mt-1 w-full" value={form.case_type} onChange={(event) => setForm((current) => ({ ...current, case_type: event.target.value }))}>
          <option value="">—</option>
          {["Criminal", "Civil", "Constitutional", "Family", "Property", "Service", "Commercial"].map((option) => <option key={option} value={option}>{t(`lawyer.tools.caseTypes.${CASE_TYPE_KEYS[option]}`)}</option>)}
        </select>
      </label>
    </div>
  );
}

function CaseSimilarityBuilder({ form, setForm, t }) {
  const update = (key, value) => setForm((current) => ({ ...current, [key]: value }));
  const caseTypes = ["Criminal", "Civil", "Constitutional", "Commercial", "Family", "Property", "Labour", "Other"];
  const courtOptions = [
    ["Supreme Court", "supremeCourt"],
    ["High Court", "highCourt"],
    ["All Courts", "allCourts"],
  ];

  return (
    <div className="space-y-4">
      <h2 className="font-bold text-navy-700">{t("lawyer.tools.caseSimilarity.heading")}</h2>
      <label className="block text-sm font-semibold text-navy-700">
        {t("lawyer.tools.caseSimilarity.caseFacts")}
        <textarea className="input-field mt-1 min-h-32 w-full" value={form.case_facts} onChange={(event) => update("case_facts", event.target.value)} placeholder={t("lawyer.tools.caseSimilarity.caseFactsPlaceholder")} />
      </label>
      <label className="block text-sm font-semibold text-navy-700">
        {t("lawyer.tools.caseSimilarity.legalIssue")}
        <textarea className="input-field mt-1 min-h-28 w-full" value={form.legal_issue} onChange={(event) => update("legal_issue", event.target.value)} placeholder={t("lawyer.tools.caseSimilarity.legalIssuePlaceholder")} />
      </label>
      <label className="block text-sm font-semibold text-navy-700">
        {t("lawyer.tools.caseSimilarity.relevantAct")} <span className="font-normal text-gray-500">{t("lawyer.tools.caseSimilarity.relevantActOptional")}</span>
        <input className="input-field mt-1 w-full" value={form.relevant_law} onChange={(event) => update("relevant_law", event.target.value)} placeholder={t("lawyer.tools.caseSimilarity.relevantActPlaceholder")} />
      </label>
      <div className="grid gap-4 md:grid-cols-3">
        <label className="text-sm font-semibold text-navy-700">
          {t("lawyer.tools.caseSimilarity.caseType")}
          <select className="input-field mt-1 w-full" value={form.case_type} onChange={(event) => update("case_type", event.target.value)}>
            <option value="">—</option>
            {caseTypes.map((option) => <option key={option} value={option}>{t(`lawyer.tools.caseTypes.${CASE_TYPE_KEYS[option]}`)}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-navy-700">
          {t("lawyer.tools.caseSimilarity.preferredCourt")}
          <select className="input-field mt-1 w-full" value={form.preferred_court} onChange={(event) => update("preferred_court", event.target.value)}>
            {courtOptions.map(([value, key]) => <option key={value} value={value}>{t(`lawyer.tools.courts.${key}`)}</option>)}
          </select>
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-sm font-semibold text-navy-700">
            {t("lawyer.tools.caseSimilarity.startYear")}
            <input type="number" className="input-field mt-1 w-full" value={form.start_year} onChange={(event) => update("start_year", event.target.value)} placeholder={t("lawyer.tools.caseSimilarity.startYearPlaceholder")} />
          </label>
          <label className="text-sm font-semibold text-navy-700">
            {t("lawyer.tools.caseSimilarity.endYear")}
            <input type="number" className="input-field mt-1 w-full" value={form.end_year} onChange={(event) => update("end_year", event.target.value)} placeholder={t("lawyer.tools.caseSimilarity.endYearPlaceholder")} />
          </label>
        </div>
      </div>
    </div>
  );
}

function CaseSimilarityReport({ result, t }) {
  const understanding = result.case_understanding || {};
  const insight = result.overall_research_insight || {};
  const r = (key) => t(`lawyer.tools.results.${key}`);

  return (
    <div className="space-y-5">
      <Panel title={r("caseUnderstanding")} t={t}>
        <p><b>{r("materialFacts")}:</b> {understanding.material_facts}</p>
        <p className="mt-2"><b>{r("partiesRoles")}:</b> {understanding.parties_or_roles?.join(", ") || r("noSearchResult")}</p>
        <p className="mt-2"><b>{r("proceduralStage")}:</b> {understanding.procedural_stage}</p>
        <p className="mt-2"><b>{r("reliefSought")}:</b> {understanding.relief_sought}</p>
      </Panel>
      <Panel title={r("legalIssueIdentified")} t={t}>{result.legal_issue_identified}</Panel>
      <Panel title={r("relevantLaws")} t={t}>{result.relevant_laws?.join(", ") || r("noSearchResult")}</Panel>
      <section className="space-y-4">
        <h2 className="text-lg font-bold text-navy-700">{r("similarCases")}</h2>
        {(result.similar_cases || []).length
          ? result.similar_cases.map((item, index) => <SimilarityCard key={`${item.indian_kanoon_id || item.case_name}-${index}`} item={item} t={t} />)
          : <Panel title={r("noSearchResult")} t={t}>{r("noSearchResult")}</Panel>}
      </section>
      <Panel title={r("overallResearchInsight")} t={t}>
        <p><b>{r("favorableCases")}:</b> {insight.favorable_cases ?? 0}</p>
        <p><b>{r("unfavorableCases")}:</b> {insight.unfavorable_cases ?? 0}</p>
        <p className="mt-2"><b>{r("commonFactorsFavorable")}:</b> {insight.common_factors_favorable}</p>
        <p className="mt-2"><b>{r("commonFactorsUnfavorable")}:</b> {insight.common_factors_unfavorable}</p>
        <p className="mt-2"><b>{r("importantFactualDistinctions")}:</b> {insight.important_factual_distinctions}</p>
        <p className="mt-2"><b>{r("importantLegalDistinctions")}:</b> {insight.important_legal_distinctions}</p>
        <p className="mt-3 text-xs text-gold-700">{result.research_note}</p>
      </Panel>
    </div>
  );
}

function SimilarityCard({ item, t }) {
  const r = (key) => t(`lawyer.tools.results.${key}`);
  return (
    <article className="card p-5">
      <div className="flex flex-wrap justify-between gap-3">
        <div><h3 className="font-bold text-navy-700">{item.display_title || item.case_name}</h3><p className="text-sm text-gray-500">{item.display_court || item.court} · {item.year || t("lawyer.tools.yearUnavailable")}{item.judges ? ` · ${r("bench")}: ${item.judges}` : ""}</p></div>
      </div>
      <p className="mt-3 text-sm"><b>{r("caseOutcome")}:</b> {item.outcome}</p>
      <p className="mt-2 text-sm"><b>{r("whyOutcome")}:</b> {item.court_reasoning}</p>
      <p className="mt-2 text-sm"><b>{r("similarityExplanation")}:</b> {item.similarity_explanation}</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <div><p className="text-sm font-semibold text-navy-700">{r("similarFacts")}</p><p className="mt-1 text-sm text-gray-700">{item.similar_facts.join(" ")}</p></div>
        <div><p className="text-sm font-semibold text-navy-700">{r("distinguishingFacts")}</p><p className="mt-1 text-sm text-gray-700">{item.distinguishing_facts.join(" ")}</p></div>
      </div>
      <p className="mt-3 text-sm"><b>{r("favorability")}:</b> {item.favorability}. {item.favorability_reason}</p>
      {item.relevant_paragraphs.map((paragraph, index) => (
        <div key={index} className="mt-3 rounded-xl border border-navy-100 bg-navy-50 p-3">
          <p className="text-sm font-semibold text-navy-700">{r("relevantParagraph")} {paragraph.number ? `¶${paragraph.number}` : r("relevantSourcePassage")}</p>
          <p className="mt-1 whitespace-pre-line text-sm text-gray-700">{paragraph.text}</p>
        </div>
      ))}
      <SimilaritySource item={item} t={t} />
    </article>
  );
}

function SimilaritySource({ item, t }) {
  return <p className="mt-3 text-xs text-navy-500">{t("lawyer.tools.sourceLabel")}: {item.display_title || item.case_name} · {item.display_court || item.court || t("lawyer.tools.courtUnavailable")} · {item.year || t("lawyer.tools.yearUnavailable")}{caseReaderId(item.indian_kanoon_id) ? <Link className="underline" to={`/documents/${caseReaderId(item.indian_kanoon_id)}/read`}> · {t("documentReader.open")}</Link> : ""}</p>;
}

function CitationBuilder({ form, setForm, t }) {
  const fields = [
    ["legal_statement", "statementLabel", "statementPlaceholder"],
    ["legal_area", "legalAreaLabel", "legalAreaPlaceholder"],
    ["research_purpose", "purposeLabel", "purposePlaceholder"],
  ];
  const courtOptions = [
    ["", "selectCourt"],
    ["Supreme Court of India", "supremeCourtOfIndia"],
    ["High Court", "highCourt"],
    ["Any Indian Court", "anyIndianCourt"],
  ];

  return (
    <div className="space-y-4">
      <h2 className="font-bold text-navy-700">{t("lawyer.tools.citationBuilder.heading")}</h2>
      {fields.map(([key, labelKey, placeholderKey]) => (
        <label key={key} className="block text-sm font-semibold text-navy-700">
          {t(`lawyer.tools.citationBuilder.${labelKey}`)}
          <textarea className="input-field mt-1 min-h-20 w-full" value={form[key]} onChange={(event) => setForm((current) => ({ ...current, [key]: event.target.value }))} placeholder={t(`lawyer.tools.citationBuilder.${placeholderKey}`)} />
        </label>
      ))}
      <label className="block text-sm font-semibold text-navy-700">
        {t("lawyer.tools.citationBuilder.preferredCourt")}
        <select className="input-field mt-1 w-full" value={form.preferred_court} onChange={(event) => setForm((current) => ({ ...current, preferred_court: event.target.value }))}>
          {courtOptions.map(([value, key]) => <option key={value} value={value}>{value ? t(`lawyer.tools.courts.${key}`) : t(`lawyer.tools.citationBuilder.${key}`)}</option>)}
        </select>
      </label>
    </div>
  );
}

function RetrievalNotice({ result, t }) {
  const status = result.warnings?.[0] || result.status;
  return status && status !== "found" ? <p role="status">{t("legalSearchOutput." + status)}</p> : null;
}

function CitationReport({ result, t }) {
  const extraction = result.legal_principle_extraction || {};
  const primary = result.primary_authority;
  const r = (key) => t(`lawyer.tools.results.${key}`);

  return (
    <div className="space-y-4">
      <RetrievalNotice result={result} t={t} />
      <Panel title={r("citationPreparationReport")} t={t}><p><b>{r("proposition")}:</b> {result.proposition}</p></Panel>
      <Panel title={r("legalPrincipleExtraction")} t={t}>
        <p><b>{r("legalIssue")}:</b> {extraction.legal_issue}</p>
        <p className="mt-2"><b>{r("legalPrinciple")}:</b> {extraction.legal_principle}</p>
        <p className="mt-2"><b>{r("applicableProvisions")}:</b> {extraction.applicable_provisions?.join(", ") || r("notIdentifiedShort")}</p>
      </Panel>
      <Panel title={r("primaryAuthority")} t={t}>{primary ? <CitationAuthority item={primary} primary t={t} /> : r("noPrimaryAuthority")}</Panel>
      <Panel title={r("relevantParagraphExtraction")} t={t}>
        {primary ? <>{primary.relevant_paragraph && <p><b>{r("paragraph")}:</b> ¶{primary.relevant_paragraph}</p>}<p className="mt-2 whitespace-pre-line">{primary.paragraph_text}</p><p className="mt-2 text-sm text-gray-600">{primary.paragraph_explanation}</p></> : r("noRelevantParagraph")}
      </Panel>
      <Panel title={r("supportingCitations")} t={t}>{(result.supporting_citations || []).map((item, index) => <CitationAuthority key={`${item.case_name}-${index}`} item={item} t={t} />)}</Panel>
      <Panel title={r("citationRelationship")} t={t}>{(result.citation_relationship || []).map((item) => <p key={item.case_name} className="border-t pt-2 mt-2"><b>{item.case_name}</b> · {item.year}: {item.description}</p>)}</Panel>
      {(result.citations || []).filter(c=>c.citation_relationship==="related").map(c=>
        <Panel key={c.citation} title={t("lawWorkspace.related")} t={t}>
          <CitationAuthority item={c} t={t}/><blockquote>{c.paragraph_text}</blockquote>
        </Panel>)}
      <Panel title={r("limitingAuthorities")} t={t}>{(result.limiting_authorities || []).length ? result.limiting_authorities.map((item, index) => <CitationAuthority key={`${item.case_name}-${index}`} item={item} t={t} />) : r("noLimitingAuthorities")}</Panel>
    </div>
  );
}

function CitationAuthority({ item, primary, t }) {
  const r = (key) => t(`lawyer.tools.results.${key}`);
  return (
    <article className={primary ? "" : "border-t pt-3 mt-3"}>
      <b>{item.case_name || item.citation}</b>
      <p className="text-sm">{item.display_court || item.court} · {item.year}{item.bench ? ` · ${r("bench")}: ${item.bench}` : ""} · {item.citation}</p>
      {!primary && <p className="mt-2 text-sm">{item.legal_principle}</p>}
      <Source source={item.source_citation} t={t} />
    </article>
  );
}

function ArgumentReport({ result, t }) {
  const classification = result.legal_classification || {};
  const strength = result.argument_strength || {};
  const r = (key) => t(`lawyer.tools.results.${key}`);

  return (
    <div className="space-y-4">
      <Panel title={r("argumentAnalysisReport")} t={t}><p>{result.argument_summary}</p></Panel>
      <Panel title={r("legalClassification")} t={t}>
        <p><b>{r("legalPrinciple")}:</b> {classification.legal_principle}</p>
        <p className="mt-2"><b>{r("legalArea")}:</b> {classification.legal_area}</p>
        <p className="mt-2"><b>{r("applicableProvisions")}:</b> {Array.isArray(classification.applicable_provisions) ? classification.applicable_provisions.join(", ") || r("notIdentifiedShort") : classification.applicable_provisions}</p>
      </Panel>
      <Panel title={r("supportingAuthorities")} t={t}>{(result.supporting_authorities || []).map((item, index) => (
        <article key={`${item.case_name || item.case}-${index}`} className="border-t pt-3 mt-3">
          <b>{item.case_name || item.case}</b>
          <p className="text-sm">{item.display_court || item.court} · {item.year} · {item.citation}</p>
          <p className="mt-2 text-sm"><b>{r("relevantParagraph")}:</b> ¶{item.relevant_paragraph.number}: {item.relevant_paragraph.text}</p>
          <p className="mt-2 text-sm"><b>{r("whyItSupports")}:</b> {item.why_supports}</p>
          <Source source={item.source_citation} t={t} />
        </article>
      ))}</Panel>
      <Panel title={r("legalReasoningLabel")} t={t}>{result.legal_reasoning}</Panel>
      <Panel title={r("possibleCounterArguments")} t={t}>{(result.counter_arguments || []).join(" ")}</Panel>
      <Panel title={r("counterStrategy")} t={t}>{(result.counter_strategy || []).join(" ")}</Panel>
      <Panel title={r("weaknessDetection")} t={t}>{(result.weakness_detection || result.weakness_analysis || []).join(" ")}</Panel>
      <Panel title={t("lawWorkspace.review")} t={t}>
        <p><b>{r("strongPoints")}:</b> {(strength.strong_points || []).join(" ")}</p>
        <p className="mt-2"><b>{r("weakPoints")}:</b> {(strength.weak_points || []).join(" ")}</p>
        <p className="mt-2"><b>{r("riskFactors")}:</b> {(strength.risk_factors || []).join(" ")}</p>
      </Panel>
      {(result.opposing_authorities || []).map((a,i) => <Panel key={i} title={a.case_name} t={t}>
        <p>{a.legal_principle || a.different_legal_position}</p><Source source={a.source_citation} t={t} />
      </Panel>)}
      <Panel title={r("courtSubmissionDraft")} t={t}>{result.court_submission_draft}</Panel>
    </div>
  );
}

function ResearchFilters({ filters, setFilters, t }) {
  const options = [
    ["court", "court", [["", "allCourts"], ["Supreme Court", "supremeCourt"], ["High Court", "highCourt"]], "courts"],
    ["legal_category", "legalCategory", [["", "allCategories"], ["Criminal Law", "criminalLaw"], ["Civil Law", "civilLaw"], ["Constitutional Law", "constitutionalLaw"], ["Family Law", "familyLaw"], ["Property Law", "propertyLaw"]], "legalCategories"],
    ["act", "act", [["", "allActs"], ["IPC", "ipc"], ["CrPC", "crpc"], ["Evidence Act", "evidenceAct"], ["Constitution", "constitution"], ["NDPS Act", "ndpsAct"], ["POCSO Act", "pocsAct"]], "acts"],
    ["year", "yearRange", [["", "allYears"], ["Before 2000", "before2000"], ["2000-2010", "2000to2010"], ["2010-2020", "2010to2020"], ["2020-Present", "2020toPresent"]], "yearRanges"],
  ];

  return (
    <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {options.map(([key, labelKey, values, group]) => (
        <label key={key} className="text-xs font-semibold text-navy-600">
          {t(`lawyer.tools.researchFilters.${labelKey}`)}
          {key === "year" ? (
            <select className="input-field mt-1 w-full" value={filters[key]} onChange={(event) => setFilters((current) => ({ ...current, [key]: event.target.value }))}>
              {values.map(([value, optionKey]) => <option key={value || optionKey} value={value}>{t(`lawyer.tools.${value ? group : "researchFilters"}.${optionKey}`)}</option>)}
            </select>
          ) : <>
            <input className="input-field mt-1 w-full" list={"research-" + key} value={filters[key]}
              onChange={(event) => setFilters((current) => ({ ...current, [key]: event.target.value }))} />
            <datalist id={"research-" + key}>{values.slice(1).map(([value, optionKey]) =>
              <option key={value} value={value}>{t(`lawyer.tools.${group}.${optionKey}`)}</option>)}</datalist>
          </>}
        </label>
      ))}
    </div>
  );
}

function AdvancedResults({ result, t }) {
  const summary = result.research_summary || {};
  const r = (key) => t(`lawyer.tools.results.${key}`);
  return (
    <div className="space-y-5">
      <RetrievalNotice result={result} t={t} />
      <Panel title={r("aiLegalSummary")} t={t}>
        <p><b>{r("legalIssue")}:</b> {summary.legal_issue}</p>
        <p className="mt-2"><b>{r("legalPosition")}:</b> {summary.legal_position}</p>
        <p className="mt-2"><b>{r("applicableLaws")}:</b> {summary.applicable_laws?.join(", ") || r("notIdentified")}</p>
      </Panel>
      <section className="space-y-4">{(result.relevant_judgments || []).map((item) => (
        <article className="card p-5" key={`${item.origin}-${item.id}`}>
          <div className="flex justify-between gap-4">
            <div><h3 className="font-bold text-navy-700">{item.display_title || item.case_name}</h3><p className="text-sm text-gray-500">{item.display_court || item.court} · {item.date || item.year}</p></div>
          </div>
          <p className="mt-2 text-xs text-gray-600">{[item.citation, item.category, item.origin && t("hybrid."+item.origin)].filter(Boolean).join(" | ")}</p>
          {item.legal_principle && <p className="mt-3 text-sm"><b>{r("legalPrinciple")}:</b> {item.legal_principle}</p>}
          <p className="mt-2 text-sm"><b>{r("whyRelevant")}:</b> {item.why_relevant || item.why_this_result?.join(" · ")}</p>
          <p className="mt-2 text-sm text-gray-700 whitespace-pre-line"><b>{r("importantParagraph")}:</b> {item.important_paragraph.number ? "¶" + item.important_paragraph.number + ": " : ""}{item.important_paragraph.text}</p>
          <Source source={item.source_citation} t={t} link={false} />
          {item.origin === "local" && Number.isSafeInteger(item.reader_id) && item.reader_id > 0 ? (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <Link className="btn-outline px-4 py-2" to={`/documents/${item.reader_id}/read`}>
                {item.has_full_text ? r("viewJudgment") : r("viewExcerpt")}
              </Link>
              {item.has_full_text && <Link className="btn-primary px-4 py-2" to={`/documents/${item.reader_id}/read?examine=1`}>
                {r("examine")}
              </Link>}
            </div>
          ) : item.origin === "live" && /^[1-9][0-9]*$/.test(String(item.source_citation?.indian_kanoon_id)) ? (
            <div className="mt-4 flex flex-wrap gap-3">
            <Link className="btn-outline px-4 py-2"
                  to={`/documents/ik-${item.source_citation.indian_kanoon_id}/read`}>
              {r("viewJudgment")}
            </Link>
            <Link className="btn-primary px-4 py-2" to={`/documents/ik-${item.source_citation.indian_kanoon_id}/read?examine=1`}>
              {r("examine")}
            </Link>
            </div>
          ) : <p role="status" className="mt-3 text-sm text-gray-600">{r("unavailable")}</p>}
        </article>
      ))}</section>
      <AuthoritySection title={r("supportingAuthorities")} items={result.supporting_authorities} supporting t={t} />
      <AuthoritySection title={r("opposingAuthorities")} items={result.opposing_authorities} t={t} />
      <AuthoritySection title={r("recommendedCitations")} items={result.recommended_citations} citations t={t} />
    </div>
  );
}

function AuthoritySection({ title, items = [], supporting, citations, t }) {
  const r = (key) => t(`lawyer.tools.results.${key}`);
  return (
    <Panel title={title} t={t}>
      {items.length ? items.map((item, index) => (
        <article key={`${item.case_name}-${index}`} className="border-t pt-3 mt-3">
          <b>{item.case_name}</b>
          <p className="text-sm">{item.display_court || item.court} · {item.year}</p>
          <p className="mt-2 text-sm">{supporting ? item.legal_principle : citations ? `${item.citation_strength}: ${item.reason}` : item.different_legal_position}</p>
          <p className="mt-2 text-sm text-gray-600">{supporting ? <>{r("importantParagraph")} {r("paragraph")} {item.important_paragraph.number ? "¶" + item.important_paragraph.number + ": " : ""}{item.important_paragraph.text}</> : !citations ? <>{r("reasonForDifference")}: {item.reason_for_difference}</> : <>{r("legalPrinciple")}: {item.legal_principle}</>}</p>
          <Source source={item.source_citation} t={t} />
        </article>
      )) : r("noAuthorities")}
    </Panel>
  );
}

function Panel({ title, children, t }) {
  return (
    <section className="card p-5">
      <h2 className="font-bold text-navy-700">{title}</h2>
      <div className="mt-2 whitespace-pre-line text-sm text-gray-700">{children || t("lawyer.tools.noExtractedInfo")}</div>
    </section>
  );
}
