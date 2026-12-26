import api from "../api/axios";

// Ambiguous turns stay local. Never forward a selected document, passages or local history to chat.
export function isDocumentTurn(question, entities = []) {
  const lower = question.toLowerCase();
  if (entities.some(({ text }) => text?.length >= 4 && lower.includes(text.toLowerCase()))) return true;
  const app = /nyayaai|\b(module [12]|dashboard|citation finder|argument research|case brief generation)\b|how (?:do|can) i (?:upload|search|examine)/i;
  const reference = /\b(this|that|these|those|above|attached|document|judg[e]?ment|parties|paragraphs?|passages?|exhibits?|court|ruling|decision|facts|arguments|provisions|it|they|their|its|them|case|evidence|summary|judge|plaintiff|defendant|respondent|appellant|party|counsel|name|address|order|statute|reasoning|rationale|verdict|date|section|citation|summari[sz]e)\b|இந்த|தீர்ப்பு|வழக்கு|फैसला|मामले|दस्तावेज़/i;
  if (app.test(question) && !/\b(this|attached|above|my document)\b/i.test(question)) return false;
  if (reference.test(question)) return true;
  const research = /^(?:find|show|search|look up|research)\b.*\b(?:about|on|regarding|involving)\s+\S/i;
  const conversation = /^(?:hi|hello|thanks|how are you|வணக்கம்|नमस्ते)[.!? ]*$/i;
  const independent = /^(?:new topic|general question|(?:write|draft|compose) (?:a |an )?(?:mail|email|letter|poem|story|program)|(?:what is|explain|teach me|how does) (?!the |his |her |our |my |your )\w+|(?:my|our) (?:car|employer|neighbou?r)|calculate\b)/i;
  return !(conversation.test(question) || research.test(question) || independent.test(question));
}

export async function askDocument({ id, upload, language, transient }, question, previous, selected) {
  const target = selected || (/in tamil|தமிழில்/i.test(question) ? "ta" :
    /in hindi|हिंदी में/i.test(question) ? "hi" : /in (simple )?english/i.test(question) ? "en" :
    /[\u0B80-\u0BFF]/.test(question) ? "ta" : /[\u0900-\u097F]/.test(question) ? "hi" : language);
  const payload = { language: target, question, previous };
  if (upload) Object.assign(payload, { text: upload.review_text, category: upload.uploaded_document.category,
    title: upload.uploaded_document.title.slice(0,500), ocr: !!upload.ocr_pages?.length,
    incomplete: !!upload.unreadable_pages?.length });
  const path = upload ? "/documents/intelligence/private" : `/documents/${id}/${transient ? "reader-intelligence" : "intelligence"}`;
  const { data } = await api.post(path, payload, { timeout: 120000 });
  const sources = Object.entries(data.matches).map(([key, row]) => ({
    id: key, title: [row.page_marker, key, `${row.start}–${row.end}`].filter(Boolean).join(" · "), excerpt: row.text,
  }));
  const paragraphs = sources.map(({ id }) => ({
    text: data.answer?.find(item => item.source === id)?.text || data.matches[id].display || data.matches[id].text,
    source_ids: [id],
  }));
  const empty = { en: "I couldn’t locate that in the available text. Try a name or paragraph number.",
    ta: "கிடைக்கும் உரையில் இதைக் கண்டறிய முடியவில்லை. பெயர் அல்லது பத்தி எண்ணைக் குறிப்பிடவும்.",
    hi: "उपलब्ध पाठ में यह नहीं मिला। नाम या अनुच्छेद संख्या बताएँ।" };
  if (!sources.length) paragraphs.push({ text: empty[target], source_ids: [] });
  if (sources.length && data.basis === "related") {
    const title = { en: "Related passages", ta: "தொடர்புடைய பகுதிகள்", hi: "संबंधित अंश" };
    paragraphs.unshift({ text: title[target], source_ids: [] });
  }
  return { language: target, document: true, paragraphs, sources };
}
