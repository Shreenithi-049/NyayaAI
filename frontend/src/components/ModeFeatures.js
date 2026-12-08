import { useMode } from "../context/ModeContext";
import { useTranslation } from "react-i18next";
import { getAvailableFeatures, getComingSoonFeatures } from "../config/modes";
import ComingSoonCard from "./ComingSoonCard";
import { CheckCircle, ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

const MODE_TRANSLATION_KEYS = {
  judicial: "dashboard.judicialIntelligence",
  legal: "dashboard.legalResearch",
  investigation: "nav.investigationIntelligence",
  citizen: "dashboard.citizenLegalAssistance",
};

const FEATURE_TRANSLATION_KEYS = {
  "judge-comparison": ["judge.compareJudgments", "judge.compareJudgmentsDesc"],
  "judge-precedents": ["judge.analyzePrecedents", "judge.analyzePrecedentsDesc"],
  "judge-reasoning": ["judge.extractLegalReasoning", "judge.extractLegalReasoningDesc"],
  "judge-synthesis": ["judge.synthesizeCaseLaw", "judge.synthesizeCaseLawDesc"],
  "legal-research": ["nav.legalResearch", "research.page.description"],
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

export default function ModeFeatures() {
  const { mode } = useMode();
  const { t } = useTranslation();
  const availableFeatures = getAvailableFeatures(mode.id);
  const comingSoonFeatures = getComingSoonFeatures(mode.id);
  const modeNameKey = MODE_TRANSLATION_KEYS[mode.id];
  const modeName = modeNameKey ? t(modeNameKey) : mode.name;
  const translateFeature = (feature) => {
    const keys = FEATURE_TRANSLATION_KEYS[feature.id];
    return keys ? { ...feature, name: t(keys[0]), description: t(keys[1]) } : feature;
  };

  return (
    <div className="space-y-8">
      {/* Available Features */}
      {availableFeatures.length > 0 && (
        <div>
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">
            {t("modeFeatures.availableInMode", { mode: modeName })}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {availableFeatures.map((sourceFeature) => {
              const feature = translateFeature(sourceFeature);
              return (
              <div key={feature.id} className="card p-5 hover:border-gold-400 transition-colors">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 rounded-xl bg-blue-50 flex items-center justify-center flex-shrink-0">
                    <span className="text-2xl">{feature.icon}</span>
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="font-semibold text-navy-600">{feature.name}</h3>
                    <p className="text-sm text-gray-500 mt-1 leading-relaxed">{feature.description}</p>
                    {feature.path && (
                      <Link 
                        to={feature.path}
                        className="inline-flex items-center gap-1 text-sm text-blue-600 font-medium mt-2 hover:text-blue-700"
                      >
                        {t("modeFeatures.accessNow")} <ArrowRight size={14} />
                      </Link>
                    )}
                  </div>
                </div>
              </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Coming Soon Features */}
      {comingSoonFeatures.length > 0 && (
        <div>
          <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">
            {t("modeFeatures.comingSoonInMode", { mode: modeName })}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {comingSoonFeatures.map((sourceFeature) => {
              const feature = translateFeature(sourceFeature);
              return (
              <ComingSoonCard
                key={feature.id}
                title={feature.name}
                description={feature.description}
                icon={feature.icon}
              />
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
