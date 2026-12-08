import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { MODES_LIST } from "../config/modes";
import { useMode } from "../context/ModeContext";
import { useTranslation } from "react-i18next";
import { Scale, ChevronRight, CheckCircle } from "lucide-react";

const MODE_TRANSLATION_KEYS = {
  judicial: ["dashboard.judicialIntelligence", "dashboard.judicialDesc"],
  legal: ["dashboard.legalResearch", "dashboard.forLawyers"],
  investigation: ["nav.investigationIntelligence", "nav.investigationDescription"],
  citizen: ["dashboard.citizenLegalAssistance", "dashboard.citizenDesc"],
};

const FEATURE_TRANSLATION_KEYS = {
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

export default function ModeSelectionPage() {
  const [selectedMode, setSelectedMode] = useState(null);
  const navigate = useNavigate();
  const { switchMode } = useMode();
  const { t } = useTranslation();

  const handleModeSelect = (modeId) => {
    setSelectedMode(modeId);
    setTimeout(() => {
      switchMode(modeId);
      navigate("/dashboard");
    }, 500);
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Header */}
      <div className="bg-navy-600 py-6 border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gold-400 rounded-lg flex items-center justify-center">
              <Scale size={24} className="text-navy-700" strokeWidth={2.5} />
            </div>
            <div>
              <h1 className="text-white font-bold text-2xl tracking-tight">NyayaAI</h1>
              <p className="text-gold-400 text-sm font-semibold tracking-widest uppercase">{t("home.heroTitle")}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="text-center mb-12">
          <h2 className="text-4xl font-bold text-navy-900 mb-4">{t("modeSelection.chooseMode")}</h2>
          <p className="text-lg text-gray-600 max-w-2xl mx-auto">{t("modeSelection.chooseModeDesc")}</p>
        </div>

        {/* Mode Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {MODES_LIST.map((mode) => {
            const [modeNameKey, modeDescriptionKey] = MODE_TRANSLATION_KEYS[mode.id];
            const modeName = t(modeNameKey);
            return (
            <div
              key={mode.id}
              onClick={() => handleModeSelect(mode.id)}
              className={`
                relative group cursor-pointer
                bg-white rounded-2xl p-6
                border-2 transition-all duration-300
                hover:shadow-xl hover:-translate-y-1
                ${selectedMode === mode.id
                  ? `border-${mode.color}-400 shadow-lg`
                  : "border-gray-100 hover:border-gray-200"
                }
              `}
            >
              {selectedMode === mode.id && (
                <div className="absolute top-4 right-4">
                  <div className="w-6 h-6 bg-emerald-500 rounded-full flex items-center justify-center">
                    <CheckCircle size={14} className="text-white" />
                  </div>
                </div>
              )}

              <div className={`w-16 h-16 rounded-xl flex items-center justify-center mb-6 ${mode.bg} ${mode.accent}`}>
                <span className="text-4xl">{mode.icon}</span>
              </div>

              <h3 className="text-xl font-bold text-navy-900 mb-2">{modeName}</h3>
              <p className="text-gray-600 mb-6">{t(modeDescriptionKey)}</p>

              <div className="space-y-2 mb-6">
                {mode.features.slice(0, 3).map((feature) => {
                  const featureTranslationKeys = FEATURE_TRANSLATION_KEYS[feature.id];
                  return (
                    <div key={feature.id} className="flex items-center gap-2 text-sm">
                      <span className="text-gray-400">{feature.icon}</span>
                      <span className="text-gray-700">{featureTranslationKeys ? t(featureTranslationKeys[0]) : feature.name}</span>
                      {feature.status === "coming-soon" && (
                        <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">
                          {t("modeSelection.comingSoon")}
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className="flex items-center justify-between pt-4 border-t border-gray-100">
                <span className="text-sm font-medium text-navy-600">
                  {t("modeSelection.enterMode", { name: modeName })}
                </span>
                <div className={`
                  w-8 h-8 rounded-lg flex items-center justify-center
                  transition-colors duration-300
                  ${selectedMode === mode.id
                    ? `bg-${mode.color}-500 text-white`
                    : "bg-gray-100 text-gray-400 group-hover:bg-gray-200"
                  }
                `}>
                  <ChevronRight size={16} />
                </div>
              </div>
            </div>
            );
          })}
        </div>

        {/* Info Section */}
        <div className="mt-12 bg-blue-50 rounded-2xl p-6 border border-blue-100">
          <div className="flex items-start gap-4">
            <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center flex-shrink-0">
              <Scale size={20} className="text-blue-600" />
            </div>
            <div>
              <h4 className="font-semibold text-blue-900 mb-2">{t("modeSelection.allModesSamePlatform")}</h4>
              <p className="text-sm text-blue-800 leading-relaxed">{t("modeSelection.allModesSamePlatformDesc")}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="bg-navy-600 border-t border-white/10 py-6">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <p className="text-navy-400 text-xs text-center">{t("footer.copyright")}</p>
        </div>
      </div>
    </div>
  );
}
