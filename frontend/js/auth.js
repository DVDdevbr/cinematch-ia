function mostrarMensagem(texto) {
  const el = document.querySelector("#mensagem");
  if (el) el.textContent = texto;
}
document.querySelector("#form-cadastro")?.addEventListener("submit", async event => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const data = await apiRequest("/api/auth/register", {method:"POST", body:JSON.stringify(Object.fromEntries(form))});
    localStorage.setItem("cinematch_token", data.access_token);
    location.href = "index.html";
  } catch (error) { mostrarMensagem(error.message); }
});
document.querySelector("#form-login")?.addEventListener("submit", async event => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const data = await apiRequest("/api/auth/login", {method:"POST", body:JSON.stringify(Object.fromEntries(form))});
    localStorage.setItem("cinematch_token", data.access_token);
    location.href = "index.html";
  } catch (error) { mostrarMensagem(error.message); }
});
