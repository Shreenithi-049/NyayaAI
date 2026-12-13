import { useTranslation } from "react-i18next";
import { SearchTranslationControls, SearchTranslationStatus } from "./SearchTranslationControls";

export default function OutputLanguageControl({ output }) {
  const { t } = useTranslation();
  if (!output.canTranslate) return null;
  return (
    <div className="space-y-2">
      <SearchTranslationControls showOriginal={output.showOriginal} setShowOriginal={output.setShowOriginal} t={t} />
      <SearchTranslationStatus status={output.status} t={t} />
      {output.status === "unavailable" && output.retry && (
        <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={output.retry}>
          {t("legalSearchOutput.retry")}
        </button>
      )}
      {output.hasTranslations && <p className="text-xs text-gray-500">{t("documentReader.unofficial")}</p>}
    </div>
  );
}
