import api from "../api/axios";

export async function sendCitizenChat(turn) {
  const response = await api.post("/citizen/assistant", turn, { timeout: 120000 });
  return response.data;
}
