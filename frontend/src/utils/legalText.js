// Decode isolated entity tokens only. Markup is never inserted into the document.
const displayField = /^(?:display_)?(?:title|name|case_name|case_title|court|judges|citation|citations|summary|description|snippet|matched_snippet|headline|important_paragraph|paragraph_text|judgment_text|statutory_text|excerpt|holding|reasoning|ratio|argument|facts|decision|proposition|match_reason|legal_issue|case_facts|case_brief|legal_issues|arguments|court_reasoning|final_decision|acts_sections|judgment|bench|case_summary|why_relevant|issues|precedents|legal_principle|analysis|outcome|principle|relevance|text)$/i;

export function legalText(value) {
  if (!/[<&]/.test(value)) return value;
  let text = value;
  for (let i = 0; i < 3; i++) {
    const next = text.replace(/&(?:#\d+|#x[\da-f]+|[a-z][a-z0-9]+);/gi, token => {
      const box = document.createElement("textarea");
      box.innerHTML = token; // Regex restricts input to one entity, with no angle brackets.
      return box.value;
    }).replace(/<(script|style|iframe|template)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, "")
      .replace(/<\/?(?:p|div|br|li|tr|h[1-6])\b[^>]*>/gi, "\n")
      .replace(/<\/?[a-z][^<>]*>/gi, "").replace(/\n{3,}/g, "\n\n");
    if (next === text) break;
    text = next;
  }
  return text === value ? value : text.trim();
}

export function normalizeLegalResponse(response) {
  const url = response.config?.url || "";
  if (!/\/(research|judge|lawyer|documents|repository|citizen|search|multilingual)(\/|\?|$)/.test(url)
      || /\/intelligence|\/reader-intelligence|\/reader$|\/upload|\/translate/.test(url)
      || response.config?.responseType === "blob") return response;
  function walk(obj, parent = "") {
    if (!obj || typeof obj !== "object") return;
    Object.keys(obj).forEach(key => {
      const field = Array.isArray(obj) ? parent : key;
      if (typeof obj[key] === "string" && displayField.test(field)) {
        if (field === "text" && /\/citizen\/(assistant|chat)/.test(url)) return;
        obj[key] = legalText(obj[key]);
      } else walk(obj[key], field);
    });
  }
  walk(response.data);
  return response;
}
