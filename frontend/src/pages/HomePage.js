import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useTranslation } from "react-i18next";
import {
  Search, BookOpen, Gavel, Shield, Brain,
  ArrowRight, CheckCircle, FileText, Zap
} from "lucide-react";

const ROLES_KEYS = ["auth.citizen", "auth.judge", "auth.lawyer"];

function FeatureCard({ icon: Icon, title, desc, badge, color }) {
  return (
    <div className="card p-6 group cursor-default">
      <div className="flex items-start justify-between mb-4">
        <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${color}`}>
          <Icon size={20} strokeWidth={2} />
        </div>
        <span className={`badge ${color} text-[10px]`}>{badge}</span>
      </div>
      <h3 className="font-semibold text-navy-600 mb-2 group-hover:text-gold-500 transition-colors">{title}</h3>
      <p className="text-sm text-gray-500 leading-relaxed">{desc}</p>
    </div>
  );
}

export default function HomePage() {
  const { user, loading } = useAuth();
  const { t } = useTranslation();

  if (!loading && user) return <Navigate to="/dashboard" replace />;

  const FEATURES = [
    { icon: Gavel,    title: t("home.features.supremeCourtTitle"),    desc: t("home.features.supremeCourtDesc"),    badge: t("home.features.supremeCourtBadge"),    color: "bg-blue-50 text-blue-600" },
    { icon: BookOpen, title: t("home.features.knowledgeRepoTitle"),   desc: t("home.features.knowledgeRepoDesc"),   badge: t("home.features.knowledgeRepoBadge"),   color: "bg-purple-50 text-purple-600" },
    { icon: Search,   title: t("home.features.caseResearchTitle"),    desc: t("home.features.caseResearchDesc"),    badge: t("home.features.caseResearchBadge"),    color: "bg-emerald-50 text-emerald-600" },
    { icon: Brain,    title: t("home.features.aiAssistantTitle"),     desc: t("home.features.aiAssistantDesc"),     badge: t("home.features.aiAssistantBadge"),     color: "bg-amber-50 text-amber-600" },
    { icon: FileText, title: t("home.features.caseDocTitle"),         desc: t("home.features.caseDocDesc"),         badge: t("home.features.caseDocBadge"),         color: "bg-rose-50 text-rose-600" },
    { icon: Shield,   title: t("home.features.secureWorkspaceTitle"), desc: t("home.features.secureWorkspaceDesc"), badge: t("home.features.secureWorkspaceBadge"), color: "bg-navy-50 text-navy-600" },
  ];

  const STATS = [
    { value: "500+", label: t("home.stats.legalDocuments") },
    { value: "4",    label: t("home.stats.userRoles") },
    { value: "AI",   label: t("home.stats.poweredSearch") },
    { value: "24/7", label: t("home.stats.availability") },
  ];

  return (
    <div className="space-y-20 py-4">

      {/* Hero */}
      <section className="nyaya-hero text-center max-w-6xl mx-auto px-6 sm:px-12 py-16 sm:py-20">
        <div className="inline-flex items-center gap-2 bg-white/10 border border-white/15 text-white text-xs font-semibold px-4 py-2 rounded-md mb-6">
          <Zap size={12} className="text-gold-300" />
          {t("home.heroBadge")}
        </div>

        <h1 className="text-4xl sm:text-5xl lg:text-6xl font-normal text-white leading-tight mb-6">
          {t("home.heroTitle")}<br />
          <span className="text-gold-300">{t("home.heroTitleHighlight")}</span>
        </h1>

        <p className="text-navy-100 text-lg leading-relaxed mb-10 max-w-2xl mx-auto">
          {t("home.heroDesc")}
        </p>

        <div className="flex flex-col sm:flex-row justify-center gap-3 mb-12">
          <Link to="/register" className="btn-primary text-base px-8 py-3 rounded-2xl">
            {t("home.startResearch")} <ArrowRight size={16} />
          </Link>
          <Link to="/login" className="btn-outline text-base px-8 py-3 rounded-2xl">
            {t("common.signIn")}
          </Link>
        </div>

        {/* Roles */}
        <div className="flex flex-wrap justify-center gap-2">
          {ROLES_KEYS.map((key) => (
            <span key={key} className="inline-flex items-center gap-1.5 text-xs text-white/85 bg-white/10 border border-white/15 px-3 py-1.5 rounded-md">
              <CheckCircle size={11} className="text-gold-300" />
              {t(key)}
            </span>
          ))}
        </div>
      </section>

      {/* Stats bar */}
      <section className="bg-navy-600 rounded-3xl px-8 py-8">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-center">
          {STATS.map(({ value, label }) => (
            <div key={label}>
              <p className="text-3xl font-bold text-gold-400">{value}</p>
              <p className="text-navy-200 text-sm mt-1">{label}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section>
        <div className="text-center mb-10">
          <p className="section-label">{t("home.platformCapabilities")}</p>
          <h2 className="text-3xl font-bold text-navy-600">{t("home.everythingNeeded")}</h2>
          <p className="text-gray-500 mt-3 max-w-xl mx-auto text-sm">
            {t("home.comprehensivePlatform")}
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {FEATURES.map((f) => <FeatureCard key={f.title} {...f} />)}
        </div>
      </section>

    </div>
  );
}
