import api from "../api/axios";

export async function sendCitizenChat(turn) {
  const response = await api.post("/citizen/chat", turn, { timeout: 95000 });
  return response.data;
}
