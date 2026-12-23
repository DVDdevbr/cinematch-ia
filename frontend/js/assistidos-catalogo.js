(function () {
  const idsAssistidos = new Set();
  let assistidosCarregados = false;
  let carregando = false;

  function atualizarBotao(botao, assistido) {
    botao.classList.toggle("ativo", assistido);
    botao.setAttribute("aria-pressed", assistido ? "true" : "false");
    botao.setAttribute("aria-label", assistido ? "Desmarcar como assistido" : "Marcar como assistido");
    botao.dataset.estado = assistido ? "assistido" : "nao-assistido";
    botao.innerHTML = `<span aria-hidden="true">${assistido ? "✓" : "◷"}</span><span>${assistido ? "Assistido" : "Já assisti"}</span>`;
  }

  function sincronizarBotoes() {
    document.querySelectorAll("#catalogo-lista [data-assistido-id]").forEach(botao => {
      atualizarBotao(botao, idsAssistidos.has(String(botao.dataset.assistidoId)));
      botao.disabled = false;
    });
  }

  async function carregarIdsAssistidos() {
    if (carregando) return;
    carregando = true;
    if (!localStorage.getItem("cinematch_token")) {
      assistidosCarregados = true;
      carregando = false;
      return;
    }

    try {
      const dados = await apiRequest("/api/watched");
      idsAssistidos.clear();
      (dados.ids || (dados.items || []).map(item => item.id))
        .forEach(id => idsAssistidos.add(String(id)));
    } catch (erro) {
      // O catálogo continua acessível mesmo quando a sessão não está disponível.
    } finally {
      assistidosCarregados = true;
      carregando = false;
      sincronizarBotoes();
    }
  }

  function adicionarBotoes() {
    document.querySelectorAll("#catalogo-lista [data-assistido-id]").forEach(botao => {
      atualizarBotao(botao, idsAssistidos.has(String(botao.dataset.assistidoId)));
      botao.disabled = Boolean(localStorage.getItem("cinematch_token")) && !assistidosCarregados;
    });
  }

  document.addEventListener("click", async evento => {
    const botao = evento.target instanceof Element ? evento.target.closest("[data-assistido-id]") : null;
    if (!botao) return;
    evento.preventDefault();
    evento.stopPropagation();
    evento.stopImmediatePropagation();

    if (!localStorage.getItem("cinematch_token")) {
      location.href = "login.html";
      return;
    }
    if (!assistidosCarregados || botao.disabled) return;

    const id = String(botao.dataset.assistidoId);
    const estavaAssistido = idsAssistidos.has(id);
    botao.disabled = true;
    botao.classList.add("processando");

    try {
      if (estavaAssistido) {
        await apiRequest(`/api/watched/${encodeURIComponent(id)}`, { method: "DELETE" });
        idsAssistidos.delete(id);
      } else {
        await apiRequest(`/api/watched/${encodeURIComponent(id)}`, { method: "POST" });
        idsAssistidos.add(id);
      }
      atualizarBotao(botao, !estavaAssistido);
    } catch (erro) {
      alert(erro.message || "Não foi possível atualizar seus títulos assistidos.");
      assistidosCarregados = false;
      await carregarIdsAssistidos();
    } finally {
      botao.classList.remove("processando");
      botao.disabled = false;
    }
  }, true);

  const area = document.querySelector("#catalogo-lista");
  if (area) {
    new MutationObserver(adicionarBotoes).observe(area, { childList: true });
    adicionarBotoes();
    carregarIdsAssistidos().then(adicionarBotoes);
  }
})();
