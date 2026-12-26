import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useTranslation } from "react-i18next";
import {
  Search, BookOpen, Gavel, Shield, Brain,
  ArrowRight, CheckCircle, FileText, Scale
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
      <h3 className="font-sans font-semibold text-navy-600 mb-2 group-hover:text-gold-500 transition-colors">{title}</h3>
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
    <div className="space-y-6 lg:space-y-8">
      <section className="portal-banner -mx-4 sm:-mx-6 lg:-mx-8 px-5 py-10 sm:py-14 text-center">
        <div className="flex items-center justify-center gap-4 text-gold-700 mb-4" aria-hidden="true">
          <span className="w-16 border-t border-gold-400" />
          <Scale size={42} strokeWidth={1.5} />
          <span className="w-16 border-t border-gold-400" />
        </div>
        <h1 className="text-navy-900 text-3xl sm:text-5xl lg:text-6xl">
          {t("home.heroTitle")}
          <span className="block mt-2 text-navy-600 text-2xl sm:text-4xl">{t("home.heroTitleHighlight")}</span>
        </h1>
      </section>

      <section className="bg-gradient-to-r from-navy-800 to-navy-600 rounded-2xl shadow-md p-5 sm:p-8 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div>
          <div className="flex flex-wrap gap-x-5 gap-y-2 mb-3">
            {ROLES_KEYS.map(key => (
              <span key={key} className="inline-flex items-center gap-1.5 text-xs font-semibold text-gold-200">
                <CheckCircle size={14} />{t(key)}
              </span>
            ))}
          </div>
          <h2 className="font-sans font-bold text-xl xl:text-2xl text-white">{t("home.heroBadge")}</h2>
          <p className="mt-2 max-w-3xl text-navy-100 leading-relaxed">{t("home.heroDesc")}</p>
        </div>
        <div className="flex flex-col sm:flex-row lg:flex-col xl:flex-row gap-3 lg:max-w-[40%] shrink-0">
          <Link to="/register" className="btn-gold text-center">
            {t("home.startResearch")} <ArrowRight size={16} />
          </Link>
          <Link to="/login" className="btn-outline text-white border-white/40 bg-white/10 text-center">
            {t("common.signIn")}
          </Link>
        </div>
      </section>

      <section className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-5">
        {STATS.map(({ value, label }) => (
          <div key={label} className="card p-4 sm:p-6">
            <p className="text-xs sm:text-sm font-semibold uppercase tracking-wide text-gold-700">{label}</p>
            <p className="text-3xl font-extrabold text-navy-800 mt-2">{value}</p>
          </div>
        ))}
      </section>

      {/* Features */}
      <section>
        <div className="mb-5">
          <p className="section-label">{t("home.platformCapabilities")}</p>
          <h2 className="font-sans text-3xl font-bold text-navy-600">{t("home.everythingNeeded")}</h2>
          <p className="text-gray-500 mt-3 max-w-3xl text-sm">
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
