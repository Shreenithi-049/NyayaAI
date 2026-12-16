// A numeric case key belongs to the provider. A numeric reader ID is local.
export function caseReaderId(key) {
  const value = String(key || "");
  if (/^local-[1-9]\d*$/.test(value)) return value.slice(6);
  if (/^ik-[1-9]\d*$/.test(value)) return value;
  return /^[1-9]\d*$/.test(value) ? "ik-" + value : null;
}

const SEGMENT_LENGTH = 600;
const PARAGRAPH_BREAK = /\r?\n[ \t]*\r?\n|\r?\n(?=[ \t]*\d+[.)][ \t])|\r?\n(?=[ \t]*(?:page|பக்கம்|पृष्ठ)\s+\d+)/i;
const SOURCE_MARKER = /^([ \t]*)(?:(?:\[?\d+(?:\.\d+)*[.)\]]|(?:page|பக்கம்|पृष्ठ)\s+\d+(?:\s*(?:of|\/)\s*\d+)?)(?:[ \t]+|(?=\r?\n|$)))/iu;

function referencePattern(terms) {
  const escaped = [...new Set(terms)].filter(Boolean).sort((a, b) => b.length - a.length)
    .map((value) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return escaped.length ? new RegExp(escaped.join("|"), "gu") : null;
}

function splitText(value, pattern) {
  const parts = [];
  const ranges = pattern ? Array.from(value.matchAll(pattern), (match) =>
    [match.index, match.index + match[0].length]) : [];
  let offset = 0;
  while (value.length > SEGMENT_LENGTH) {
    const remainder = value.slice(0, SEGMENT_LENGTH + 1);
    const boundary = [...remainder.matchAll(/(?:[?!।;]|\.(?=\s+[A-Z\u0900-\u097f\u0b80-\u0bff]))\s*|\n+/gu)].pop();
    const whitespace = remainder.lastIndexOf(" ");
    let cut = boundary && boundary.index > 80 ? boundary.index + boundary[0].length
      : whitespace > SEGMENT_LENGTH / 2 ? whitespace + 1 : SEGMENT_LENGTH;
    const position = offset + cut;
    const overlap = ranges.find(([start, end]) => start < position && position < end);
    if (overlap) cut = (overlap[0] > offset ? overlap[0] : overlap[1]) - offset;
    if (/^[\uDC00-\uDFFF]/.test(value.slice(cut))) cut -= 1;
    parts.push(value.slice(0, cut));
    value = value.slice(cut);
    offset += cut;
  }
  if (value) parts.push(value);
  return parts;
}

export function splitReaderText(text, terms = []) {
  const references = text.match(/(?:Section|Article|Rule)\s+\d+[A-Za-z]?(?:\s*\(\w+\))*|(?:₹|Rs\.?|INR)\s*[\d,.]+|\b\d{1,4}([/.-])\d{1,2}\1\d{2,4}\b|\b\d{4}\s+(?:INSC|SCC OnLine \w+)\s+\d+\b/gi) || [];
  const pattern = referencePattern([...terms, ...references]);
  return text.split(/(\r?\n|\f)/).flatMap((part) => splitText(part, pattern));
}

export function documentParagraphs(source, terms = []) {
  const pattern = referencePattern(terms);
  const pages = source.split("\f");
  const rows = [];
  pages.forEach((page, pageIndex) => {
    page.split(PARAGRAPH_BREAK).filter((part) => part.trim()).forEach((original) => {
      const marker = original.match(SOURCE_MARKER)?.[0] || "";
      const text = original.slice(marker.length);
      const index = rows.length;
      rows.push({
        index,
        page: pages.length > 1 ? pageIndex + 1 : null,
        original,
        marker,
        parts: splitText(text, pattern).map((value, part) => ({ key: `${index}:${part}`, value })),
      });
    });
  });
  return rows;
}

export function translatedParagraph(row, translations) {
  return row.marker + row.parts.map((part) => translations[part.key] ?? part.value).join("");
}

export const READER_FONTS = {
  ta: '"Noto Sans Tamil", "Nirmala UI", Latha, sans-serif',
  hi: '"Noto Sans Devanagari", "Nirmala UI", Mangal, sans-serif',
  en: 'system-ui, "Nirmala UI", sans-serif',
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

export function translatedPrintHtml({ source, language, notice, rows, translations, pageLabel }) {
  const paragraphs = rows.map((row, index) => {
    const heading = row.page && row.page !== rows[index - 1]?.page
      ? `<h2>${escapeHtml(pageLabel(row.page))}</h2>` : "";
    return `${heading}<p>${escapeHtml(translatedParagraph(row, translations))}</p>`;
  }).join("");
  const metadata = [source.court, source.year, source.citation].filter(Boolean).map(escapeHtml).join(" · ");
  const reference = source.source_url ? `<p class="source">${escapeHtml(source.source_url)}</p>` : "";
  return `<!doctype html><html lang="${escapeHtml(language)}"><head><meta charset="utf-8">
    <title>${escapeHtml(source.title)} — ${escapeHtml(notice)}</title><style>
      @page { size: A4; margin: 18mm; }
      body { font: 12pt/1.65 ${READER_FONTS[language] || READER_FONTS.en}; color: #182334; }
      h1 { font-size: 18pt; margin: 0 0 8pt; }
      h2 { font-size: 13pt; margin: 18pt 0 4pt; break-after: avoid; }
      p { margin: 0 0 10pt; white-space: pre-wrap; overflow-wrap: anywhere; }
      .source { font-size: 10pt; }
      .notice { font-weight: bold; border-bottom: 1px solid #777; padding-bottom: 8pt; }
    </style></head><body><h1>${escapeHtml(source.title)}</h1>
    <p class="notice">${escapeHtml(notice)}</p>
    <p class="source">${metadata}</p>${reference}${paragraphs}</body></html>`;
}
