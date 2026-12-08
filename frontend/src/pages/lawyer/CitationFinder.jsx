import { useTranslation } from "react-i18next";
import { LawyerToolPage } from "./LawyerResearchShared";
export default function CitationFinder() { const { t } = useTranslation(); return <LawyerToolPage type="citation" title={t("lawyer.tools.citation.title")} description={t("lawyer.tools.citation.description")} placeholder={t("lawyer.tools.citation.placeholder")}/>; }
