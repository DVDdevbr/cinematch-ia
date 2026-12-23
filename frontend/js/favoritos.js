function escaparFavorito(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function nomeTipoFavorito(tipo) {
  return ({ filme: "Filme", "série": "Série", anime: "Anime" })[tipo] || tipo;
}

function criarCardFavorito(item) {
  const generos = Array.isArray(item.genres) ? item.genres.slice(0, 2).join(" · ") : "";
  const poster = item.poster || `assets/posters/${encodeURIComponent(item.id)}.jpg`;
  const titulo = escaparFavorito(item.title);
  const id = escaparFavorito(item.id);
  return `
    <article class="card-titulo card-favorito">
      <a href="detalhes.html?id=${encodeURIComponent(item.id)}" aria-label="Ver detalhes de ${titulo}">
        <div class="capa-titulo capa-favorito">
          <img class="poster-card-img" src="${escaparFavorito(poster)}" alt="Pôster de ${titulo}" loading="lazy" decoding="async"
               onerror="this.onerror=null;this.src='assets/posters/placeholder.jpg';this.classList.add('poster-fallback')">
          <span class="capa-tipo">${escaparFavorito(nomeTipoFavorito(item.type))}</span>
          <strong>${titulo}</strong>
        </div>
        <div class="card-conteudo">
          <div class="card-meta"><span>${escaparFavorito(nomeTipoFavorito(item.type))}</span><span class="card-generos">${escaparFavorito(generos)}</span></div>
        </div>
      </a>
      <div class="favorito-titulo-rodape">
        <button class="favorito-remover" type="button" data-remover-favorito="${id}"
          aria-label="Remover ${titulo} dos favoritos" title="Remover dos favoritos">
          <span aria-hidden="true">♥</span>
        </button>
      </div>
    </article>`;
}

async function carregarFavoritos() {
  const mensagem = document.querySelector("#mensagem-favoritos");
  const lista = document.querySelector("#lista-favoritos");
  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return;
  }

  try {
    const dados = await apiRequest("/api/favorites");
    const itens = Array.isArray(dados.items) ? dados.items : [];
    lista.innerHTML = itens.map(criarCardFavorito).join("");
    lista.querySelectorAll(".poster-card-img").forEach(img => {
      img.addEventListener("error", () => {
        img.classList.add("poster-indisponivel");
        img.remove();
      }, { once: true });
    });
    if (!itens.length) {
      mensagem.className = "mensagem-favoritos vazio";
      mensagem.textContent = "Você ainda não salvou nenhum título. Explore o catálogo e toque em ♡ para guardar seus favoritos.";
    } else {
      mensagem.className = "mensagem-favoritos";
      mensagem.textContent = `${itens.length} ${itens.length === 1 ? "título salvo" : "títulos salvos"}.`;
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

document.querySelector("#lista-favoritos")?.addEventListener("click", async evento => {
  const botao = evento.target.closest("[data-remover-favorito]");
  if (!botao) return;
  botao.disabled = true;
  botao.classList.add("processando");
  try {
    await apiRequest(`/api/favorites/${encodeURIComponent(botao.dataset.removerFavorito)}`, { method: "DELETE" });
    await carregarFavoritos();
  } catch (erro) {
    botao.disabled = false;
    botao.classList.remove("processando");
    document.querySelector("#mensagem-favoritos").textContent = erro.message;
  }
});

document.querySelector("#botao-sair")?.addEventListener("click", () => {
  localStorage.removeItem("cinematch_token");
  location.href = "index.html";
});

carregarFavoritos();
