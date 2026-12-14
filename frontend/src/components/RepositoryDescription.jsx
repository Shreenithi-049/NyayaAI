import { useEffect, useMemo, useRef, useState } from "react";
import { useLocalizedOutput } from "../hooks/useLocalizedOutput";
import { DOCUMENT_DISPLAY_PROSE } from "../config/outputProse";
import OutputLanguageControl from "./OutputLanguageControl";

const CARD_FIELDS = [...DOCUMENT_DISPLAY_PROSE, "tags"];

export function useRepositoryCard(document) {
  const ref = useRef(null);
  const [visible, setVisible] = useState(typeof IntersectionObserver === "undefined");
  const source = useMemo(() => {
    const { title, court, citation, tags, description, summary } = document;
    const preview = [description, summary].find((value) =>
      value && !value.trimStart().startsWith("NyayaAI Legal Intelligence Platform"));
    return { title, display_title: title, court, display_court: court, citation,
      description: preview, tags: tags?.split(",").slice(0, 4) };
  }, [document]);
  const output = useLocalizedOutput(source, CARD_FIELDS, visible);
  useEffect(() => {
    if (!ref.current || visible) return undefined;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) setVisible(true);
    });
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, [visible]);
  return { ref, output };
}

export default function RepositoryDescription({ output, className }) {
  return <>
    {output.data.description && <p className={className}>{output.data.description}</p>}
    <OutputLanguageControl output={output} />
  </>;
}
