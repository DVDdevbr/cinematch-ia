function escaparLista(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function nomeTipoLista(tipo) {
  return ({ filme: "Filme", "série": "Série", anime: "Anime" })[tipo] || tipo;
}

function criarCardLista(item) {
  const generos = Array.isArray(item.genres) ? item.genres.slice(0, 2).join(" · ") : "";
  const poster = item.poster || `assets/posters/${encodeURIComponent(item.id)}.jpg`;
  const titulo = escaparLista(item.title);
  return `
    <article class="card-titulo card-item-lista">
      <a href="detalhes.html?id=${encodeURIComponent(item.id)}" aria-label="Ver detalhes de ${titulo}">
        <div class="capa-titulo capa-lista">
          <img class="poster-card-img" src="${escaparLista(poster)}" alt="Pôster de ${titulo}" loading="lazy" decoding="async">
          <span class="capa-tipo">${escaparLista(nomeTipoLista(item.type))}</span>
          <strong>${titulo}</strong>
        </div>
        <div class="card-conteudo">
          <div class="card-meta"><span>${escaparLista(nomeTipoLista(item.type))}</span><span class="card-generos">${escaparLista(generos)}</span></div>
        </div>
      </a>
      <div class="lista-titulo-rodape">
        <button class="lista-remover" type="button" data-remover-lista="${escaparLista(item.id)}"
          aria-label="Remover ${titulo} da lista" title="Remover da lista"><span aria-hidden="true">×</span> Remover</button>
      </div>
    </article>`;
}

async function carregarListaPessoal() {
  const mensagem = document.querySelector("#mensagem-listas");
  const area = document.querySelector("#lista-titulos-salvos");
  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return;
  }

  try {
    const dados = await apiRequest("/api/lists");
    const itens = Array.isArray(dados.items) ? dados.items : [];
    area.innerHTML = itens.map(criarCardLista).join("");
    area.querySelectorAll(".poster-card-img").forEach(img => {
      img.addEventListener("error", () => {
        img.classList.add("poster-indisponivel");
        img.remove();
      }, { once: true });
    });

    if (!itens.length) {
      mensagem.className = "mensagem-favoritos vazio";
      mensagem.textContent = "Sua lista ainda está vazia. Explore o catálogo e use “Salvar na lista” para guardar títulos.";
    } else {
      mensagem.className = "mensagem-favoritos";
      mensagem.textContent = `${itens.length} ${itens.length === 1 ? "título salvo" : "títulos salvos"} na sua lista.`;
    }
  } catch (erro) {
    mensagem.className = "mensagem-favoritos erro";
    mensagem.textContent = erro.message;
    if (erro.message.toLowerCase().includes("sessão") || erro.message.toLowerCase().includes("login")) {
      localStorage.removeItem("cinematch_token");
      setTimeout(() => location.href = "login.html", 900);
    }
  }
}

document.querySelector("#lista-titulos-salvos")?.addEventListener("click", async evento => {
  const botao = evento.target.closest("[data-remover-lista]");
  if (!botao) return;
  botao.disabled = true;
  botao.classList.add("processando");
  try {
    await apiRequest(`/api/lists/${encodeURIComponent(botao.dataset.removerLista)}`, { method: "DELETE" });
    await carregarListaPessoal();
  } catch (erro) {
    botao.disabled = false;
    botao.classList.remove("processando");
    document.querySelector("#mensagem-listas").textContent = erro.message;
  }
});

document.querySelector("#botao-sair-listas")?.addEventListener("click", () => {
  localStorage.removeItem("cinematch_token");
  location.href = "index.html";
});

carregarListaPessoal();
