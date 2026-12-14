import { useTranslation } from "react-i18next";

export default function OpenCourtSource({ doc }) {
  const { t } = useTranslation();
  const court = { dattam_supreme: "supreme", dattam_high: "high" }[doc.source];
  if (!court || !doc.document_url?.startsWith(
    `https://indian-${court}-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/`
  )) return null;
  return (
    <p className="text-xs leading-5 text-slate-600">
      <a className="underline" href={doc.document_url} target="_blank" rel="noreferrer">
        {t("repoStats.publicPdf")}
      </a>{" · "}
      <a className="underline" href={`https://registry.opendata.aws/indian-${court}-court-judgments/`}
        target="_blank" rel="noreferrer">Dattam Labs / eCourts</a>{" · "}
      <a className="underline" href="https://creativecommons.org/licenses/by/4.0/"
        target="_blank" rel="noreferrer">CC BY 4.0</a>
    </p>
  );
}
