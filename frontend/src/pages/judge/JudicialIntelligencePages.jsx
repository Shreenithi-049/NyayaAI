import { caseReaderId } from "../../utils/documentReader";
import KanoonAttribution from "../../components/KanoonAttribution";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import OutputLanguageControl from "../../components/OutputLanguageControl";
import { useLocalizedOutput } from "../../hooks/useLocalizedOutput";
import { JUDICIAL_REPORT_PROSE } from "../../config/outputProse";
import { AlertCircle, ArrowDown, BookOpen, Brain, GitBranch, Scale, Search } from "lucide-react";
import { analyzePrecedents, compareJudgments, getLegalReasoning, listJudgeJudgments, synthesizeCaseLaw } from "../../services/judgeService";

function Header({ icon: Icon, eyebrow, title, description }) {
  return (
    <div className="nyaya-hero p-7 sm:p-9 text-white">
      <div className="flex items-center gap-2 text-gold-300 text-[10px] font-bold uppercase tracking-[.18em]"><Icon size={15} />{eyebrow}</div>
      <h1 className="text-3xl font-normal mt-3">{title}</h1>
      <p className="text-navy-100 text-sm mt-2 max-w-2xl">{description}</p>
    </div>
  );
}

function Notice({ error }) {
  return error ? <div className="flex gap-2 bg-red-50 text-red-700 border border-red-200 rounded-xl p-4 text-sm"><AlertCircle size={16} />{error}</div> : null;
}

function Loader({ loading, t }) {
  return loading ? <div className="text-sm text-navy-600 animate-pulse">{t("judge.ui.loading")}</div> : null;
}

function JudgmentPicker({ label, value, onChange, t }) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState([]);
  const [submitted, setSubmitted] = useState("");
  const [warning, setWarning] = useState("");
  const [showAll, setShowAll] = useState(false);
  // The judicial endpoint assigns local-* keys to independently sourced court records.
  const browsed = useMemo(() => {
    if (submitted || showAll) return items;
    return items.filter(item => /^local-[1-9]\d*$/.test(item.id));
  }, [items, submitted, showAll]);
  const output = useLocalizedOutput(browsed, JUDICIAL_REPORT_PROSE);

  useEffect(() => {
    let active = true;
    listJudgeJudgments({query: submitted}).then(({data}) => {
      if (active) { setItems(data.data); setWarning(data.warnings?.[0] || ""); }
    }).catch(() => { if (active) { setItems([]); setWarning("sourceUnavailable"); } });
    return () => { active = false; };
  }, [submitted]);



  return (
    <div className="card p-5">
      <label className="block text-sm font-semibold text-navy-700 mb-2">{label}</label>
      <div className="relative">
        <Search size={16} className="absolute top-3 left-3 text-gray-400" />
        <input className="input-field pl-9" value={query} placeholder={t("judge.ui.comparison.searchPlaceholder")} onChange={(event) => setQuery(event.target.value)} onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); setSubmitted(query.trim()); } }} />
        <button type="button" className="btn-secondary mt-2" onClick={() => setSubmitted(query.trim())}>{t("common.search")}</button>
        {warning && <p role="status">{t("legalSearchOutput."+warning)}</p>}
      </div>
      {!submitted && items.some(item => /^\d+$/.test(item.id)) &&
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={showAll} onChange={event => {
            setShowAll(event.target.checked);
            if (!event.target.checked && /^\d+$/.test(value)) onChange("");
          }} />
          {t("hybrid.includeArchive")}
        </label>}
      {browsed.some(item => /^\d+$/.test(item.id)) && <KanoonAttribution />}
      <select className="input-field mt-3" value={value || ""} onChange={(event) => onChange(event.target.value)}>
        <option value="">{t("judge.ui.comparison.selectPlaceholder")}</option>
        {output.data.map((item) => <option key={item.id} value={item.id}>{item.display_title || item.title} · {item.display_court || item.court || t("judge.ui.courtUnavailable")} · {item.year || ""}</option>)}
      </select>
      {caseReaderId(value) && <a className="text-sm underline" target="_blank" rel="noreferrer"
        href={`/documents/${caseReaderId(value)}/read`}>{t("documentReader.open")}</a>}
      <OutputLanguageControl output={output} />
    </div>
  );
}

