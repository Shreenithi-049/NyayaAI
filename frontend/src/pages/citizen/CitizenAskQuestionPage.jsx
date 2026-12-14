import { useState, useRef, useEffect, useId } from "react";
import { useTranslation } from "react-i18next";
import { sendCitizenChat } from "../../services/citizenChatService";
import TransliterationBar from "../../components/TransliterationBar";
import { Scale, Send, AlertCircle, User, Bot, Building2 } from "lucide-react";

import { useLocalizedOutput } from "../../hooks/useLocalizedOutput";
import OutputLanguageControl from "../../components/OutputLanguageControl";

const SOURCE_FIELDS = ["display_title", "display_court", "excerpt"];

function AiMessage({ msg }) {
  const { t } = useTranslation();
  const output = useLocalizedOutput(msg.sources, SOURCE_FIELDS);
  const sourcePrefix = useId();
  const statusMessage = !msg.paragraphs?.length && msg.status
    ? t(`citizen.questionPage.chat${msg.status}`, { lng: msg.language })
    : null;
  return (
    <div className="flex gap-3">
      <div className="w-8 h-8 bg-navy-100 rounded-full flex items-center justify-center shrink-0 mt-1">
        <Bot size={15} className="text-navy-600" />
      </div>
      <div className="max-w-[85%] space-y-3">
        <div lang={msg.language} className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 text-sm text-gray-700 leading-relaxed shadow-sm whitespace-pre-line space-y-3">
          {msg.contentKey && t(msg.contentKey)}
          {statusMessage}
          {msg.paragraphs?.map((paragraph, index) => (
            <p key={index}>
              {paragraph.text}
              {[...new Set(paragraph.source_ids)].map((id) => (
                <a key={id} href={`#${sourcePrefix}-${id}`} className="ml-1 font-semibold underline">
                  [{id}]
                </a>
              ))}
            </p>
          ))}
        </div>
        {msg.sources?.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide px-1">{t("citizen.questionPage.relevantSources")}</p>
            <OutputLanguageControl output={output} />
            {output.data.map((s) => (
              <div key={s.id} id={`${sourcePrefix}-${s.id}`} className="bg-navy-50 border border-navy-100 rounded-xl px-3 py-2.5 text-xs space-y-1">
                <p className="font-semibold text-navy-700 leading-snug">
                  [{s.id}] {s.url ? (
                    <a href={s.url} target="_blank" rel="noreferrer" className="underline">{s.display_title || s.title}</a>
                  ) : s.display_title || s.title}
                </p>
                <div className="flex flex-wrap gap-2 text-gray-500">
                  {s.court && <span className="flex items-center gap-1"><Building2 size={10} />{s.display_court || s.court}</span>}
                  {s.citation && <span>{s.citation}</span>}
                </div>
                {s.excerpt && (
                  <details>
                    <summary className="cursor-pointer font-medium">{t("citizen.questionPage.chatExcerpt")}</summary>
                    <p className="mt-1 whitespace-pre-line text-gray-500">{s.excerpt}</p>
                  </details>
                )}
              </div>
            ))}
          </div>
        )}
        <p className="text-[10px] text-amber-600 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5 leading-relaxed">
          ⚠️ {t("citizen.questionPage.disclaimer")}
        </p>
      </div>
    </div>
  );
}

function UserMessage({ msg }) {
  return (
    <div className="flex justify-end gap-3">
      <div className="max-w-[75%] bg-emerald-600 text-white rounded-2xl rounded-tr-sm px-4 py-3 text-sm leading-relaxed">
        {msg.content}
      </div>
      <div className="w-8 h-8 bg-emerald-100 rounded-full flex items-center justify-center shrink-0 mt-1">
        <User size={15} className="text-emerald-600" />
      </div>
    </div>
  );
}

const INITIAL_MESSAGE = {
  role: "ai",
  contentKey: "citizen.questionPage.initialMessage",
  sources: [],
};

