function escaparHistorico(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function formatarDataHistorico(valor) {
  if (!valor) return "Data não disponível";
  const data = new Date(String(valor).replace(" ", "T") + "Z");
  if (Number.isNaN(data.getTime())) return valor;
  return data.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

let catalogoHistorico = new Map();

function criarItemHistorico(item) {
  const resultado = item.result || {};
  const recomendacoes = Array.isArray(resultado.recommendations) ? resultado.recommendations : [];
  const links = recomendacoes.map(titulo => {
    const catalogo = catalogoHistorico.get(String(titulo.id));
    const nome = titulo.title || catalogo?.title || titulo.id;
    const poster = catalogo?.poster || `assets/posters/${titulo.id}.jpg`;
    return `
      <a class="historico-titulo-card" href="detalhes.html?id=${encodeURIComponent(titulo.id)}">
        <img src="${escaparHistorico(poster)}" alt="Pôster de ${escaparHistorico(nome)}" loading="lazy" onerror="this.hidden=true">
        <span>${escaparHistorico(nome)} <small>Ver detalhes ↗</small></span>
      </a>`;
  }).join("");

  return `
    <article class="item-historico" data-historico-id="${Number(item.id)}">
      <div class="item-historico-topo">
        <span class="item-historico-data">${escaparHistorico(formatarDataHistorico(item.created_at))}</span>
        <button class="botao-excluir-historico" type="button" data-excluir-historico="${Number(item.id)}">Excluir registro</button>
      </div>
      <p class="item-historico-prompt"><strong>Seu pedido:</strong> ${escaparHistorico(item.prompt)}</p>
      <p class="item-historico-resposta">${escaparHistorico(resultado.message || "Recomendação gerada pela Gemini.")}</p>
      <div class="item-historico-titulos">${links || "<span>Não foram retornados títulos para este pedido.</span>"}</div>
    </article>`;
}

async function carregarHistorico() {
  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return;
  }

  const estado = document.querySelector("#estado-historico");
  const lista = document.querySelector("#lista-historico");

  try {
    const [dados, catalogoDados] = await Promise.all([
      apiRequest("/api/recommendations/history"),
      apiRequest("/api/catalog")
    ]);
    catalogoHistorico = new Map((catalogoDados.items || []).map(titulo => [String(titulo.id), titulo]));
    const itens = Array.isArray(dados.items) ? dados.items : [];

    if (!itens.length) {
      estado.textContent = "Você ainda não possui recomendações salvas. Gere sua primeira recomendação com IA.";
      return;
    }

    estado.textContent = `${itens.length} ${itens.length === 1 ? "recomendação encontrada" : "recomendações encontradas"}.`;
    lista.innerHTML = itens.map(criarItemHistorico).join("");
  } catch (erro) {
    estado.textContent = erro.message || "Não foi possível carregar seu histórico.";
    if (String(erro.message).includes("Sessão")) {
      localStorage.removeItem("cinematch_token");
      setTimeout(() => location.href = "login.html", 1000);
    }
  }
}

document.querySelector("#lista-historico")?.addEventListener("click", async evento => {
  const botao = evento.target.closest("[data-excluir-historico]");
  if (!botao) return;
  if (!confirm("Deseja excluir esta recomendação do seu histórico?")) return;

  botao.disabled = true;
  try {
    await apiRequest(`/api/recommendations/history/${botao.dataset.excluirHistorico}`, { method: "DELETE" });
    await carregarHistorico();
  } catch (erro) {
    botao.disabled = false;
    document.querySelector("#estado-historico").textContent = erro.message;
  }
});

document.querySelector("#botao-sair-historico")?.addEventListener("click", () => {
  localStorage.removeItem("cinematch_token");
  location.href = "index.html";
});

carregarHistorico();
