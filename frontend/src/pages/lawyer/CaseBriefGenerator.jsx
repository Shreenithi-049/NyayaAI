import { useTranslation } from "react-i18next";
import { LawyerToolPage } from "./LawyerResearchShared";
export default function CaseBriefGenerator() { const { t } = useTranslation(); return <LawyerToolPage type="brief" title={t("lawyer.tools.brief.title")} description={t("lawyer.tools.brief.description")} placeholder={t("lawyer.tools.brief.placeholder")}/>; }
