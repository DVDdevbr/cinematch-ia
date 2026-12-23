(function () {
  const idsFavoritos = new Set();
  let favoritosCarregados = false;
  let carregando = false;

  function atualizarBotao(botao, salvo) {
    botao.classList.toggle("ativo", salvo);
    botao.setAttribute("aria-pressed", salvo ? "true" : "false");
    botao.setAttribute("aria-label", salvo ? "Remover dos favoritos" : "Adicionar aos favoritos");
    botao.dataset.estado = salvo ? "salvo" : "nao-salvo";
    botao.innerHTML = `<span class="favorito-coracao" aria-hidden="true">${salvo ? "♥" : "♡"}</span><span class="favorito-texto">${salvo ? "Salvo" : "Favoritar"}</span>`;
  }

  function sincronizarBotoes() {
    document.querySelectorAll("#catalogo-lista [data-favorito-id]").forEach(botao => {
      atualizarBotao(botao, idsFavoritos.has(String(botao.dataset.favoritoId)));
      botao.disabled = false;
    });
  }

  async function carregarIdsFavoritos() {
    if (carregando) return;
    carregando = true;
    if (!localStorage.getItem("cinematch_token")) {
      favoritosCarregados = true;
      carregando = false;
      return;
    }
    try {
      const dados = await apiRequest("/api/favorites");
      idsFavoritos.clear();
      (dados.items || []).forEach(item => idsFavoritos.add(String(item.id)));
    } catch (erro) {
      // A navegação do catálogo continua disponível se a sessão expirar.
    } finally {
      favoritosCarregados = true;
      carregando = false;
      sincronizarBotoes();
    }
  }

  function adicionarBotoes() {
    document.querySelectorAll("#catalogo-lista [data-favorito-id]").forEach(botao => {
      atualizarBotao(botao, idsFavoritos.has(String(botao.dataset.favoritoId)));
      botao.disabled = Boolean(localStorage.getItem("cinematch_token")) && !favoritosCarregados;
    });
  }

  document.addEventListener("click", async evento => {
    const botao = evento.target instanceof Element ? evento.target.closest("[data-favorito-id]") : null;
    if (!botao) return;
    evento.preventDefault();
    evento.stopPropagation();
    evento.stopImmediatePropagation();
    if (!localStorage.getItem("cinematch_token")) {
      location.href = "login.html";
      return;
    }
    if (!favoritosCarregados || botao.disabled) return;

    const id = String(botao.dataset.favoritoId);
    const estavaSalvo = idsFavoritos.has(id);
    botao.disabled = true;
    botao.classList.add("processando");
    try {
      if (estavaSalvo) {
        await apiRequest(`/api/favorites/${encodeURIComponent(id)}`, { method: "DELETE" });
        idsFavoritos.delete(id);
      } else {
        await apiRequest(`/api/favorites/${encodeURIComponent(id)}`, { method: "POST" });
        idsFavoritos.add(id);
      }
      atualizarBotao(botao, !estavaSalvo);
    } catch (erro) {
      alert(erro.message || "Não foi possível atualizar seus favoritos.");
      // Reconsulta o backend para não deixar a interface fora de sincronia.
      favoritosCarregados = false;
      await carregarIdsFavoritos();
    } finally {
      botao.classList.remove("processando");
      botao.disabled = false;
    }
  }, true);

  const area = document.querySelector("#catalogo-lista");
  if (area) {
    // Observa somente a lista de cards. Observar também os descendentes causa
    // um ciclo infinito: atualizarBotao altera o conteúdo do botão e dispara
    // novamente o MutationObserver, travando a página.
    new MutationObserver(adicionarBotoes).observe(area, { childList: true });
    adicionarBotoes();
    carregarIdsFavoritos().then(adicionarBotoes);
  }
})();
