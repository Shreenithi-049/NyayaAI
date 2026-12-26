import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useMode } from "../context/ModeContext";
import { useTranslation } from "react-i18next";
import { recentResearch } from "../services/lawyerService";
import { getDashboard } from "../services/dashboardService";
import {
  BookOpen, Search, Brain, CheckCircle, Users,
  ArrowRight, LayoutDashboard, MessageCircle, Scale, FileText
} from "lucide-react";

const ROLE_COLORS = {
  ADMIN:    "bg-red-100 text-red-700",
  JUDGE:    "bg-purple-100 text-purple-700",
  LAWYER:   "bg-blue-100 text-blue-700",
  POLICE:   "bg-orange-100 text-orange-700",
  CIVILIAN: "bg-emerald-100 text-emerald-700",
};

function StatCard({ icon: Icon, label, value, sub, color }) {
  return (
    <div className="card p-5">
      <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-4 ${color}`}>
        <Icon size={18} strokeWidth={2} />
      </div>
      <p className="text-2xl font-bold text-navy-600">{value}</p>
      <p className="text-sm font-semibold text-gray-700 mt-0.5">{label}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  );
}

function ActionCard({ icon: Icon, title, desc, path, color }) {
  return (
    <Link to={path} className="card p-5 flex items-start gap-4 group hover:border-gold-400">
      <div className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${color}`}>
        <Icon size={20} strokeWidth={2} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-navy-600 group-hover:text-gold-500 transition-colors">{title}</p>
        <p className="text-sm text-gray-500 mt-1 leading-relaxed">{desc}</p>
      </div>
      <ArrowRight size={16} className="text-gray-300 group-hover:text-gold-400 transition-colors shrink-0 mt-1" />
    </Link>
  );
}

const DASHBOARD_FEATURE_KEYS = {
  "Search Legal Information": "dashboard.serverFeatures.searchLegalInformation",
  "View Acts and Rights": "dashboard.serverFeatures.viewActsAndRights",
  "Understand Legal Terms": "dashboard.serverFeatures.understandLegalTerms",
  "Legal Case Search": "dashboard.serverFeatures.legalCaseSearch",
  "Precedent Research": "dashboard.serverFeatures.precedentResearch",
  "Decision Support": "dashboard.serverFeatures.decisionSupport",
  "Save Important Cases": "dashboard.serverFeatures.saveImportantCases",
  "View Case Information": "dashboard.serverFeatures.viewCaseInformation",
  "Review Similar Judgments": "dashboard.serverFeatures.reviewSimilarJudgments",
  "Access Legal Principles": "dashboard.serverFeatures.accessLegalPrinciples",
  "Search Relevant Laws": "dashboard.serverFeatures.searchRelevantLaws",
  "Find Previous Cases": "dashboard.serverFeatures.findPreviousCases",
  "View Legal Sections": "dashboard.serverFeatures.viewLegalSections",
  "Upload Documents": "dashboard.serverFeatures.uploadDocuments",
  "Manage Legal Repository": "dashboard.serverFeatures.manageLegalRepository",
  "View Statistics": "dashboard.serverFeatures.viewStatistics",
  "Manage Users": "dashboard.serverFeatures.manageUsers",
};

