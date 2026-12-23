(function () {
  const idsSalvos = new Set();
  let listaCarregada = false;
  let carregando = false;

  function atualizarBotao(botao, salvo) {
    const estado = salvo ? "salvo" : "nao-salvo";
    if (botao.dataset.estado === estado) return;
    botao.dataset.estado = estado;
    botao.classList.toggle("ativo", salvo);
    botao.setAttribute("aria-pressed", salvo ? "true" : "false");
    botao.setAttribute("aria-label", salvo ? "Remover da lista" : "Salvar na lista");
    botao.innerHTML = `<span aria-hidden="true">${salvo ? "✓" : "+"}</span><span>${salvo ? "Na sua lista" : "Salvar na lista"}</span>`;
  }

  function sincronizar(container = document) {
    container.querySelectorAll("[data-lista-id]").forEach(botao => {
      const id = String(botao.dataset.listaId);
      atualizarBotao(botao, idsSalvos.has(id));
      botao.disabled = Boolean(localStorage.getItem("cinematch_token")) && !listaCarregada;
    });
  }

  async function carregarIds() {
    if (carregando || listaCarregada) return;
    carregando = true;
    if (!localStorage.getItem("cinematch_token")) {
      listaCarregada = true;
      carregando = false;
      sincronizar();
      return;
    }
    try {
      const dados = await apiRequest("/api/lists");
      idsSalvos.clear();
      (dados.ids || (dados.items || []).map(item => item.id))
        .forEach(id => idsSalvos.add(String(id)));
    } catch (erro) {
      // A navegação pública continua disponível se a sessão expirar.
    } finally {
      listaCarregada = true;
      carregando = false;
      sincronizar();
    }
  }

  function adicionarBotoesCatalogo() {
    sincronizar(document.querySelector("#catalogo-lista") || document);
  }

  document.addEventListener("click", async evento => {
    const botao = evento.target instanceof Element ? evento.target.closest("[data-lista-id]") : null;
    if (!botao) return;
    evento.preventDefault();
    evento.stopPropagation();
    evento.stopImmediatePropagation();
    if (!localStorage.getItem("cinematch_token")) {
      location.href = "login.html";
      return;
    }
    if (!listaCarregada || botao.disabled) return;

    const id = String(botao.dataset.listaId);
    const estavaSalvo = idsSalvos.has(id);
    botao.disabled = true;
    botao.classList.add("processando");
    try {
      if (estavaSalvo) {
        await apiRequest(`/api/lists/${encodeURIComponent(id)}`, { method: "DELETE" });
        idsSalvos.delete(id);
      } else {
        await apiRequest(`/api/lists/${encodeURIComponent(id)}`, { method: "POST" });
        idsSalvos.add(id);
      }
      document.querySelectorAll("[data-lista-id]").forEach(item => {
        if (String(item.dataset.listaId) === id) atualizarBotao(item, !estavaSalvo);
      });
    } catch (erro) {
      alert(erro.message || "Não foi possível atualizar sua lista.");
      listaCarregada = false;
      await carregarIds();
    } finally {
      botao.classList.remove("processando");
      botao.disabled = false;
    }
  }, true);

  window.sincronizarBotoesLista = async function (container = document) {
    await carregarIds();
    sincronizar(container);
  };

  const area = document.querySelector("#catalogo-lista");
  if (area) {
    new MutationObserver(adicionarBotoesCatalogo).observe(area, { childList: true });
    adicionarBotoesCatalogo();
  }
  carregarIds().then(() => {
    adicionarBotoesCatalogo();
    sincronizar();
  });
})();
