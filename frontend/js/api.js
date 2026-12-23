// Em produção, defina window.CINEMATCH_API_URL antes deste arquivo ser carregado.
// Exemplo: window.CINEMATCH_API_URL = "https://sua-api.onrender.com";
const configuredApiBase = window.CINEMATCH_API_URL;
const isLocalFrontend = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API_BASE = String(
  configuredApiBase ?? (
    isLocalFrontend
      ? "http://127.0.0.1:8000"
      : "https://cinematch-api-veit.onrender.com"
  )
).replace(/\/+$/, "");

async function apiRequest(path, options = {}) {
  const token = localStorage.getItem("cinematch_token");
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {})
  };

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers
    });
  } catch (error) {
    throw new Error(
      "Não foi possível conectar ao CineMatch IA. Verifique sua conexão e se a API está disponível."
    );
  }

  if (response.status === 204) return null;

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const mensagem = typeof data.detail === "string"
      ? data.detail
      : "Não foi possível concluir a solicitação.";
    throw new Error(mensagem);
  }

  return data;
}
