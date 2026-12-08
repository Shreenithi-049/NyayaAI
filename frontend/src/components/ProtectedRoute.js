import { Navigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../hooks/useAuth";
import { hasModeAccess } from "../config/roles";

const MODE_TRANSLATION_KEYS = {
  judicial: "dashboard.judicialIntelligence",
  legal: "dashboard.legalResearch",
  investigation: "nav.investigationIntelligence",
  citizen: "dashboard.citizenLegalAssistance",
};

export default function ProtectedRoute({ children }) {
  const { t } = useTranslation();
  const { user, loading, mode } = useAuth();

  // Show loading state while checking authentication
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-navy-600"></div>
      </div>
    );
  }

  // Redirect to login if not authenticated
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.role === "POLICE") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="max-w-md text-center px-6">
          <h2 className="text-2xl font-bold text-navy-600 mb-3">{t("routeGuard.accessUnavailable")}</h2>
          <p className="text-gray-600 mb-6">{t("routeGuard.unavailableDescription")}</p>
          <a href="/login" className="btn-primary px-6 py-2.5 rounded-xl">{t("routeGuard.returnToSignIn")}</a>
        </div>
      </div>
    );
  }

  // Check if user has access to current mode
  if (mode && !hasModeAccess(user.role, mode.id)) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="max-w-md text-center px-6">
          <div className="w-20 h-20 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-6">
            <svg className="w-10 h-10 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
          </div>
          <h2 className="text-2xl font-bold text-navy-600 mb-3">{t("routeGuard.accessDenied")}</h2>
          <p className="text-gray-600 mb-6">
            {t("routeGuard.deniedDescription")}
          </p>
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-left mb-6">
            <p className="text-sm text-red-700">
              <strong>{t("routeGuard.permissionRequired")}</strong> {mode ? t(MODE_TRANSLATION_KEYS[mode.id], { defaultValue: mode.name }) : t("routeGuard.thisMode")}
            </p>
            <p className="text-sm text-red-700">
              <strong>{t("routeGuard.yourRole")}</strong> {t(`common.roles.${String(user.role).toLowerCase()}`, { defaultValue: user.role })}
            </p>
          </div>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <a href="/" className="btn-primary px-6 py-2.5 rounded-xl">
              {t("routeGuard.goToDashboard")}
            </a>
          </div>
        </div>
      </div>
    );
  }

  return children;
}