const MODE_FEATURE_TRANSLATION_KEYS = {
  "judge-comparison": ["judge.compareJudgments", "judge.compareJudgmentsDesc"],
  "judge-precedents": ["judge.analyzePrecedents", "judge.analyzePrecedentsDesc"],
  "judge-reasoning": ["judge.extractLegalReasoning", "judge.extractLegalReasoningDesc"],
  "judge-synthesis": ["judge.synthesizeCaseLaw", "judge.synthesizeCaseLawDesc"],
  "legal-research": ["nav.legalResearch", "lawyer.advancedResearchDesc"],
  "judgment-analysis": ["nav.judgmentAnalysis", "nav.judgmentAnalysisDesc"],
  "legal-reasoning": ["judge.legalReasoning", "judge.extractLegalReasoningDesc"],
  "legal-trends": ["nav.legalTrends", "nav.legalTrendsDesc"],
  "advanced-research": ["lawyer.advancedResearch", "lawyer.advancedResearchDesc"],
  "argument-research": ["lawyer.argumentResearch", "lawyer.argumentResearchDesc"],
  "citation-finder": ["lawyer.citationFinder", "lawyer.citationFinderDesc"],
  "case-brief-generation": ["lawyer.caseBriefGeneration", "lawyer.caseBriefGenerationDesc"],
  "criminal-case-research": ["nav.criminalCaseResearch", "nav.criminalCaseResearchDesc"],
  "legal-provisions": ["nav.legalProvisions", "nav.legalProvisionsDesc"],
  "fir-analysis": ["nav.firAnalysis", "nav.firAnalysisDesc"],
  "investigation-guide": ["nav.investigationGuide", "nav.investigationGuideDesc"],
  "evidence-research": ["nav.evidenceResearch", "nav.evidenceResearchDesc"],
  "timeline-analyzer": ["nav.timelineAnalyzer", "nav.timelineAnalyzerDesc"],
  "citizen-ask-question": ["citizen.askQuestion", "citizen.askQuestionDesc"],
  "citizen-legal-research": ["citizen.legalResearch", "citizen.legalResearchDesc"],
  "citizen-legal-repository": ["citizen.legalRepository", "citizen.legalRepositoryDesc"],
  "citizen-case-analysis": ["citizen.caseAnalysis", "citizen.caseAnalysisDesc"],
  "citizen-find-lawyer": ["citizen.findLawyer", "citizen.findLawyerDesc"],
};

function FeatureChip({ feature, t }) {
  const featureKey = DASHBOARD_FEATURE_KEYS[feature];
  return (
    <div className="flex items-center gap-2 bg-navy-50 border border-navy-100 rounded-xl px-4 py-3">
      <CheckCircle size={15} className="text-emerald-500 shrink-0" />
      <span className="text-sm text-navy-600 font-medium">{featureKey ? t(featureKey) : feature}</span>
    </div>
  );
}

const FEATURE_ICONS = {
  'citizen-ask-question': MessageCircle,
  'citizen-legal-research': Search,
  'citizen-legal-repository': BookOpen,
  'citizen-case-analysis': FileText,
  'citizen-legal-draft-generator': FileText,
  'judge-comparison': Scale,
  'judge-precedents': Search,
  'judge-reasoning': Brain,
  'judge-synthesis': BookOpen,
};

function getFeatureIcon(featureId) { return FEATURE_ICONS[featureId] || Search; }

function getFeatureColor(featureId) {
  const colors = {
    'citizen-ask-question': 'bg-emerald-50 text-emerald-600',
    'citizen-legal-research': 'bg-blue-50 text-blue-600',
    'citizen-legal-repository': 'bg-purple-50 text-purple-600',
    'citizen-case-analysis': 'bg-amber-50 text-amber-600',
    'citizen-legal-draft-generator': 'bg-gold-50 text-gold-700',
    'judge-comparison': 'bg-purple-50 text-purple-600',
    'judge-precedents': 'bg-blue-50 text-blue-600',
    'judge-reasoning': 'bg-amber-50 text-amber-600',
    'judge-synthesis': 'bg-emerald-50 text-emerald-600',
  };
  return colors[featureId] || 'bg-blue-50 text-blue-600';
}

function DocumentActions({ citizen = false }) {
  const { t } = useTranslation();
  return <div className="flex flex-wrap gap-3 mb-4">
    <Link className="btn-outline px-4 py-2" to={citizen ? "/citizen/legal-repository" : "/repository"}>
      {t("lawyer.tools.results.browse")}
    </Link>
    <Link className="btn-primary px-4 py-2" to="/examine-pdf">{t("lawyer.tools.results.privatePdf")}</Link>
  </div>;
}