export default function CitizenAskQuestionPage() {
  const { t, i18n } = useTranslation();
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [history, setHistory] = useState([]);
  const [failedQuestion, setFailedQuestion] = useState("");
  const sending = useRef(false);
  const [input, setInput] = useState("");
  const [responseLanguage, setResponseLanguage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSend = async (retryQuestion) => {
    const question = retryQuestion || input.trim();
    if (!question || sending.current) return;
    sending.current = true;
    if (!retryQuestion) {
      setInput("");
      setMessages((prev) => [...prev, { role: "user", content: question }]);
    }
    setError("");
    setFailedQuestion("");
    setLoading(true);
    try {
      const locale = i18n.resolvedLanguage?.split("-")[0] || "en";
      const reply = await sendCitizenChat({
        question,
        history,
        locale,
        ...(responseLanguage && { response_language: responseLanguage }),
      });
      if (reply.status === "unavailable") {
        setError("citizen.questionPage.chatunavailable");
        setFailedQuestion(question);
        return;
      }
      setMessages((prev) => [...prev, { ...reply, role: "ai" }]);
      const content = reply.paragraphs.map((paragraph) => paragraph.text).join("\n\n")
        || t("citizen.questionPage.chatlimited", { lng: reply.language });
      setHistory((prev) => [
        ...prev,
        { role: "user", content: question.slice(0, 1500) },
        { role: "assistant", content: content.slice(0, 1500) },
      ].slice(-8));
    } catch (err) {
      const quotaExceeded = err.response?.data?.message === "Chat provider API quota is exhausted.";
      const errorKey = err.response?.status === 429 ? "chatBusy" : "chatunavailable";
      setError(`citizen.questionPage.${quotaExceeded ? "chatQuota" : errorKey}`);
      if (!quotaExceeded) setFailedQuestion(question);
    } finally {
      sending.current = false;
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); handleSend(); }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="nyaya-hero p-7 sm:p-9">
        <div className="absolute -right-8 -top-8 w-40 h-40 rounded-full bg-white/5 pointer-events-none" />
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-2">
            <Scale size={15} className="text-navy-300" />
            <span className="text-navy-300 text-xs font-semibold uppercase tracking-widest">{t("citizen.questionPage.eyebrow")}</span>
          </div>
          <h1 className="text-3xl font-normal text-white">{t("citizen.questionPage.title")}</h1>
          <p className="text-navy-200 text-sm mt-1">{t("citizen.questionPage.description")}</p>
        </div>
      </div>

      <div className="card flex flex-col overflow-hidden" style={{ height: "540px" }}>
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {messages.map((msg, i) =>
            msg.role === "user"
              ? <UserMessage key={i} msg={msg} />
              : <AiMessage key={i} msg={msg} />
          )}
          {loading && (
            <div className="flex gap-3">
              <div className="w-8 h-8 bg-navy-100 rounded-full flex items-center justify-center shrink-0">
                <Bot size={15} className="text-navy-600" />
              </div>
              <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm">
                <div className="flex gap-1.5 items-center h-5">
                  {[0, 150, 300].map((d) => (
                    <span key={d} className="w-2 h-2 bg-emerald-400 rounded-full animate-bounce" style={{ animationDelay: `${d}ms` }} />
                  ))}
                </div>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {error && (
          <div className="mx-5 mb-2 flex items-center gap-2 bg-red-50 border border-red-200 text-red-700 rounded-xl px-3 py-2 text-xs">
            <AlertCircle size={13} className="shrink-0" /> {t(error)}
            {failedQuestion && (
              <button type="button" className="ml-auto font-semibold underline" onClick={() => handleSend(failedQuestion)}>
                {t("citizen.questionPage.chatRetry")}
              </button>
            )}
          </div>
        )}

        <div className="border-t border-gray-100 p-4 space-y-2">
          <label className="flex flex-wrap items-center gap-2 text-xs text-gray-600">
            {t("citizen.questionPage.chatResponseLanguage")}
            <select
              className="rounded border border-gray-200 bg-white p-1"
              value={responseLanguage}
              onChange={(event) => setResponseLanguage(event.target.value)}
              disabled={loading}
            >
              <option value="">{t("citizen.questionPage.chatAutoLanguage")}</option>
              <option value="en" lang="en">English</option>
              <option value="ta" lang="ta">தமிழ்</option>
              <option value="hi" lang="hi">हिन्दी</option>
            </select>
          </label>
          <div className="flex gap-3">
            <textarea
              ref={textareaRef}
              className="input-field flex-1 resize-none py-2.5 text-sm"
              rows={2}
              maxLength={4000}
              placeholder={t("citizen.questionPage.placeholder")}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
              aria-label={t("citizen.questionPage.placeholder")}
            />
            <button
              onClick={() => handleSend()}
              disabled={loading || !input.trim()}
              className="btn-primary px-4 rounded-xl shrink-0 self-end"
              aria-label={t("citizen.questionPage.send")}
            >
              <Send size={16} />
            </button>
          </div>
          <TransliterationBar
            query={input}
            onAccept={(text) => setInput(text)}
            inputRef={textareaRef}
          />
        </div>
      </div>
    </div>
  );
}
