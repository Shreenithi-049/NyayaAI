// Provider provenance survives caching. Generic numeric IDs and "live" alone
// can also occur in unrelated records, so use the actual source identifiers.
export function providerDocumentId(url) {
  return /^https?:\/\/(?:www\.)?indiankanoon\.org\/doc\/([1-9]\d*)\/?(?:[?#].*)?$/i.exec(url || "")?.[1];
}

export function hasProviderData(row) {
  if (!row || typeof row !== "object") return false;
  const urls = [row.source, row.source_url, row.document_url, row.url];
  if (row.provider === "indian_kanoon" || row.source === "indian_kanoon" ||
      urls.some(providerDocumentId) || /^ik-\d+$/.test(row.reader_id || row.id) ||
      /^\d+$/.test(row.indian_kanoon_id)) return true;
  if (row.source === "upload" || /^dattam_/.test(row.source)) return false;
  return /^\d+$/.test(row.external_id) || (row.origin === "live" && /^\d+$/.test(row.doc_id));
}

export function containsProviderData(value) {
  if (!value || typeof value !== "object") return false;
  return hasProviderData(value) || Object.values(value).some(containsProviderData);
}

export default function KanoonAttribution({ textOnly = false }) {
  if (textOnly) return <p className="mb-3 text-sm font-medium text-navy-700">Powered by Indian Kanoon</p>;
  return <picture className="block mb-3">
    <source media="(max-width: 640px)" srcSet="/ikanoon_mobile_powered_transparent.png" />
    <img src="/ikanoon6_powered_transparent.png" alt="Powered by Indian Kanoon" className="max-w-none" />
  </picture>;
}
