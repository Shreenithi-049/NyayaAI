import { useState, useRef, useEffect } from "react";
import { Outlet, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useLanguage } from "../context/LanguageContext";
import { Scale, Shield, BookOpen, Gavel, Globe, ChevronDown } from "lucide-react";

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "ta", label: "தமிழ்" },
  { code: "hi", label: "हिन्दी" },
];

const TRUST_ITEMS_KEYS = [
  { icon: Gavel,    labelKey: "auth.supremeCourt",   subKey: "auth.landmarkJudgments" },
  { icon: BookOpen, labelKey: "auth.actsStatutes",   subKey: "auth.legalDocuments500" },
  { icon: Shield,   labelKey: "auth.securePrivate",  subKey: "auth.jwtSecured" },
];

export default function AuthLayout() {
  const { language, changeLanguage } = useLanguage();
  const { t } = useTranslation();
  const [langOpen, setLangOpen] = useState(false);
  const langRef = useRef(null);

  useEffect(() => {
    function handleOutside(e) {
      if (langRef.current && !langRef.current.contains(e.target)) setLangOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);
  return (
    <div className="min-h-screen flex bg-slate-50">

      {/* Left branding panel */}
      <div className="hidden lg:flex lg:w-[48%] flex-col justify-between px-12 py-12 relative overflow-hidden bg-navy-800" style={{ backgroundImage: "linear-gradient(135deg, rgba(9,20,34,.95), rgba(16,32,53,.82)), url('/assets/backgrounds/judicial-architecture-hero.png')", backgroundSize: "cover", backgroundPosition: "center" }}>

        {/* Decorative circles */}
        <div className="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-white/5 pointer-events-none" />
        <div className="absolute -bottom-32 -left-16 w-96 h-96 rounded-full bg-white/5 pointer-events-none" />
        <div className="absolute top-1/2 right-8 w-40 h-40 rounded-full bg-gold-400/10 pointer-events-none" />

        {/* Logo */}
        <Link to="/" className="flex items-center gap-3 relative z-10">
          <div className="w-11 h-11 bg-gold-400 rounded-xl flex items-center justify-center shadow-lg">
            <Scale size={22} className="text-navy-700" strokeWidth={2.5} />
          </div>
          <div>
            <span className="text-white font-bold text-xl tracking-tight">NyayaAI</span>
            <span className="block text-gold-400 text-[10px] font-semibold tracking-widest uppercase">{t("footer.legalIntelligencePlatform")}</span>
          </div>
        </Link>

        {/* Main copy */}
        <div className="relative z-10 space-y-6">
          <div>
            <p className="section-label text-gold-400">{t("auth.trustedByLegal")}</p>
            <h2 className="text-4xl font-normal text-white leading-[1.1] mt-2">
              {t("auth.empoweringCitizens")}
            </h2>
            <p className="text-navy-200 mt-4 leading-relaxed text-sm max-w-xs">
              {t("auth.aiDrivenResearch")}
            </p>
          </div>

          {/* Trust items */}
          <div className="space-y-3">
            {TRUST_ITEMS_KEYS.map(({ icon: Icon, labelKey, subKey }) => (
              <div key={labelKey} className="flex items-center gap-3 bg-white/8 rounded-xl px-4 py-3 border border-white/10">
                <div className="w-8 h-8 bg-gold-400/20 rounded-lg flex items-center justify-center shrink-0">
                  <Icon size={16} className="text-gold-400" />
                </div>
                <div>
                  <p className="text-white text-sm font-semibold">{t(labelKey)}</p>
                  <p className="text-navy-300 text-xs">{t(subKey)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom note */}
        <p className="text-navy-400 text-xs relative z-10">{t("auth.copyright")}</p>
      </div>

      {/* Right form panel */}
      <div className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-md">

          {/* Language switcher - top right of form panel */}
          <div className="flex justify-end mb-4" ref={langRef}>
            <div className="relative">
              <button
                onClick={() => setLangOpen((v) => !v)}
                onKeyDown={(e) => e.key === "Escape" && setLangOpen(false)}
                aria-haspopup="listbox"
                aria-expanded={langOpen}
                aria-label={t("language.selectLanguage")}
                className="flex items-center gap-1.5 bg-white border border-gray-200 hover:border-navy-300 text-navy-600 text-xs font-semibold px-3 py-1.5 rounded-lg shadow-sm transition-all"
              >
                <Globe size={13} className="text-gold-500" />
                <span>{LANGUAGES.find((l) => l.code === language)?.label ?? "English"}</span>
                <ChevronDown size={11} className={`text-gray-400 transition-transform ${langOpen ? "rotate-180" : ""}`} />
              </button>
              {langOpen && (
                <ul
                  role="listbox"
                  aria-label={t("language.selectLanguage")}
                  className="absolute right-0 mt-1.5 w-32 bg-white rounded-xl shadow-card-hover border border-gray-100 py-1 z-50"
                >
                  {LANGUAGES.map(({ code, label }) => (
                    <li key={code} role="option" aria-selected={language === code}>
                      <button
                        onClick={() => { changeLanguage(code); setLangOpen(false); }}
                        className={`w-full flex items-center justify-between px-3 py-2 text-sm transition-colors ${
                          language === code
                            ? "text-navy-700 font-bold bg-gold-50"
                            : "text-gray-600 hover:bg-gray-50 font-medium"
                        }`}
                      >
                        <span>{label}</span>
                        {language === code && <span className="w-1.5 h-1.5 rounded-full bg-gold-400" />}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Mobile logo */}
          <div className="lg:hidden text-center mb-8">
            <Link to="/" className="inline-flex items-center gap-2.5">
              <div className="w-9 h-9 bg-navy-600 rounded-xl flex items-center justify-center">
                <Scale size={18} className="text-gold-400" strokeWidth={2.5} />
              </div>
              <div className="text-left">
                <span className="block text-navy-600 font-bold text-lg">NyayaAI</span>
                <span className="block text-gold-500 text-[10px] font-semibold tracking-widest uppercase">{t("footer.legalIntelligencePlatform")}</span>
              </div>
            </Link>
          </div>

          <div className="bg-white rounded-2xl shadow-card-hover border border-[#e8e4da] p-8 sm:p-10 page-enter">
            <Outlet />
          </div>

          <p className="text-center text-xs text-gray-400 mt-5">{t("auth.copyright")}</p>
        </div>
      </div>
    </div>
  );
}