function LawyerDashboard({ user, mode }) {
  const { t } = useTranslation();
  const [recent, setRecent] = useState([]);
  useEffect(() => {
    let active = true;
    recentResearch().then(({ data }) => {
      if (active && Array.isArray(data)) setRecent(data);
    }).catch(() => { if (active) setRecent(null); });
    return () => { active = false; };
  }, [user?.id]);
  const lawyerRole = t("common.roles.lawyer");
  const lawyerActions = [
    { title: t("lawyer.advancedResearch"),    desc: t("lawyer.advancedResearchDesc"),    path: "/lawyer/advanced-research",    icon: Search,   color: "bg-blue-50 text-blue-600" },
    { title: t("lawyer.argumentResearch"),    desc: t("lawyer.argumentResearchDesc"),    path: "/lawyer/argument-research",    icon: Brain,    color: "bg-amber-50 text-amber-600" },
    { title: t("lawyer.citationFinder"),      desc: t("lawyer.citationFinderDesc"),      path: "/lawyer/citation-finder",      icon: Scale,    color: "bg-purple-50 text-purple-600" },
    { title: t("lawWorkspace.assistant"), desc: t("dashboard.forLawyers"), path: "/citizen/ask-question", icon: Brain, color: "bg-indigo-50 text-indigo-600" },
    { title: t("lawWorkspace.title"), desc: t("lawyer.caseBriefGenerationDesc"), path: "/lawyer/case-brief-generation", icon: FileText, color: "bg-emerald-50 text-emerald-600" },
  ];
  return (
    <div className="space-y-8">
      <div className="nyaya-hero min-h-[260px] sm:h-[296px] p-7 sm:p-9 flex flex-col justify-center items-start gap-5 text-left">
        <div className="absolute -right-10 -top-10 w-48 h-48 rounded-full bg-white/5 pointer-events-none" />
        <div className="absolute right-20 bottom-0 w-32 h-32 rounded-full bg-white/5 pointer-events-none" />
        <div className="relative z-10 text-left">
          <div className="flex items-center gap-2 mb-2">
            <LayoutDashboard size={16} className="text-gold-400" />
            <span className="text-gold-400 text-xs font-semibold uppercase tracking-widest">{t("dashboard.lawyerDashboard")}</span>
          </div>
          <h1 className="text-2xl font-bold text-white">{t("dashboard.welcomeBack", { name: user?.fullName })}</h1>
          <p className="text-navy-200 text-sm mt-1">{t("dashboard.aiPoweredAssistant")}</p>
        </div>
        <span className="badge bg-blue-100 text-blue-700 text-sm px-4 py-2 font-bold relative z-10 self-start">{lawyerRole}</span>
      </div>
      <div className="bg-[#f0ede4] border border-[#e2dccd] rounded-xl p-5">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-gold-100">
            <span className="text-2xl">{mode.icon}</span>
          </div>
          <div className="flex-1">
            <h3 className="font-semibold text-navy-900">{t("dashboard.legalResearch")}</h3>
            <p className="text-sm text-navy-700 mt-1">{t("dashboard.forLawyers")}</p>
          </div>
        </div>
      </div>
      <div>
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">{t("common.overview")}</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard icon={BookOpen} label={t("common.legalDocuments")}  value={t("common.hybrid")} sub={t("common.discoverySources")}   color="bg-blue-50 text-blue-600" />
          <StatCard icon={Users}    label={t("common.role")}            value={lawyerRole}        sub={t("common.role")}                color="bg-purple-50 text-purple-600" />
          <StatCard icon={Search}   label={t("common.research")}        value={t("common.active")} sub={t("common.caseSearchEnabled")} color="bg-emerald-50 text-emerald-600" />
          <StatCard icon={Brain}    label={t("common.aiSupport")}       value={t("common.ready")}  sub={t("common.decisionAssistance")} color="bg-amber-50 text-amber-600" />
        </div>
      </div>
      <div>
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">{t("common.quickActions")}</h2>
        <DocumentActions />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {lawyerActions.map((action) => <ActionCard key={action.title} {...action} />)}
        </div>
        <div className="mt-6 space-y-2">
          {recent === null && <p role="status">{t("lawyer.tools.requestFailed")}</p>}
          {recent?.length > 0 && <h2 className="font-semibold">{t("lawWorkspace.recent")}</h2>}
          {recent?.map(({ type, created }, index) => {
            const action = lawyerActions[{ADVANCED_RESEARCH:0,ARGUMENT_RESEARCH:1,CITATION_FINDER:2,CASE_BRIEF:4}[type]];
            return action && <Link key={index} to={action.path} className="card flex justify-between gap-3 p-3 text-sm">
              <span>{action.title}</span><time dateTime={created}>{new Date(created).toLocaleDateString()}</time>
            </Link>;
          })}
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { mode } = useMode();
  const { t } = useTranslation();
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const role = (() => { try { return JSON.parse(localStorage.getItem("user"))?.role || "CIVILIAN"; } catch { return "CIVILIAN"; } })();
    getDashboard()
      .then((r) => setDashboard(r.data))
      .catch(() => setDashboard({ role, dashboard_name: "Dashboard", features: [] }))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 gap-4">
        <div className="w-10 h-10 border-2 border-navy-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-gray-500 text-sm">{t("dashboard.loadingDashboard")}</p>
      </div>
    );
  }

  const roleColor = ROLE_COLORS[dashboard.role] || "bg-gray-100 text-gray-700";
  const roleLabel = t(`common.roles.${String(dashboard.role).toLowerCase()}`, { defaultValue: dashboard.role });

  const JUDGE_ACTIONS = [
    { id: 'judge-comparison', name: t("judge.compareJudgments"),      description: t("judge.compareJudgmentsDesc"),      path: '/judge/judgment-comparison' },
    { id: 'judge-precedents', name: t("judge.analyzePrecedents"),     description: t("judge.analyzePrecedentsDesc"),     path: '/judge/precedent-analysis' },
    { id: 'judge-reasoning',  name: t("judge.extractLegalReasoning"), description: t("judge.extractLegalReasoningDesc"), path: '/judge/legal-reasoning' },
    { id: 'judge-synthesis',  name: t("judge.synthesizeCaseLaw"),     description: t("judge.synthesizeCaseLawDesc"),     path: '/judge/case-law-synthesis' },
  ];

  const JUDGE_MODE = {
    id: 'judicial',
    name: t("dashboard.judicialIntelligence"),
    description: t("dashboard.judicialDesc"),
    icon: '⚖️',
  };

  const CIVILIAN_MODE = {
    id: 'civilian',
    name: t("dashboard.citizenLegalAssistance"),
    description: t("dashboard.citizenDesc"),
    icon: '⚖️',
  };

  const citizenActions = [
    { id: "citizen-ask-question",          name: t("citizen.askQuestion"),          description: t("citizen.askQuestionDesc"),          path: "/citizen/ask-question" },
    { id: "citizen-legal-research",        name: t("citizen.legalResearch"),        description: t("citizen.legalResearchDesc"),        path: "/citizen/legal-research" },
    { id: "citizen-legal-repository",      name: t("citizen.legalRepository"),      description: t("citizen.legalRepositoryDesc"),      path: "/citizen/legal-repository" },
    { id: "citizen-case-analysis",         name: t("citizen.caseAnalysis"),         description: t("citizen.caseAnalysisDesc"),         path: "/citizen/case-analysis" },
    { id: "citizen-find-lawyer",           name: t("citizen.findLawyer"),           description: t("citizen.findLawyerDesc"),           path: "/find-lawyer" },
    { id: "citizen-legal-draft-generator", name: t("citizen.legalDraftGenerator"), description: t("citizen.legalDraftGeneratorDesc"), path: "/citizen/legal-draft-generator" },
  ];

  const isJudge    = user?.role === "JUDGE";
  const isCivilian = user?.role === "CIVILIAN";
  const dashboardMode  = isJudge ? JUDGE_MODE : isCivilian ? CIVILIAN_MODE : mode;
  const quickActions = isJudge
    ? JUDGE_ACTIONS
    : isCivilian
    ? citizenActions
    : mode.features.slice(0, 4).map((feature) => {
        const translationKeys = MODE_FEATURE_TRANSLATION_KEYS[feature.id];
        return translationKeys
          ? { ...feature, name: t(translationKeys[0]), description: t(translationKeys[1]) }
          : feature;
      });

  if (user?.role === "LAWYER") return <LawyerDashboard user={user} mode={mode} />;

  return (
    <div className="space-y-8">

      {/* Welcome banner */}
      <div className="nyaya-hero min-h-[260px] sm:h-[296px] p-7 sm:p-9 flex flex-col justify-center items-start gap-5 text-left">
        <div className="absolute -right-10 -top-10 w-48 h-48 rounded-full bg-white/5 pointer-events-none" />
        <div className="absolute right-20 bottom-0 w-32 h-32 rounded-full bg-white/5 pointer-events-none" />
        <div className="relative z-10 text-left">
          <div className="flex items-center gap-2 mb-2">
            <LayoutDashboard size={16} className="text-gold-400" />
            <span className="text-gold-400 text-xs font-semibold uppercase tracking-widest">{t("common.dashboard")}</span>
          </div>
          <h1 className="text-2xl font-bold text-white">{t("dashboard.welcomeBack", { name: user?.fullName })}</h1>
          <p className="text-navy-200 text-sm mt-1">{user?.email}</p>
        </div>
        <span className={`badge ${roleColor} text-sm px-4 py-2 font-bold relative z-10 self-start`}>
          {roleLabel}
        </span>
      </div>

      {/* Civilian guidance card */}
      {isCivilian && (
        <div className="bg-[#f0ede4] border border-[#e2dccd] rounded-xl p-5">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-emerald-100">
              <span className="text-2xl">{dashboardMode.icon}</span>
            </div>
            <div className="flex-1">
              <h3 className="font-semibold text-navy-900">{dashboardMode.name}</h3>
              <p className="text-sm text-navy-700 mt-1">{dashboardMode.description}</p>
            </div>
          </div>
        </div>
      )}

      {/* Stats */}
      <div>
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">{t("common.overview")}</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard icon={BookOpen} label={t("common.legalDocuments")}  value={t("common.hybrid")} sub={t("common.discoverySources")}    color="bg-blue-50 text-blue-600" />
          <StatCard icon={Users}    label={t("common.role")}            value={roleLabel}                                            color="bg-purple-50 text-purple-600" />
          <StatCard icon={Search}   label={t("common.research")}        value={t("common.active")} sub={t("common.caseSearchEnabled")} color="bg-emerald-50 text-emerald-600" />
          <StatCard icon={Brain}    label={t("common.aiSupport")}       value={t("common.ready")}  sub={t("common.decisionAssistance")} color="bg-amber-50 text-amber-600" />
        </div>
      </div>

      {/* Quick actions */}
      <div>
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">{t("common.quickActions")}</h2>
        {(isCivilian || isJudge) && <DocumentActions citizen={isCivilian} />}
        <div role={isCivilian ? "navigation" : undefined} aria-label={isCivilian ? t("common.quickActions") : undefined}
          className={isCivilian ? "grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4" : "grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4"}>
          {quickActions.map((feature) => {
            const Icon  = getFeatureIcon(feature.id);
            const color = getFeatureColor(feature.id);
            return (
              <ActionCard
                key={feature.id}
                icon={Icon}
                title={feature.name}
                desc={feature.description}
                path={feature.path || "/research"}
                color={color}
              />
            );
          })}
        </div>
      </div>

      {/* Available features */}
      {dashboard.features?.length > 0 && (
        <div>
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">{t("common.availableFeatures")}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {dashboard.features.map((feature, i) => (
              <FeatureChip key={i} feature={feature} t={t} />
            ))}
          </div>
        </div>
      )}

      {/* Status */}
      <div className="flex items-start gap-3 bg-emerald-50 border border-emerald-200 rounded-2xl px-5 py-4">
        <CheckCircle size={18} className="text-emerald-600 shrink-0 mt-0.5" />
        <div>
          <p className="text-emerald-700 font-semibold text-sm">{t("dashboard.roleBased")}</p>
          <p className="text-emerald-600 text-xs mt-0.5">{t("dashboard.roleBasedDesc")}</p>
        </div>
      </div>

    </div>
  );
}
