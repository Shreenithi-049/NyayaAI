export function displayLegalTitle(original, translated, t) {
  if (!translated || translated === original) return original;
  return translated.replace(/^(section|article|rule|regulation|clause|schedule)\s+(\d+[A-Za-z]?(?:\(\w+\))*)(?=\s|$)/i,
    (_, kind, number) => t('legalSearchOutput.referenceKinds.' + kind.toLowerCase(), { number }));
}

export function SearchTranslationControls({ showOriginal, setShowOriginal, t }) {
  return (
    <div className="flex flex-wrap gap-2 text-xs" role="group" aria-label={t("legalSearchOutput.contentLanguage")}>
      <button type="button" className="btn-secondary px-3 py-1.5" aria-pressed={!showOriginal}
        onClick={() => setShowOriginal(false)}>{t("legalSearchOutput.translated")}</button>
      <button type="button" className="btn-secondary px-3 py-1.5" aria-pressed={showOriginal}
        onClick={() => setShowOriginal(true)}>{t("legalSearchOutput.original")}</button>
    </div>
  );
}

export function SearchTranslationStatus({ status, t }) {
  return status && (
    <p className="text-xs text-gray-500" role="status">{t(`legalSearchOutput.${status}`)}</p>
  );
}

export function searchDocumentType(item, t) {
  const type = item.display_document_type || item.document_type || (item.category === "ACT" ? "act" : "unclassified");
  return t(`legalSearchOutput.types.${type}`, { defaultValue: t("legalSearchOutput.types.unclassified") });
}
