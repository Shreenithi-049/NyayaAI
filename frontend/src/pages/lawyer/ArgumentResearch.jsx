import { useTranslation } from "react-i18next";
import { LawyerToolPage } from "./LawyerResearchShared";
export default function ArgumentResearch() { const { t } = useTranslation(); return <LawyerToolPage type="argument" title={t("lawyer.tools.argument.title")} description={t("lawyer.tools.argument.description")} placeholder={t("lawyer.tools.argument.placeholder")}/>; }
