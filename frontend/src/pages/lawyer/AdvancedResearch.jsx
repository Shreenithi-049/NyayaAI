import { useTranslation } from "react-i18next";
import { LawyerToolPage } from "./LawyerResearchShared";
export default function AdvancedResearch() { const { t } = useTranslation(); return <LawyerToolPage type="advanced" title={t("lawyer.tools.advanced.title")} description={t("lawyer.tools.advanced.description")} placeholder={t("lawyer.tools.advanced.placeholder")}/>; }
