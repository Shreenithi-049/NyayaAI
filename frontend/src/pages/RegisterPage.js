import { useState, useEffect } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useTranslation } from "react-i18next";
import { AlertCircle, UserPlus, User, Briefcase, Gavel } from "lucide-react";
import { getLocalizedAuthError, updateLocalizedValidity } from "../utils/helpers";

export default function RegisterPage() {
  const { user, loading: authLoading, register } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();

  useEffect(() => {
    if (user && !authLoading) navigate("/dashboard", { replace: true });
  }, [user, authLoading, navigate]);

  const ROLES = [
    { value: "CIVILIAN", labelKey: "auth.citizen",  icon: User,      descKey: "auth.generalPublic" },
    { value: "LAWYER",   labelKey: "auth.lawyer",   icon: Briefcase, descKey: "auth.legalPractitioner" },
    { value: "JUDGE",    labelKey: "auth.judge",    icon: Gavel,     descKey: "auth.judicialOfficer" },
  ];

  const [fullName, setFullName] = useState("");
  const [email, setEmail]       = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole]         = useState("CIVILIAN");
  const [error, setError]       = useState("");
  const [loading, setLoading]   = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const result = await register(fullName, email, password, role);
      sessionStorage.setItem("nyayaai_pending_email", email.trim().toLowerCase());
      navigate("/verify-otp", { replace: true, state: { maskedEmail: result.email } });
    } catch (err) {
      setError(getLocalizedAuthError(err, t));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="mb-8">
        <p className="section-label">{t("auth.joinNyayaAI")}</p>
        <h2 className="text-3xl font-normal text-navy-800">{t("auth.createAccount")}</h2>
        <p className="text-gray-500 text-sm mt-1">{t("auth.accessAIPowered")}</p>
      </div>

      {error && (
        <div className="mb-5 flex items-start gap-2.5 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
          <AlertCircle size={16} className="shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={submit} className="space-y-4">
        <div>
          <label htmlFor="register-name" className="block text-sm font-medium text-gray-700 mb-1.5">{t("auth.fullName")}</label>
          <input
            id="register-name"
            className="input-field"
            placeholder={t("auth.fullNamePlaceholder")}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            onInvalid={(event) => updateLocalizedValidity(event, t)}
            onInput={(event) => updateLocalizedValidity(event, t)}
            required
          />
        </div>

        <div>
          <label htmlFor="register-email" className="block text-sm font-medium text-gray-700 mb-1.5">{t("auth.emailAddress")}</label>
          <input
            id="register-email"
            className="input-field"
            type="email"
            placeholder={t("auth.emailPlaceholder")}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            onInvalid={(event) => updateLocalizedValidity(event, t)}
            onInput={(event) => updateLocalizedValidity(event, t)}
            required
          />
        </div>

        <div>
          <label htmlFor="register-password" className="block text-sm font-medium text-gray-700 mb-1.5">{t("auth.password")}</label>
          <input
            id="register-password"
            className="input-field"
            type="password"
            placeholder={t("auth.passwordCreatePlaceholder")}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            onInvalid={(event) => updateLocalizedValidity(event, t)}
            onInput={(event) => updateLocalizedValidity(event, t)}
            required
          />
        </div>

        {/* Role selector */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">{t("auth.iAmA")}</label>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {ROLES.map(({ value, labelKey, icon: Icon, descKey }) => (
              <button
                key={value}
                type="button"
                onClick={() => setRole(value)}
                className={`flex items-center gap-2.5 px-3 py-3 rounded-lg border text-left transition-all ${
                  role === value
                    ? "border-gold-500 bg-gold-50 text-navy-800 shadow-sm"
                    : "border-[#ded9ce] text-gray-600 hover:border-gold-300 hover:bg-[#fcfaf4]"
                }`}
              >
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                  role === value ? "bg-navy-600 text-white" : "bg-gray-100 text-gray-500"
                }`}>
                  <Icon size={15} />
                </div>
                <div>
                  <p className="text-xs font-semibold">{t(labelKey)}</p>
                  <p className="text-[10px] text-gray-400">{t(descKey)}</p>
                </div>
              </button>
            ))}
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="btn-primary w-full py-3 rounded-xl mt-1"
        >
          {loading ? (
            <><span className="spinner" /> {t("auth.creatingAccount")}</>
          ) : (
            <><UserPlus size={16} /> {t("auth.createAccount")}</>
          )}
        </button>
      </form>

      <div className="mt-6 pt-5 border-t border-gray-100 text-center">
        <p className="text-sm text-gray-500">
          {t("auth.alreadyHaveAccount")}{" "}
          <Link to="/login" className="text-navy-600 font-semibold hover:text-gold-500 transition-colors">
            {t("auth.signInArrow")}
          </Link>
        </p>
      </div>
    </>
  );
}
