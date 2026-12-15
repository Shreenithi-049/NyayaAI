import { useState, useRef } from "react";
import { useTranslation } from "react-i18next";
import PrivateReview from "../../components/PrivateReview";
import { uploadDocument } from "../../services/documentService";
import {
  FileText, AlertCircle, CloudUpload,
  Brain, X
} from "lucide-react";

const CASE_TYPES = ["Civil", "Criminal", "Family", "Property", "Other"];

export default function CitizenCaseAnalysisPage() {
  const { t } = useTranslation();
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [caseType, setCaseType] = useState("");
  const [description, setDescription] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const processFile = (f) => {
    if (!f) return;
    if (f.type !== "application/pdf") { setError("citizen.caseAnalysisPage.errorPdfOnly"); return; }
    if (f.size > 50 * 1024 * 1024) { setError("citizen.caseAnalysisPage.errorMaxSize"); return; }
    setFile(f);
    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(""); setResult(null);
    if (!file) { setError("citizen.caseAnalysisPage.errorSelectPdf"); return; }
    if (!caseType) { setError("citizen.caseAnalysisPage.errorSelectCaseType"); return; }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", file.name.replace(".pdf", "").replaceAll("_", " "));
    formData.append("category", "JUDGMENT");
    formData.append("description", description);
    formData.append("tags", caseType);

    setLoading(true);
    try {
      const res = await uploadDocument(formData);
      setResult(res.data.data);
      setFile(null);
    } catch (err) {
      setError("citizen.caseAnalysisPage.analysisFailed");
    } finally {
      setLoading(false);
    }
  };

  if (result) {
    return (
      <div className="space-y-6">
        <div className="nyaya-hero p-7 sm:p-9">
          <div className="absolute -right-8 -top-8 w-40 h-40 rounded-full bg-white/5 pointer-events-none" />
          <div className="relative z-10">
            <div className="flex items-center gap-2 mb-2">
              <Brain size={15} className="text-navy-300" />
                <span className="text-navy-300 text-xs font-semibold uppercase tracking-widest">{t("citizen.caseAnalysisPage.title")}</span>
            </div>
            <h1 className="text-3xl font-normal text-white">{t("citizen.caseAnalysisPage.resultsTitle")}</h1>
            <p className="text-navy-200 text-sm mt-1">{t("privateReview.notice")}</p>
          </div>
        </div>
        <PrivateReview source={result} />
        <button
          onClick={() => { setResult(null); setFile(null); setCaseType(""); setDescription(""); }}
          className="btn-outline px-6 py-2.5 rounded-xl"
        >
          {t("citizen.caseAnalysisPage.analyseAnother")}
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="nyaya-hero p-7 sm:p-9">
        <div className="absolute -right-8 -top-8 w-40 h-40 rounded-full bg-white/5 pointer-events-none" />
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-2">
            <Brain size={15} className="text-navy-300" />
              <span className="text-navy-300 text-xs font-semibold uppercase tracking-widest">{t("citizen.caseAnalysisPage.title")}</span>
          </div>
          <h1 className="text-3xl font-normal text-white">{t("citizen.caseAnalysisPage.uploadTitle")}</h1>
          <p className="text-navy-200 text-sm mt-1">{t("privateReview.notice")}</p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
          <AlertCircle size={16} className="shrink-0 mt-0.5" />
          <span className="flex-1">{t(error)}</span>
          <button onClick={() => setError("")} aria-label={t("common.close")}><X size={14} /></button>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Step 1: Upload */}
        <div className="card p-6 space-y-4 border-gold-200/60">
          <div>
            <p className="text-xs font-bold text-emerald-600 uppercase tracking-widest">{t("citizen.caseAnalysisPage.step", { count: 1 })}</p>
            <h2 className="font-semibold text-navy-600 text-sm mt-0.5">{t("citizen.caseAnalysisPage.uploadStepTitle")}</h2>
            <p className="text-xs text-gray-400 mt-0.5">{t("citizen.caseAnalysisPage.uploadStepDescription")}</p>
          </div>
          <div
            role="button" tabIndex={0}
            aria-label={t("citizen.caseAnalysisPage.clickToBrowse")}
            onKeyDown={e => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current.click();
              }
            }}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); processFile(e.dataTransfer.files[0]); }}
            onClick={() => fileInputRef.current.click()}
            className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all ${
              dragging ? "border-emerald-400 bg-emerald-50"
              : file ? "border-emerald-400 bg-emerald-50"
              : "border-gray-200 hover:border-emerald-400 hover:bg-slate-50"
            }`}
          >
            <input ref={fileInputRef} type="file" accept=".pdf" hidden onChange={(e) => processFile(e.target.files[0])} />
            {file ? (
              <>
                <div className="w-12 h-12 bg-emerald-100 rounded-2xl flex items-center justify-center mx-auto mb-3">
                  <FileText size={22} className="text-emerald-600" />
                </div>
                <p className="font-semibold text-emerald-700 text-sm">{file.name}</p>
                <p className="text-xs text-gray-400 mt-1">{(file.size / 1024 / 1024).toFixed(2)} MB · {t("citizen.caseAnalysisPage.clickToChange")}</p>
              </>
            ) : (
              <>
                <div className="w-12 h-12 bg-navy-50 rounded-2xl flex items-center justify-center mx-auto mb-3">
                  <CloudUpload size={22} className="text-navy-400" />
                </div>
                <p className="text-sm text-gray-600"><span className="font-semibold text-navy-600">{t("citizen.caseAnalysisPage.clickToBrowse")}</span> {t("citizen.caseAnalysisPage.orDragDrop")}</p>
                <p className="text-xs text-gray-400 mt-1">{t("citizen.caseAnalysisPage.pdfOnlyMax")}</p>
              </>
            )}
          </div>
        </div>

        {/* Step 2: Details */}
        <div className="card p-6 space-y-4">
          <div>
            <p className="text-xs font-bold text-emerald-600 uppercase tracking-widest">{t("citizen.caseAnalysisPage.step", { count: 2 })}</p>
            <h2 className="font-semibold text-navy-600 text-sm mt-0.5">{t("citizen.caseAnalysisPage.caseDetails")}</h2>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-2">{t("citizen.caseAnalysisPage.caseType")} *</label>
            <div className="flex flex-wrap gap-2">
              {CASE_TYPES.map((type) => (
                <button
                  key={type}
                  type="button"
                  onClick={() => setCaseType(type)}
                  className={`px-4 py-2 rounded-xl border-2 text-xs font-medium transition-all ${
                    caseType === type
                      ? "border-emerald-600 bg-emerald-600 text-white"
                      : "border-gray-200 text-gray-600 hover:border-emerald-400"
                  }`}
                >
                  {t(`citizen.caseAnalysisPage.caseTypes.${type.toLowerCase()}`)}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1.5">{t("citizen.caseAnalysisPage.issueDescription")}</label>
            <textarea
              className="input-field resize-none text-sm"
              rows={3}
              placeholder={t("citizen.caseAnalysisPage.issuePlaceholder")}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
        </div>

        <button type="submit" disabled={loading} className="btn-primary w-full py-3.5 rounded-2xl text-base">
          {loading ? (
            <><span className="spinner" /> {t("citizen.caseAnalysisPage.analysingDocument")}</>
          ) : (
            <><Brain size={17} /> {t("citizen.caseAnalysisPage.analyseDocument")}</>
          )}
        </button>
      </form>
    </div>
  );
}
