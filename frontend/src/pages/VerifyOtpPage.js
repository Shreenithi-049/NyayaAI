import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowLeft, Mail } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useTranslation } from "react-i18next";
import * as authService from "../services/authService";
import { getLocalizedAuthError } from "../utils/helpers";

function maskEmail(email, fallback) {
  if (!email || !email.includes("@")) return fallback;
  const [local, domain] = email.split("@");
  return `${local.slice(0, 1)}${"*".repeat(Math.max(1, local.length - 1))}@${domain}`;
}

export default function VerifyOtpPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { verifyRegistration } = useAuth();
  const { t } = useTranslation();
  const inputs = useRef([]);
  const [email] = useState(() => sessionStorage.getItem("nyayaai_pending_email") || "");
  const [maskedEmail, setMaskedEmail] = useState(location.state?.maskedEmail || maskEmail(email, t("auth.emailAddress")));
  const [digits, setDigits] = useState(["", "", "", ""]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => { inputs.current[0]?.focus(); }, []);
  useEffect(() => {
    if (!cooldown) return undefined;
    const timer = window.setInterval(() => setCooldown((v) => Math.max(0, v - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const updateDigit = (index, value) => {
    const digit = value.replace(/\D/g, "").slice(-1);
    setDigits((cur) => cur.map((item, i) => i === index ? digit : item));
    if (digit && index < 3) inputs.current[index + 1]?.focus();
  };

  const handleKeyDown = (index, e) => {
    if (e.key === "Backspace" && !digits[index] && index > 0) inputs.current[index - 1]?.focus();
  };

  const handlePaste = (e) => {
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 4);
    if (!pasted) return;
    e.preventDefault();
    setDigits([0, 1, 2, 3].map((i) => pasted[i] || ""));
    inputs.current[Math.min(pasted.length, 4) - 1]?.focus();
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (!email) { setError(t("errors.noPendingEmail")); return; }
    const otp = digits.join("");
    if (!/^\d{4}$/.test(otp)) { setError(t("errors.invalidOtp")); return; }
    setLoading(true);
    try {
      await verifyRegistration(email, otp);
      sessionStorage.removeItem("nyayaai_pending_email");
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(getLocalizedAuthError(err, t));
    } finally { setLoading(false); }
  };

  const resend = async () => {
    if (!email || cooldown) return;
    setError("");
    setResending(true);
    try {
      const response = await authService.resendOtp(email);
      setMaskedEmail(response.data.data.email);
      setDigits(["", "", "", ""]);
      setCooldown(60);
      inputs.current[0]?.focus();
    } catch (err) { setError(getLocalizedAuthError(err, t)); }
    finally { setResending(false); }
  };

  if (!email) return (
    <div className="text-center py-6">
      <Mail size={32} className="mx-auto text-navy-600 mb-4" />
      <h2 className="text-3xl font-normal text-navy-800">{t("auth.noPendingVerification")}</h2>
      <p className="text-gray-500 text-sm mt-2 mb-6">{t("auth.noPendingVerificationDesc")}</p>
      <Link to="/register" className="btn-primary inline-flex px-5 py-2.5 rounded-xl">{t("auth.backToRegistration")}</Link>
    </div>
  );

  return (
    <>
      <div className="text-center mb-7">
        <div className="w-12 h-12 rounded-2xl bg-navy-50 text-navy-600 flex items-center justify-center mx-auto mb-4"><Mail size={22} /></div>
        <p className="section-label">{t("auth.emailVerification")}</p>
        <h2 className="text-3xl font-normal text-navy-800">{t("auth.verifyYourEmail")}</h2>
        <p className="text-gray-500 text-sm mt-2">{t("auth.sentVerificationCode")}</p>
        <p className="text-navy-600 font-semibold text-sm mt-1">{maskedEmail}</p>
      </div>

      {error && (
        <div className="mb-5 flex items-start gap-2.5 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
          <AlertCircle size={16} className="shrink-0 mt-0.5" /><span>{error}</span>
        </div>
      )}

      <form onSubmit={submit}>
        <div className="flex justify-center gap-3 mb-6" onPaste={handlePaste}>
          {digits.map((digit, index) => (
            <input
              key={index}
              ref={(el) => { inputs.current[index] = el; }}
              value={digit}
              onChange={(e) => updateDigit(index, e.target.value)}
              onKeyDown={(e) => handleKeyDown(index, e)}
              inputMode="numeric"
              pattern="[0-9]*"
              maxLength={1}
              aria-label={t("auth.verificationDigit", { count: index + 1 })}
              className="w-12 h-14 text-center text-xl font-bold text-navy-700 border border-[#ded9ce] rounded-lg bg-[#fffefb] focus:border-gold-500 focus:ring-4 focus:ring-gold-400/15 focus:outline-none"
            />
          ))}
        </div>
        <button type="submit" disabled={loading} className="btn-primary w-full py-3 rounded-xl">
          {loading ? <><span className="spinner" /> {t("auth.verifying")}</> : t("auth.verifyAndContinue")}
        </button>
      </form>

      <div className="text-center mt-6 space-y-3">
        <button
          type="button"
          onClick={resend}
          disabled={resending || cooldown > 0}
          className="text-sm font-semibold text-navy-600 disabled:text-gray-400"
        >
          {resending
            ? t("auth.sending")
            : cooldown
            ? t("auth.resendAvailableIn", { count: cooldown })
            : t("auth.resendOtp")}
        </button>
        <Link to="/register" className="flex items-center justify-center gap-1 text-sm text-gray-500 hover:text-navy-600">
          <ArrowLeft size={14} /> {t("auth.changeEmail")}
        </Link>
      </div>
    </>
  );
}