export function JudgeJudgmentComparisonPage() {
  const { t } = useTranslation();
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [sourceOutput, setResult] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, JUDICIAL_REPORT_PROSE);
  const result = localizedOutput.data;
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const compare = async () => {
    setLoading(true);
    setError("");
    try {
      setResult((await compareJudgments(a, b)).data.data);
    } catch {
      setError(t("judge.ui.comparisonFailed"));
    } finally {
      setLoading(false);
    }
  };

  const rows = result ? [
    ["caseName", result.judgment_a.case_title, result.judgment_b.case_title],
    ["court", result.judgment_a.court, result.judgment_b.court],
    ["year", result.judgment_a.year, result.judgment_b.year],
    ["judgeBench", result.judgment_a.bench, result.judgment_b.bench],
    ["actsSections", result.comparison.statutes.common_statutes?.join(", ") || "—", result.comparison.statutes.only_in_judgment_b?.join(", ") || "—"],
  ] : [];

  const comparisonSections = result ? [
    ["facts", result.comparison.facts],
    ["legalIssues", result.comparison.legal_issues],
    ["arguments", result.comparison.arguments],
    ["reasoning", result.comparison.reasoning],
    ["finalDecision", result.comparison.outcome],
  ] : [];

  return (
    <div className="space-y-6">
      <Header icon={Scale} eyebrow={t("judge.ui.eyebrow")} title={t("judge.ui.comparison.title")} description={t("judge.ui.comparison.description")} />
      <div className="grid md:grid-cols-2 gap-5">
        <JudgmentPicker label={t("judge.ui.comparison.judgmentA")} value={a} onChange={setA} t={t} />
        <JudgmentPicker label={t("judge.ui.comparison.judgmentB")} value={b} onChange={setB} t={t} />
      </div>
      <button className="btn-primary px-6 py-3 rounded-xl disabled:opacity-50" disabled={!a || !b || loading} onClick={compare}>{t("judge.ui.comparison.compare")}</button>
      <Loader loading={loading} t={t} />
      <Notice error={error} />
      <OutputLanguageControl output={localizedOutput} />
      {result && (
        <div className="space-y-5">
          <div className="card p-5">
            <p className="text-sm text-gray-500">{t("judge.ui.comparison.overallSimilarity")}</p>
            <p className="text-4xl font-bold text-gold-500">{result.overall_similarity}%</p>
          </div>
          <div className="card overflow-auto">
            <table className="w-full text-sm">
              <thead className="bg-navy-50 text-navy-700"><tr>
                <th className="p-3 text-left">{t("judge.ui.comparison.field")}</th>
                <th className="p-3 text-left">{t("judge.ui.comparison.judgmentA")}</th>
                <th className="p-3 text-left">{t("judge.ui.comparison.judgmentB")}</th>
              </tr></thead>
              <tbody>{rows.map(([key, valueA, valueB]) => (
                <tr key={key} className="border-t">
                  <td className="p-3 font-semibold">{t(`judge.ui.comparison.${key}`)}</td>
                  <td className="p-3">{valueA || "—"}</td>
                  <td className="p-3">{valueB || "—"}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          {comparisonSections.map(([key, data]) => (
            <div key={key} className="card p-5">
              <h2 className="font-bold text-navy-700">{t(`judge.ui.comparison.${key}`)}</h2>
              <div className="grid md:grid-cols-2 gap-4 mt-3 text-sm">
                <p>{data.judgment_a || t("judge.ui.noExtraction")}</p>
                <p>{data.judgment_b || t("judge.ui.noExtraction")}</p>
              </div>
              {data.common_elements && <p className="text-xs text-gray-500 mt-3">{t("judge.ui.comparison.commonElements")}: {data.common_elements.join(", ")}</p>}
              {data.relationship && <p className="text-xs text-gold-600 mt-3">{data.relationship}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function JudgePrecedentAnalysisPage() {
  const { t } = useTranslation();
  const [issue, setIssue] = useState("");
  const [sourceOutput, setResult] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, JUDICIAL_REPORT_PROSE);
  const result = localizedOutput.data;
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const run = async () => {
    setLoading(true);
    setError("");
    try {
      setResult((await analyzePrecedents(issue)).data.data);
    } catch {
      setError(t("judge.ui.precedentFailed"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <Header icon={GitBranch} eyebrow={t("judge.ui.eyebrow")} title={t("judge.ui.precedents.title")} description={t("judge.ui.precedents.description")} />
      <div className="card p-5 flex gap-3">
        <input className="input-field" value={issue} onChange={(event) => setIssue(event.target.value)} placeholder={t("judge.ui.precedents.issuePlaceholder")} />
        <button className="btn-primary px-5 rounded-xl" disabled={!issue || loading} onClick={run}>{t("judge.ui.precedents.analyze")}</button>
      </div>
      <Loader loading={loading} t={t} />
      <Notice error={error} />
      <OutputLanguageControl output={localizedOutput} />
      {result && (
        <>
          {result.warnings?.map(w => <p role="status" key={w}>{t("legalSearchOutput."+w)}</p>)}
          {result.precedents.some(item => item.external_id || /^\d+$/.test(item.doc_id)) && <KanoonAttribution />}
          {result.precedents.length ? <div className="grid gap-4">{result.precedents.map((precedent) => (
            <div className="card p-5" key={precedent.id}>
              <div className="flex justify-between gap-4">
                <div><h2 className="font-bold text-navy-700"><a className="underline" href={`/documents/${precedent.reader_id || caseReaderId(precedent.doc_id || precedent.external_id) || precedent.id}/read`}>{precedent.display_title || precedent.title}</a></h2><p className="text-sm text-gray-500">{precedent.display_court || precedent.court} · {precedent.year} · {precedent.citation}</p></div>
                <span className="badge bg-gold-50 text-gold-700">{precedent.relevance_score}% {t("judge.ui.precedents.relevance")}</span>
              </div>
              <p className="text-sm text-navy-600 mt-3">{precedent.ratio}</p>
              <div className="mt-3 text-xs font-semibold text-purple-700">{precedentLabel(t, precedent.citation_relationship)}</div>
            </div>
          ))}</div> : <div className="card p-5 text-sm text-gray-500">{t("judge.ui.precedents.noPrecedents")}</div>}
          <div className="card p-5">
            <h2 className="font-bold text-navy-700">{t("judge.ui.precedents.citationRelationships")}</h2>
            <p className="text-sm text-gray-600 mt-2">{result.citation_graph.edges.map((edge) => `${edge.source} → ${precedentLabel(t, edge.label)} → ${edge.target}`).slice(0, 12).join(" · ") || t("judge.ui.precedents.noCitationRelationship")}</p>
          </div>
        </>
      )}
    </div>
  );
}

const BINDING_LABELS = {
  "Binding precedent": "binding",
  "Persuasive precedent": "persuasive",
  "Distinguished precedent": "distinguishedPrecedent",
  "Overruled precedent": "overruledPrecedent",
};

function precedentLabel(t, value) {
  return t(`dashboardOutput.precedent.${BINDING_LABELS[value] || value}`, { defaultValue: value });
}

const REASONING_STAGE_KEYS = {
  facts: "facts",
  issue: "issues",
  issues: "issues",
  "legal issues": "issues",
  law: "law",
  "applicable law": "law",
  application: "application",
  "application of law": "application",
  conclusion: "conclusion",
  decision: "conclusion",
  "final decision": "conclusion",
};

export function JudgeLegalReasoningPage() {
  const { t } = useTranslation();
  const [id, setId] = useState("");
  const [sourceOutput, setResult] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, JUDICIAL_REPORT_PROSE);
  const result = localizedOutput.data;
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    setError("");
    try {
      setResult((await getLegalReasoning(id)).data.data);
    } catch {
      setError(t("judge.ui.reasoningFailed"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <Header icon={Brain} eyebrow={t("judge.ui.eyebrow")} title={t("judge.ui.reasoning.title")} description={t("judge.ui.reasoning.description")} />
      <div className="flex gap-3">
        <JudgmentPicker label={t("judge.ui.reasoning.selectJudgment")} value={id} onChange={setId} t={t} />
        <button className="btn-primary px-5 h-11 mt-10 rounded-xl" disabled={!id || loading} onClick={run}>{t("judge.ui.reasoning.extract")}</button>
      </div>
      <Loader loading={loading} t={t} />
      <Notice error={error} />
      <OutputLanguageControl output={localizedOutput} />
      {result && <div className="card p-6">
        <h2 className="font-bold text-navy-700 mb-5">{result.case.display_title || result.case.title}</h2>
        {result.flow.length ? result.flow.map((step, index) => {
          const normalizedStage = step.stage?.trim().toLowerCase();
          const stageKey = REASONING_STAGE_KEYS[normalizedStage];
          return (
            <div key={`${step.stage}-${index}`}>
              <div className="border border-navy-100 bg-navy-50 rounded-xl p-4">
                <p className="font-semibold text-navy-700">{stageKey ? t(`judge.ui.reasoningStages.${stageKey}`) : step.stage}</p>
                <p className="text-sm text-gray-600 mt-1 whitespace-pre-line">{step.content}</p>
              </div>
              {index < result.flow.length - 1 && <ArrowDown className="mx-auto text-gold-500 my-2" />}
            </div>
          );
        }) : <p className="text-sm text-gray-500">{t("judge.ui.reasoning.noSteps")}</p>}
      </div>}
    </div>
  );
}

export function JudgeCaseLawSynthesisPage() {
  const { t } = useTranslation();
  const [topic, setTopic] = useState("");
  const [sourceOutput, setResult] = useState(null);
  const localizedOutput = useLocalizedOutput(sourceOutput, JUDICIAL_REPORT_PROSE);
  const result = localizedOutput.data;
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    setError("");
    try {
      setResult((await synthesizeCaseLaw(topic)).data.data);
    } catch {
      setError(t("judge.ui.synthesisFailed"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <Header icon={BookOpen} eyebrow={t("judge.ui.eyebrow")} title={t("judge.ui.synthesis.title")} description={t("judge.ui.synthesis.description")} />
      <div className="card p-5 flex gap-3">
        <input className="input-field" value={topic} onChange={(event) => setTopic(event.target.value)} placeholder={t("judge.ui.synthesis.topicPlaceholder")} />
        <button className="btn-primary px-5 rounded-xl" disabled={!topic || loading} onClick={run}>{t("judge.ui.synthesis.synthesize")}</button>
      </div>
      <Loader loading={loading} t={t} />
      <Notice error={error} />
      <OutputLanguageControl output={localizedOutput} />
      {result && <div className="grid gap-5">
        <div className="card p-5">
          <h2 className="font-bold text-navy-700">{t("judge.ui.synthesis.evolution")}</h2>
          {result.timeline.length ? result.timeline.map((entry, index) => (
            <div className="mt-4 flex gap-3" key={`${entry.case}-${entry.year}-${index}`}>
              <div className="text-gold-600 font-bold">{entry.year || "—"}</div>
              <div><p className="font-semibold text-navy-700">{entry.case}</p><p className="text-sm text-gray-600">{entry.event}</p></div>
            </div>
          )) : <p className="mt-3 text-sm text-gray-500">{t("judge.ui.synthesis.noTimeline")}</p>}
        </div>
        <div className="card p-5">
          <h2 className="font-bold text-navy-700">{t("judge.ui.synthesis.commonPrinciples")}</h2>
          {result.common_legal_principles.length ? <ul className="list-disc ml-5 mt-3 text-sm text-gray-600 space-y-2">{result.common_legal_principles.map((principle, index) => <li key={`${principle}-${index}`}>{principle}</li>)}</ul> : <p className="mt-3 text-sm text-gray-500">{t("judge.ui.synthesis.noPrinciples")}</p>}
        </div>
        <div className="card p-5">
          <h2 className="font-bold text-navy-700">{t("judge.ui.synthesis.conflictingViews")}</h2>
          {result.conflicting_views.length ? <ul className="list-disc ml-5 mt-3 text-sm text-gray-600 space-y-2">{result.conflicting_views.map((view, index) => <li key={`${view}-${index}`}>{view}</li>)}</ul> : <p className="mt-3 text-sm text-gray-500">{t("judge.ui.synthesis.noConflictingViews")}</p>}
        </div>
        <div className="bg-gold-50 border border-gold-200 rounded-2xl p-5">
          <h2 className="font-bold text-navy-700">{t("judge.ui.synthesis.currentPosition")}</h2>
          <p className="text-sm text-navy-700 mt-2">{result.current_legal_position}</p>
        </div>
      </div>}
    </div>
  );
}