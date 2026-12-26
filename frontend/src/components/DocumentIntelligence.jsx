import { lazy, Suspense, useEffect, useRef, useState } from "react";
import api from "../api/axios";

const Assistant = lazy(() => import("../pages/citizen/CitizenAskQuestionPage"));

const copy = {
  translatedRole: ["Model prediction from English translation", "ஆங்கில மொழிபெயர்ப்பின் அடிப்படையில் மாதிரி கணிப்பு", "अंग्रेज़ी अनुवाद पर आधारित मॉडल का अनुमान"],
  sampled: ["Selected passages are shown. Questions search the entire available text.", "தேர்ந்தெடுத்த பகுதிகள் காட்டப்படுகின்றன. கேள்விகளுக்கு முழு உரையிலும் தேடப்படும்.", "चुने हुए अंश दिखाए गए हैं। सवालों के लिए पूरे पाठ में खोज होती है।"],
  open: ["Examine document","ஆவணத்தை ஆய்வு செய்","दस्तावेज़ जाँचें"],
  busy: ["Examining passages…","பகுதிகள் ஆய்வு செய்யப்படுகின்றன…","अंशों की जाँच जारी है…"],
  error: ["Analysis or translation unavailable. Retry.","ஆய்வு அல்லது மொழிபெயர்ப்பு கிடைக்கவில்லை. மீண்டும் முயலவும்.","विश्लेषण या अनुवाद उपलब्ध नहीं है। फिर प्रयास करें।"],
  rules: ["Rule-based extraction. Verify against the original.","விதிகளின் அடிப்படையிலான ஆய்வு. மூலத்துடன் சரிபார்க்கவும்.","नियम आधारित विश्लेषण। मूल पाठ से मिलाएँ।"],
  hybrid: ["Model and rule suggestions. Verify each passage.","மாதிரி மற்றும் விதிகளின் பரிந்துரைகள். சரிபார்க்கவும்.","मॉडल और नियमों के सुझाव। हर अंश जाँचें।"],
  incomplete: ["Partial text only","முழுமையற்ற உரை","केवल आंशिक पाठ"],
  empty: ["Unable to determine reliably","நம்பகமாகத் தீர்மானிக்க முடியவில்லை","विश्वसनीय निष्कर्ष उपलब्ध नहीं"],
  original: ["Original passage","மூலப் பகுதி","मूल अंश"],
  page: ["Page marker","பக்கக் குறிப்பு","पृष्ठ चिह्न"],
  ask: ["Ask about this document","ஆவணத்தைப் பற்றி கேளுங்கள்","इस दस्तावेज़ के बारे में पूछें"],
  plain: ["In simpler words","எளிய விளக்கம்","सरल शब्दों में"],
  excerpt: ["Source excerpt","மூலப் பகுதி","मूल अंश"],
  related: ["Related passages · verify relevance","தொடர்புடைய பகுதிகள் · சரிபார்க்கவும்","संबंधित अंश · प्रासंगिकता जाँचें"],
  event: ["Matching evidence records","பொருந்தும் சான்றுகள்","मिलते हुए साक्ष्य"],
  model: ["Model prediction","மாதிரி கணிப்பு","मॉडल का अनुमान"],
  both: ["Model and rule","மாதிரி மற்றும் விதி","मॉडल और नियम"],
  rule: ["Rule","விதி","नियम"],
  evidenceMethod: ["Evidence links and status use rules. Check the original.","சான்று இணைப்புகளும் நிலையும் விதிகள் சார்ந்தவை. மூலத்தைச் சரிபார்க்கவும்.","साक्ष्य के संबंध और स्थिति नियमों से निकाले गए हैं। मूल पाठ जाँचें।"],
  ocr: ["Scanned text · check names and numbers","ஸ்கேன் செய்த உரை · பெயர்கள் மற்றும் எண்களைச் சரிபார்க்கவும்","स्कैन किया पाठ · नाम और संख्याएँ जाँचें"],
  background: ["Background","பின்னணி","पृष्ठभूमि"],
  overview: ["Overview from the document","ஆவணத்தின் முக்கியப் பகுதிகள்","दस्तावेज़ के मुख्य अंश"],
  history: ["Procedural history","வழக்கின் வரலாறு","कार्यवाही का इतिहास"],
  facts: ["Facts","உண்மை விவரங்கள்","तथ्य"],
  issues: ["Issues","வழக்கின் கேள்விகள்","विचारणीय प्रश्न"],
  provisions: ["Legal provisions","சட்டப் பிரிவுகள்","कानूनी प्रावधान"],
  arguments: ["Party submissions","தரப்புகளின் வாதங்கள்","पक्षों के तर्क"],
  precedents: ["Citations","மேற்கோள்கள்","उद्धरण"],
  reasoning: ["Reasoning","காரணங்கள்","तर्क"],
  findings: ["Findings","நீதிமன்றக் கண்டறிதல்கள்","निष्कर्ष"],
  requested: ["Relief sought","கோரிய நிவாரணம்","माँगी गई राहत"],
  deadlines: ["Deadlines","காலக்கெடுகள்","समय सीमाएँ"],
  obligations: ["Obligations","கடமைகள்","दायित्व"],
  statements: ["Statements and demands","கூற்றுகளும் கோரிக்கைகளும்","कथन और माँगें"],
  insufficient: ["Found insufficient","போதுமானதாக இல்லை","अपर्याप्त पाया गया"],
  purpose: ["Stated purpose","கூறப்பட்ட நோக்கம்","बताया गया उद्देश्य"],
  association: ["Issue mentioned in the same passage","அதே பகுதியில் உள்ள கேள்வி","उसी अंश में उल्लिखित प्रश्न"],
  caution: ["Passages may be incomplete. This is not legal advice.","பகுதிகள் முழுமையற்றதாக இருக்கலாம். இது சட்ட ஆலோசனை அல்ல.","अंश अधूरे हो सकते हैं। यह कानूनी सलाह नहीं है।"],
  financial: ["Financial record","நிதிப் பதிவு","वित्तीय अभिलेख"],
  documentary: ["Document","ஆவணம்","दस्तावेज़"],
  oral: ["Testimony","சாட்சியம்","गवाही"],
  physical: ["Physical evidence","பொருள் சான்று","भौतिक साक्ष्य"],
  official: ["Official record","அதிகாரப்பூர்வ பதிவு","आधिकारिक अभिलेख"],
  expert: ["Expert evidence","நிபுணர் சான்று","विशेषज्ञ साक्ष्य"],
  contractual: ["Contract record","ஒப்பந்தப் பதிவு","अनुबंध अभिलेख"],
  electronic: ["Electronic record","மின்னணுப் பதிவு","इलेक्ट्रॉनिक अभिलेख"],
  granted: ["Awards and directions","வழங்கிய நிவாரணம் மற்றும் உத்தரவுகள்","राहत और निर्देश"],
  interim: ["Interim directions","இடைக்கால உத்தரவுகள்","अंतरिम निर्देश"],
  decision: ["Decision","தீர்ப்பு","निर्णय"],
  ruling_candidates: ["Possible ruling passages","தீர்ப்பாக இருக்கக்கூடிய பகுதிகள்","निर्णय के संभावित अंश"],
  entities: ["References in original text","மூல உரையில் குறிப்புகள்","मूल पाठ के संदर्भ"],
  evidence: ["Evidence mentions · originals unverified","சான்றுக் குறிப்புகள் · மூலங்கள் சரிபார்க்கப்படவில்லை","साक्ष्य के उल्लेख · मूल अप्रमाणित"],
  party: ["Submitting party","சமர்ப்பித்த தரப்பு","पेश करने वाला पक्ष"],
  plaintiff: ["Plaintiff","வாதி","वादी"],
  defendant: ["Defendant","பிரதிவாதி","प्रतिवादी"],
  appellant: ["Appellant","மேல்முறையீட்டாளர்","अपीलकर्ता"],
  respondent: ["Respondent","எதிர்மனுதாரர்","प्रत्यर्थी"],
  petitioner: ["Petitioner","மனுதாரர்","याचिकाकर्ता"],
  all: ["All parties","அனைத்துத் தரப்புகளும்","सभी पक्ष"],
  admitted: ["Admitted","ஏற்கப்பட்டது","ग्राह्य"],
  excluded: ["Excluded","விலக்கப்பட்டது","अपवर्जित"],
  relied: ["Relied on","ஆதாரமாகக் கொள்ளப்பட்டது","भरोसा किया गया"],
  partial: ["Partly relied on","பகுதியளவு ஆதாரமாகக் கொள்ளப்பட்டது","आंशिक भरोसा"],
  not_relied: ["Not relied on","ஆதாரமாகக் கொள்ளப்படவில்லை","भरोसा नहीं किया गया"],
  rejected: ["Rejected","நிராகரிக்கப்பட்டது","अस्वीकृत"],
  objections: ["Objections","ஆட்சேபனைகள்","आपत्तियाँ"],
  impact: ["Outcome","விளைவு","परिणाम"],
  refresh: ["Reprocess","மீண்டும் ஆய்வு செய்","फिर जाँचें"],
};

