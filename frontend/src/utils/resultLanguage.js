export function resultLanguage(text) {
  const length = Array.from(text.replace(/\s/g, "")).length;
  const tamil = (text.match(/[\u0B80-\u0BFF]/g) || []).length;
  const hindi = (text.match(/[\u0900-\u097F]/g) || []).length;
  if (tamil / length > 0.1 && tamil >= hindi) return "ta";
  if (hindi / length > 0.1) return "hi";
  return "en";
}
