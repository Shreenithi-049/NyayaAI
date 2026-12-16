import { useTranslation } from "react-i18next";

export function openCourt(doc) {
  const court = doc.source ? { dattam_supreme: "supreme", dattam_high: "high" }[doc.source] :
    /^https:\/\/indian-(supreme|high)-court-judgments\.s3\.ap-south-1\.amazonaws\.com\/data\/pdf\//.exec(doc.document_url || "")?.[1];
  return court && doc.document_url?.startsWith(
    `https://indian-${court}-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/`
  ) ? court : null;
}

export default function OpenCourtSource({ doc }) {
  const { t } = useTranslation();
  const court = openCourt(doc);
  if (!court) return null;
  return (
    <details className="text-xs leading-5 text-slate-600">
      <summary className="cursor-pointer">{t("documentReader.sourceInfo")}</summary>
      <a className="underline" href={doc.document_url} target="_blank" rel="noreferrer">
        {t("repoStats.publicPdf")}
      </a>{" · "}
      <a className="underline" href={`https://registry.opendata.aws/indian-${court}-court-judgments/`}
        target="_blank" rel="noreferrer">Dattam Labs / eCourts</a>{" · "}
      <a className="underline" href="https://creativecommons.org/licenses/by/4.0/"
        target="_blank" rel="noreferrer">CC BY 4.0</a>
    </details>
  );
}
