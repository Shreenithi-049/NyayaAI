import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocalizedOutput } from "../hooks/useLocalizedOutput";
import { SearchTranslationStatus } from "./SearchTranslationControls";

const DESCRIPTION = ["description"];

export default function RepositoryDescription({ document, className }) {
  const { t } = useTranslation();
  const ref = useRef(null);
  const [visible, setVisible] = useState(false);
  const text = document.description || document.summary || "";
  const source = useMemo(() => {
    const description = text.length > 500 ? `${text.slice(0, 500).replace(/\s+\S*$/, "")}…` : text;
    return { description, title: document.title, court: document.court, citation: document.citation };
  }, [text, document.title, document.court, document.citation]);
  const output = useLocalizedOutput(source, DESCRIPTION, visible);

  useEffect(() => {
    if (!ref.current || typeof IntersectionObserver === "undefined") return undefined;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, [text]);

  if (!text) return null;
  return (
    <div ref={ref} className="space-y-1">
      <p className={className}>{output.showOriginal ? text : output.data.description}</p>
      {typeof IntersectionObserver === "undefined" && !visible && (
        <button type="button" className="text-xs underline" onClick={() => setVisible(true)}>{t("legalSearchOutput.translated")}</button>
      )}
      {output.canTranslate && (
        <button type="button" className="text-xs underline" onClick={() => output.setShowOriginal(!output.showOriginal)}>
          {t(output.showOriginal ? "legalSearchOutput.translated" : "legalSearchOutput.original")}
        </button>
      )}
      <SearchTranslationStatus status={output.status} t={t} />
    </div>
  );
}
