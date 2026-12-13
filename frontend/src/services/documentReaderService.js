import api from "../api/axios";

export async function getReaderDocument(id) {
  const response = await api.get(`/documents/${encodeURIComponent(id)}/reader`);
  return response.data;
}

export async function downloadOriginalDocument(id, title) {
  const response = await api.get(`/documents/${encodeURIComponent(id)}/download`, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${title?.replace(/[<>:"/\\|?*]/g, "_").slice(0, 80) || id}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
