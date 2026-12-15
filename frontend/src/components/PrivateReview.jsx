import { useTranslation } from "react-i18next";
import OutputLanguageControl from "./OutputLanguageControl";
import { useLocalizedOutput } from "../hooks/useLocalizedOutput";
import { DOCUMENT_DISPLAY_PROSE } from "../config/outputProse";
import DocumentIntelligence from "./DocumentIntelligence";
import { useLanguage } from "../context/LanguageContext";

const fields = [...DOCUMENT_DISPLAY_PROSE, "excerpt"];

export default function PrivateReview({ source }) {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const output = useLocalizedOutput(source, fields, true, undefined, true);
  const doc = output.data?.uploaded_document;
  if (!doc) return null;
  return <section className="card p-5 space-y-4" aria-live="polite">
    <OutputLanguageControl output={output} />
    <h2 className="font-bold text-navy-700">{doc.display_title || doc.title}</h2>
    <p className="text-sm">{t("privateReview.notice")}</p>
    {source.review_text && <DocumentIntelligence key={language} language={language} upload={source} />}
    {!!output.data.unreadable_pages?.length && <p className="text-amber-800">
      {t("privateReview.missing")} {output.data.unreadable_pages.join(", ")}
    </p>}
    <h3 className="font-semibold">{t("privateReview.passages")}</h3>
    <p className="whitespace-pre-line text-sm leading-relaxed">{doc.summary}</p>
    <h3 className="font-semibold">{t("privateReview.next")}</h3>
    {output.data.recommendations?.map(item => <div key={item.kind} className="rounded-lg bg-slate-50 p-4">
      <p>{t("privateReview." + item.kind)}</p>
      <blockquote className="text-sm mt-2 text-slate-600">[{item.page}] {item.excerpt}</blockquote>
    </div>)}
    <p className="text-xs">{t("citizen.caseAnalysisPage.disclaimer")}</p>
  </section>;
}
