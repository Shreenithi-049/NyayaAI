import { useMode } from "../context/ModeContext";
import { useTranslation } from "react-i18next";
import { CheckCircle } from "lucide-react";

const MODE_TRANSLATION_KEYS = {
  judicial: "dashboard.judicialIntelligence",
  legal: "dashboard.legalResearch",
  investigation: "nav.investigationIntelligence",
  citizen: "dashboard.citizenLegalAssistance",
};

export default function ModeSwitcher() {
  const { mode } = useMode();
  const { t } = useTranslation();
  const modeNameKey = MODE_TRANSLATION_KEYS[mode.id];

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium">
      <span className="text-lg">{mode.icon}</span>
      <span>{modeNameKey ? t(modeNameKey) : mode.name}</span>
      <CheckCircle size={14} className={`text-${mode.color}-400`} />
    </div>
  );
}
