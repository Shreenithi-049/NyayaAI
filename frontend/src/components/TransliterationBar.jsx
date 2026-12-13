import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLanguage } from "../context/LanguageContext";
import { transliterateText } from "../services/transliterationService";
import { Languages, Check, X, Loader2, AlertCircle } from "lucide-react";

const LANG_TO_XLIT = { ta: "ta", hi: "hi" };

/**
 * TransliterationBar
 *
 * Renders a "Convert" button below a query input when the UI language is Tamil
 * or Hindi. On click it calls the backend IndicXlit endpoint, shows an editable
 * preview, and lets the user accept (replaces the query) or reject (discards).
 *
 * Props:
 *   query        {string}   — current raw input value
 *   onAccept     {fn}       — called with the accepted (transliterated) string
 *   inputRef     {ref}      — optional ref to focus the input after accept
 */
export default function TransliterationBar({ query, onAccept, inputRef, onPendingChange, disabled = false }) {
  const { t } = useTranslation();
  const { language } = useLanguage();

  const [preview, setPreview] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showPreview, setShowPreview] = useState(false);

  const targetLang = LANG_TO_XLIT[language];
  const pendingRequest = useRef(null);

  useEffect(() => () => {
    pendingRequest.current?.abort();
    onPendingChange?.(false);
  }, [onPendingChange]);

  // Only render for Tamil / Hindi UI language
  if (!targetLang) return null;

  const handleConvert = async () => {
    const text = query.trim();
    if (!text || disabled || loading) return;
    const controller = new AbortController();
    pendingRequest.current = controller;
    onPendingChange?.(true);
    setError("");
    setLoading(true);
    setShowPreview(false);
    try {
      const res = await transliterateText(text, targetLang, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setPreview(res.data.transliterated_text);
      setShowPreview(true);
    } catch (err) {
      if (controller.signal.aborted) return;
      const detail = err?.response?.data?.detail || err?.response?.data?.message;
      setError(detail || t("transliteration.error"));
      onPendingChange?.(false);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  const handleAccept = () => {
    onAccept(preview.trim());
    onPendingChange?.(false);
    setShowPreview(false);
    setPreview("");
    inputRef?.current?.focus();
  };

  const handleReject = () => {
    onPendingChange?.(false);
    setShowPreview(false);
    setPreview("");
    setError("");
  };

  const langLabel = language === "ta"
    ? t("transliteration.toTamil")
    : t("transliteration.toHindi");

  return (
    <div className="mt-2 space-y-2">
      {/* Convert trigger */}
      {!showPreview && (
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleConvert}
            disabled={disabled || loading || !query.trim()}
            className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border border-navy-200 text-navy-600 bg-navy-50 hover:bg-navy-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            title={t("transliteration.convertHint", { lang: langLabel })}
          >
            {loading
              ? <Loader2 size={13} className="animate-spin" />
              : <Languages size={13} />}
            {loading ? t("transliteration.converting") : t("transliteration.convert", { lang: langLabel })}
          </button>
          <span className="text-xs text-gray-400">{t("transliteration.hint")}</span>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-xs text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
          <AlertCircle size={13} className="shrink-0" />
          {error}
        </div>
      )}

      {/* Editable preview + accept / reject */}
      {showPreview && (
        <div className="rounded-xl border border-gold-300 bg-gold-50 p-3 space-y-2">
          <p className="text-xs font-semibold text-gold-700 uppercase tracking-wide">
            {t("transliteration.previewLabel")}
          </p>
          <textarea
            className="input-field w-full text-sm resize-none min-h-[2.5rem]"
            rows={2}
            value={preview}
            onChange={(e) => setPreview(e.target.value)}
            aria-label={t("transliteration.previewLabel")}
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleAccept}
              disabled={!preview.trim()}
              className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 transition-colors"
            >
              <Check size={13} />
              {t("transliteration.accept")}
            </button>
            <button
              type="button"
              onClick={handleReject}
              className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-100 transition-colors"
            >
              <X size={13} />
              {t("transliteration.reject")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
