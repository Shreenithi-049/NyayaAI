import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { useTranslation } from "react-i18next";
import { getLocalizedAuthError, updateLocalizedValidity } from "../utils/helpers";
import { Eye, EyeOff, AlertCircle, LogIn } from "lucide-react";

export default function LoginPage() {
  const { login, user, loading: authLoading } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user && !authLoading) navigate("/dashboard", { replace: true });
  }, [user, authLoading, navigate]);

  const handleChange = (e) =>
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(form.email, form.password);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getLocalizedAuthError(err, t));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="mb-8">
        <p className="section-label">{t("auth.secureAccess")}</p>
        <h2 className="text-3xl font-normal text-navy-800">{t("auth.welcomeBack")}</h2>
        <p className="text-gray-500 text-sm mt-1">{t("auth.signInToAccount")}</p>
      </div>

      {error && (
        <div className="mb-5 flex items-start gap-2.5 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
          <AlertCircle size={16} className="shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="login-email" className="block text-sm font-medium text-gray-700 mb-1.5">{t("auth.emailAddress")}</label>
          <input
            id="login-email"
            name="email"
            type="email"
            placeholder={t("auth.emailPlaceholder")}
            value={form.email}
            onChange={handleChange}
            onInvalid={(event) => updateLocalizedValidity(event, t)}
            onInput={(event) => updateLocalizedValidity(event, t)}
            required
            autoComplete="email"
            className="input-field"
          />
        </div>

        <div>
          <label htmlFor="login-password" className="block text-sm font-medium text-gray-700 mb-1.5">{t("auth.password")}</label>
          <div className="relative">
            <input
              id="login-password"
              name="password"
              type={showPassword ? "text" : "password"}
              placeholder={t("auth.passwordPlaceholder")}
              value={form.password}
              onChange={handleChange}
              onInvalid={(event) => updateLocalizedValidity(event, t)}
              onInput={(event) => updateLocalizedValidity(event, t)}
              required
              autoComplete="current-password"
              className="input-field pr-11"
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-navy-600 transition-colors"
              aria-label={t(showPassword ? "auth.hidePassword" : "auth.showPassword")}
              tabIndex={-1}
            >
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="btn-primary w-full py-3 rounded-xl mt-2"
        >
          {loading ? (
            <><span className="spinner" /> {t("auth.signingIn")}</>
          ) : (
            <><LogIn size={16} /> {t("common.signIn")}</>
          )}
        </button>
      </form>

      <div className="mt-6 pt-5 border-t border-gray-100 text-center">
        <p className="text-sm text-gray-500">
          {t("auth.noAccount")}{" "}
          <Link to="/register" className="text-navy-600 font-semibold hover:text-gold-500 transition-colors">
            {t("auth.createOne")}
          </Link>
        </p>
      </div>
    </>
  );
}