export default function DocumentIntelligence({ id, language, upload, transient = false, autoOpen = false }) {
  const openButton = useRef(null);
  const [chatOpen, setChatOpen] = useState(false);
  const started = useRef(false);
  useEffect(() => {
    if (!autoOpen || started.current) return;
    started.current = true;
    openButton.current.click();
    openButton.current.scrollIntoView?.({ block: "center" });
  }, [autoOpen]);
  const [data, setData] = useState();
  const [party, setParty] = useState("");
  const [matches, setMatches] = useState();
  const [basis, setBasis] = useState("");
  const [brief, setBrief] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const t = key => copy[key][["en","ta","hi"].indexOf(language)] || copy[key][0];
  async function run(question, refresh = false) {
    setBusy(true);
    setError(false);
    setMatches(null);
    setBrief([]);
    try {
      const payload = { language, question, refresh, previous: question ? Object.keys(matches || {}).slice(0,5) : [] };
      if (upload) Object.assign(payload, { text: upload.review_text, category: upload.uploaded_document.category,
        title: upload.uploaded_document.title.slice(0,500), ocr: !!upload.ocr_pages?.length,
        incomplete: !!upload.unreadable_pages?.length });
      const path = upload ? "/documents/intelligence/private" : `/documents/${id}/${transient ? "reader-intelligence" : "intelligence"}`;
      const response = await api.post(path, payload, { timeout: 120000 });
      if (question) {
        setMatches(response.data.matches);
        setBasis(response.data.basis);
        setBrief(response.data.answer || []);
      }
      else { setData(response.data); setParty(""); }
    } catch { setError(true); }
    finally { setBusy(false); }
  }
  const passage = ([key, row]) => <div key={key} className="my-2 border-l-2 pl-3 break-words">
    <p>{row.display || row.text}</p>
    {row.predicted_role && <small>{t(row.role_from_translation ? "translatedRole" : "model")} · {row.predicted_role}</small>}
    <details><summary>{t("original")} · {row.start}–{row.end}
      {row.page_marker && " · " + t("page") + " " + row.page_marker}</summary><blockquote>{row.text}</blockquote></details>
  </div>;
  const render = key => passage([key, data.sources[key]]);
  const citizen = data?.role === "CIVILIAN";
  const order = citizen ? ["decision","obligations","deadlines","statements","facts","issues","arguments","reasoning","granted","requested","interim",
    "background","history","provisions","precedents","findings","ruling_candidates"] :
    ["background","obligations","deadlines","statements","history","facts","issues","provisions","arguments","precedents","reasoning","findings","interim","decision","requested","granted","ruling_candidates"];
  const names = Object.entries(data?.parties || {});
  const partyLabel = name => name ? name.replace(/^\w+/, word => copy[word] ? t(word) : word) : t("empty");
  return <section className="rounded-xl border bg-white p-4 text-sm space-y-3" aria-busy={busy}>
    <button ref={openButton} type="button" className="font-semibold underline" disabled={busy} onClick={() => run(undefined, !!data)}>
      {busy ? t("busy") : t(data ? "refresh" : "open")}
    </button>
    {error && <p role="alert">{t("error")}</p>}
    {data && <>
      {data.sampled && <p>{t("sampled")}</p>}
      <p>{t(data.mode)} {data.incomplete && t("incomplete")}</p>
      {["ocr","mixed"].includes(data.method) && <p className="text-amber-800">{t("ocr")}</p>}
      {!!data.explanation?.length && <details open={citizen}>
        <summary className="font-semibold cursor-pointer">{t("plain")}</summary>
        {data.explanation.map(item => <div className="my-3" key={item.source}>
          <strong>{t(item.section)}</strong>
          <p>{item.text}</p>
          <details><summary>{t(item.method)} · {t("original")}</summary>{render(item.source)}</details>
        </div>)}
      </details>}
      {citizen && <p>{t("caution")}</p>}
      {["CIVILIAN", "LAWYER", "JUDGE"].includes(data.role) && <details onToggle={event => setChatOpen(event.currentTarget.open)}>
        <summary className="cursor-pointer font-semibold text-navy-700">NyayaAI Intelligent Assistant</summary>
        {chatOpen && <Suspense fallback={t("busy")}>
          <Assistant key={id || "private"} documentContext={{ id, upload, language, transient, entities: data.entities }} />
        </Suspense>}
      </details>}
      <form className="flex flex-wrap gap-2" onSubmit={event => {
        event.preventDefault();
        const q = event.currentTarget.elements.question.value.trim();
        if (q) run(q);
      }}>
        <input required name="question" maxLength={500} aria-label={t("ask")} className="border rounded p-2 flex-1 min-w-0" />
        <button disabled={busy} className="underline">{t("ask")}</button>
      </form>
      {matches && <div aria-live="polite">{Object.keys(matches).length ?
        <>{brief.map(item => <p key={item.source} className="font-semibold">{item.text}</p>)}
          <strong>{t(basis || "related")}</strong>{Object.entries(matches).map(passage)}</> : t("empty")}</div>}
      {!Object.keys(data.sections).length && !data.evidence.length && <p>{t("empty")}</p>}
      {!!data.overview?.length && <details><summary className="font-semibold">{t("overview")}</summary>
        {data.overview.map(render)}
      </details>}
      {order.filter(k => data.sections[k]).map(k => <details key={k} open={!citizen && k === (data.role === "JUDGE" ? "issues" : "decision")}>
        <summary className="font-semibold cursor-pointer">{t(k)} · {data.sections[k].length}</summary>
        {data.sections[k].map(render)}
      </details>)}
      {!!data.entities.length && <details><summary>{t("entities")}</summary>
        {data.entities.map((e,i) => <details key={i}><summary><mark>{e.text}</mark> · {e.type} · {t(e.method==="rules" || !e.method ? "rule" : e.method)}</summary>{render(e.source)}</details>)}
      </details>}
      <details><summary className="font-semibold">{t("evidence")} · {data.evidence.length}</summary>
        <p>{t("evidenceMethod")}</p>
        {!data.evidence.length && t("empty")}
        {!!names.length && <select aria-label={t("party")} value={party} onChange={event => setParty(event.target.value)}>
          <option value="">{t("all")}</option>
          {names.map(([name,pid]) => <option key={pid} value={pid}>{partyLabel(name)}</option>)}
        </select>}
        {data.evidence.filter(e => !party || e.submitted_by === party).map(e =>
          <article key={e.id} className="my-3 rounded-lg border p-3">
            <strong>{[e.exhibit_number, e.type && t(e.type)].filter(Boolean).join(" · ")}</strong>
            <p>{t("party")} — {partyLabel(names.find(([,pid]) => pid === e.submitted_by)?.[0])}</p>
            {[...e.admissibility,...e.reliance].map(([status,sid]) =>
              <span className="inline-block rounded bg-slate-100 px-2 mr-2" key={sid+status}>{t(status)}</span>)}
            {e.sources.map(render)}
            {e.purpose && <details><summary>{t("purpose")}</summary>{render(e.purpose)}</details>}
            {["issues","objections","findings","impact"].filter(k => e[k].length).map(k =>
              <details key={k}><summary>{t(k === "issues" ? "association" : k)}</summary>{e[k].map(v => render(Array.isArray(v) ? v[1] : v))}</details>)}
          </article>)}
      </details>
    </>}
  </section>;
}
