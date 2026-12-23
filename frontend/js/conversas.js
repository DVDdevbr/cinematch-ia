(() => {
  const seletor = document.querySelector("#seletor-conversas");
  const mensagens = document.querySelector("#mensagens-chat");
  const formulario = document.querySelector("#form-chat");
  const campo = document.querySelector("#campo-mensagem-chat");
  const botaoEnviar = document.querySelector("#botao-enviar-chat");
  const botaoNova = document.querySelector("#botao-nova-conversa");
  const botaoContinuar = document.querySelector("#botao-continuar-conversa");
  const botaoEncerrar = document.querySelector("#botao-encerrar-conversa");
  const botaoExcluir = document.querySelector("#botao-excluir-conversa");
  const status = document.querySelector("#status-chat");

  if (!seletor || !mensagens || !formulario) return;

  let conversaAtual = null;
  let enviando = false;
  let feedbackPorTitulo = new Map();

  function chaveFeedback(messageId, titleId) {
    return `${messageId}:${titleId}`;
  }

  function escapar(valor) {
    return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[caractere]);
  }

  function atualizarControles() {
    const ativa = Boolean(conversaAtual && conversaAtual.status === "active");
    campo.disabled = !ativa || enviando;
    botaoEnviar.disabled = !ativa || enviando;
    botaoEncerrar.disabled = !ativa || enviando;
    if (botaoExcluir) botaoExcluir.disabled = !conversaAtual || enviando;
    seletor.disabled = enviando;
    botaoNova.disabled = enviando;
    if (botaoContinuar) {
      botaoContinuar.disabled = enviando || !seletor.value;
      botaoContinuar.title = seletor.value ? "Abrir e retomar a conversa selecionada" : "Escolha uma conversa salva";
    }
  }

  function mostrarVazio(titulo = "Comece uma conversa", descricao = "Crie uma nova conversa e diga o que está procurando. A IA vai manter o contexto enquanto ela estiver aberta.") {
    mensagens.innerHTML = `<div class="chat-vazio"><span>✦</span><h3>${escapar(titulo)}</h3><p>${escapar(descricao)}</p></div>`;
  }

  function criarCartoes(recomendacoes) {
    if (!Array.isArray(recomendacoes) || !recomendacoes.length) return null;
    const grade = document.createElement("div");
    grade.className = "chat-recomendacoes";
    recomendacoes.forEach(item => {
      const card = document.createElement("article");
      card.className = "chat-card-titulo";
      const imagem = document.createElement("img");
      imagem.src = item.poster || `assets/posters/${encodeURIComponent(item.id)}.jpg`;
      imagem.alt = `Pôster de ${item.title || "título recomendado"}`;
      imagem.loading = "lazy";
      imagem.onerror = () => { imagem.hidden = true; };
      const corpo = document.createElement("div");
      const titulo = document.createElement("strong");
      titulo.textContent = item.title || "Título recomendado";
      const tipo = document.createElement("small");
      tipo.textContent = [item.type, item.year].filter(Boolean).join(" · ");
      const motivo = document.createElement("p");
      motivo.textContent = item.reason || "Sugestão baseada no contexto da conversa.";
      const link = document.createElement("a");
      link.href = `detalhes.html?id=${encodeURIComponent(item.id)}`;
      link.textContent = "Ver detalhes →";
      corpo.append(titulo, tipo, motivo, link);

      if (item.feedbackMessageId) {
        const feedbackAtual = feedbackPorTitulo.get(chaveFeedback(item.feedbackMessageId, item.id));
        const acoes = document.createElement("div");
        acoes.className = "acoes-feedback";

        const motivoSelect = document.createElement("select");
        motivoSelect.className = "motivo-feedback";
        motivoSelect.setAttribute("aria-label", `Motivo opcional do feedback sobre ${item.title || "este título"}`);
        [
          ["", "Motivo (opcional)"],
          ["Já assisti", "Já assisti"],
          ["Não gosto do gênero", "Não gosto do gênero"],
          ["Não gostei da história", "Não gostei da história"],
          ["Não combina com meu perfil", "Não combina com meu perfil"],
          ["Outro", "Outro"]
        ].forEach(([value, label]) => {
          const option = document.createElement("option");
          option.value = value;
          option.textContent = label;
          motivoSelect.append(option);
        });
        if (feedbackAtual?.reason) motivoSelect.value = feedbackAtual.reason;
        motivoSelect.hidden = feedbackAtual?.value !== "dislike";

        const gostei = document.createElement("button");
        gostei.type = "button";
        gostei.className = `botao-feedback ${feedbackAtual?.value === "like" ? "selecionado" : ""}`;
        gostei.dataset.feedback = "like";
        gostei.dataset.messageId = String(item.feedbackMessageId);
        gostei.dataset.titleId = String(item.id);
        gostei.textContent = feedbackAtual?.value === "like" ? "✓ Gostei" : "👍 Gostei";

        const naoGostei = document.createElement("button");
        naoGostei.type = "button";
        naoGostei.className = `botao-feedback ${feedbackAtual?.value === "dislike" ? "selecionado" : ""}`;
        naoGostei.dataset.feedback = "dislike";
        naoGostei.dataset.messageId = String(item.feedbackMessageId);
        naoGostei.dataset.titleId = String(item.id);
        naoGostei.textContent = feedbackAtual?.value === "dislike" ? "✓ Não gostei" : "👎 Não gostei";

        const confirmar = document.createElement("button");
        confirmar.type = "button";
        confirmar.className = "botao-feedback confirmar-feedback";
        confirmar.dataset.confirmarFeedback = "true";
        confirmar.textContent = "Confirmar";
        confirmar.hidden = feedbackAtual?.value !== "dislike";

        acoes.append(gostei, naoGostei, motivoSelect, confirmar);
        corpo.append(acoes);
      }

      card.append(imagem, corpo);
      grade.append(card);
    });
    return grade;
  }

  function adicionarMensagem(item) {
    const linha = document.createElement("article");
    linha.className = `mensagem-chat ${item.role === "assistant" ? "mensagem-assistente" : "mensagem-usuario"}`;
    const identificacao = document.createElement("span");
    identificacao.className = "autor-mensagem-chat";
    identificacao.textContent = item.role === "assistant" ? "CineMatch IA" : "Você";
    const texto = document.createElement("p");
    texto.className = "texto-mensagem-chat";
    texto.textContent = item.content || "";
    linha.append(identificacao, texto);

    if (item.role === "assistant") {
      const recomendacoes = item.recommendations || item.metadata?.recommendations || [];
      const reassistir = item.rewatch_recommendations || item.metadata?.rewatch_recommendations || [];
      const adicionarSecao = (titulo, lista) => {
        if (!Array.isArray(lista) || !lista.length) return;
        const secao = document.createElement("section");
        secao.className = "chat-secao-recomendacoes";
        const cabecalho = document.createElement("h4");
        cabecalho.className = "chat-titulo-recomendacoes";
        cabecalho.textContent = titulo;
        secao.append(cabecalho);
        const cartoes = criarCartoes(lista.map(recomendacao => ({
          ...recomendacao,
          feedbackMessageId: item.id
        })));
        if (cartoes) secao.append(cartoes);
        linha.append(secao);
      };
      adicionarSecao("Sugestões para você", recomendacoes);
      adicionarSecao("Talvez queira reassistir", reassistir);
    }
    mensagens.append(linha);
  }

  async function carregarListaConversas(idPreferido = null) {
    const dados = await apiRequest("/api/conversations");
    const itens = dados.items || [];
    seletor.innerHTML = '<option value="">Selecione uma conversa</option>';
    itens.forEach(item => {
      const option = document.createElement("option");
      option.value = String(item.id);
      const estado = item.status === "closed" ? " · encerrada" : "";
      option.textContent = `${item.title || "Nova conversa"}${estado}`;
      seletor.append(option);
    });

    let alvo = idPreferido ? itens.find(item => String(item.id) === String(idPreferido)) : null;
    if (!alvo) alvo = itens.find(item => item.status === "active") || itens[0] || null;
    if (alvo) {
      seletor.value = String(alvo.id);
      await abrirConversa(alvo.id);
    } else {
      conversaAtual = null;
      seletor.value = "";
      mostrarVazio();
      atualizarControles();
    }
  }

  async function abrirConversa(id) {
    if (!id) return;
    const dados = await apiRequest(`/api/conversations/${encodeURIComponent(id)}`);
    conversaAtual = dados;
    feedbackPorTitulo = new Map();
    try {
      const feedback = await apiRequest(`/api/feedback?conversation_id=${encodeURIComponent(id)}`);
      (feedback.items || []).forEach(item => {
        feedbackPorTitulo.set(chaveFeedback(item.message_id, item.title_id), item);
      });
    } catch (erro) {
      console.warn("Não foi possível carregar os feedbacks desta conversa:", erro);
    }
    mensagens.replaceChildren();
    if (Array.isArray(dados.messages) && dados.messages.length) {
      dados.messages.forEach(adicionarMensagem);
    } else {
      mostrarVazio("Conversa iniciada", "Envie sua primeira mensagem. A IA vai usar as próximas mensagens para manter o contexto.");
    }
    mensagens.scrollTop = mensagens.scrollHeight;
    atualizarControles();
  }

  async function criarConversa() {
    try {
      status.textContent = "Criando conversa...";
      const dados = await apiRequest("/api/conversations", {
        method: "POST",
        body: JSON.stringify({ title: "Nova conversa" })
      });
      await carregarListaConversas(dados.id);
      status.textContent = "Nova conversa pronta.";
      campo.focus();
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível criar a conversa.";
    }
  }

  async function enviarMensagem(evento) {
    evento.preventDefault();
    if (enviando) return;
    const conteudo = campo.value.trim();
    if (!conteudo) return;

    try {
      if (!conversaAtual) {
        const nova = await apiRequest("/api/conversations", {
          method: "POST",
          body: JSON.stringify({ title: "Nova conversa" })
        });
        await carregarListaConversas(nova.id);
      }
      if (!conversaAtual || conversaAtual.status !== "active") {
        status.textContent = "Esta conversa está encerrada. Inicie uma nova conversa para continuar.";
        return;
      }

      enviando = true;
      atualizarControles();
      status.textContent = "A Gemini está pensando...";
      botaoEnviar.textContent = "Aguarde...";
      const resposta = await apiRequest(`/api/conversations/${conversaAtual.id}/chat`, {
        method: "POST",
        body: JSON.stringify({ content: conteudo })
      });
      if (mensagens.querySelector(".chat-vazio")) mensagens.replaceChildren();
      adicionarMensagem(resposta.user_message);
      adicionarMensagem({
        ...resposta.assistant_message,
        recommendations: resposta.recommendations || resposta.assistant_message?.metadata?.recommendations,
        rewatch_recommendations: resposta.rewatch_recommendations || resposta.assistant_message?.metadata?.rewatch_recommendations
      });
      campo.value = "";
      mensagens.scrollTop = mensagens.scrollHeight;
      await carregarListaConversas(conversaAtual.id);
      status.textContent = "Resposta salva nesta conversa.";
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível enviar a mensagem.";
    } finally {
      enviando = false;
      botaoEnviar.textContent = "Enviar mensagem ➤";
      atualizarControles();
      campo.focus();
    }
  }

  async function encerrarConversa() {
    if (!conversaAtual || conversaAtual.status !== "active") return;
    try {
      await apiRequest(`/api/conversations/${conversaAtual.id}/close`, { method: "POST" });
      status.textContent = "Conversa encerrada. O histórico continua disponível para consulta.";
      await carregarListaConversas(conversaAtual.id);
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível encerrar a conversa.";
    }
  }

  async function excluirConversa() {
    if (!conversaAtual || enviando) return;
    const id = conversaAtual.id;
    const titulo = conversaAtual.title || "esta conversa";
    const confirmado = window.confirm(
      `Excluir permanentemente \"${titulo}\"? Todas as mensagens e avaliações desta conversa também serão removidas. Esta ação não pode ser desfeita.`
    );
    if (!confirmado) return;

    if (botaoExcluir) botaoExcluir.disabled = true;
    status.textContent = "Excluindo conversa...";
    try {
      await apiRequest(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
      conversaAtual = null;
      feedbackPorTitulo.clear();
      campo.value = "";
      await carregarListaConversas();
      status.textContent = "Conversa excluída com sucesso.";
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível excluir a conversa.";
      atualizarControles();
    }
  }

  async function salvarFeedback(botao, valor, motivo = null) {
    if (!conversaAtual || !botao?.dataset.messageId || !botao?.dataset.titleId) return;
    const cartao = botao.closest(".chat-card-titulo");
    if (!cartao) return;
    const acoes = cartao.querySelectorAll("button[data-feedback], button[data-confirmar-feedback]");
    acoes.forEach(item => { item.disabled = true; });
    try {
      const salvo = await apiRequest("/api/feedback", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: conversaAtual.id,
          message_id: Number(botao.dataset.messageId),
          title_id: botao.dataset.titleId,
          value: valor,
          reason: motivo || null
        })
      });
      feedbackPorTitulo.set(chaveFeedback(salvo.message_id, salvo.title_id), salvo);
      const gostei = cartao.querySelector('button[data-feedback="like"]');
      const naoGostei = cartao.querySelector('button[data-feedback="dislike"]');
      const seletorMotivo = cartao.querySelector(".motivo-feedback");
      const confirmar = cartao.querySelector("[data-confirmar-feedback]");
      gostei.classList.toggle("selecionado", salvo.value === "like");
      naoGostei.classList.toggle("selecionado", salvo.value === "dislike");
      gostei.textContent = salvo.value === "like" ? "✓ Gostei" : "👍 Gostei";
      naoGostei.textContent = salvo.value === "dislike" ? "✓ Não gostei" : "👎 Não gostei";
      if (seletorMotivo) {
        seletorMotivo.hidden = salvo.value !== "dislike";
        seletorMotivo.value = salvo.reason || "";
      }
      if (confirmar) confirmar.hidden = salvo.value !== "dislike";
      status.textContent = "Feedback registrado. Obrigado por ajudar a melhorar as recomendações!";
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível registrar seu feedback.";
    } finally {
      acoes.forEach(item => { item.disabled = false; });
    }
  }

  mensagens.addEventListener("click", async evento => {
    const botao = evento.target.closest("button[data-feedback], button[data-confirmar-feedback]");
    if (!botao || !conversaAtual) return;
    const cartao = botao.closest(".chat-card-titulo");
    if (!cartao) return;

    if (botao.dataset.feedback === "dislike") {
      const seletorMotivo = cartao.querySelector(".motivo-feedback");
      const confirmar = cartao.querySelector("[data-confirmar-feedback]");
      if (seletorMotivo) seletorMotivo.hidden = false;
      if (confirmar) confirmar.hidden = false;
      seletorMotivo?.focus();
      status.textContent = "Se quiser, escolha o motivo e confirme sua avaliação.";
      return;
    }

    if (botao.dataset.feedback === "like") {
      await salvarFeedback(botao, "like", null);
      return;
    }

    if (botao.hasAttribute("data-confirmar-feedback")) {
      const naoGostei = cartao.querySelector('button[data-feedback="dislike"]');
      const motivo = cartao.querySelector(".motivo-feedback")?.value || "";
      await salvarFeedback(naoGostei, "dislike", motivo);
    }
  });

  seletor.addEventListener("change", () => {
    atualizarControles();
    status.textContent = seletor.value
      ? "Conversa selecionada. Clique em Continuar conversa para abri-la."
      : "";
  });

  async function continuarConversaSelecionada() {
    const id = seletor.value;
    if (!id || enviando) return;
    try {
      botaoContinuar.disabled = true;
      status.textContent = "Abrindo conversa...";
      // O endpoint reativa conversas encerradas para que o usuário possa realmente retomá-las.
      await apiRequest(`/api/conversations/${encodeURIComponent(id)}/resume`, { method: "POST" });
      await carregarListaConversas(id);
      status.textContent = "Conversa retomada. O contexto anterior foi preservado.";
      if (conversaAtual?.status === "active") campo.focus();
    } catch (erro) {
      status.textContent = erro.message || "Não foi possível retomar esta conversa.";
      atualizarControles();
    }
  }

  botaoNova.addEventListener("click", criarConversa);
  if (botaoContinuar) botaoContinuar.addEventListener("click", continuarConversaSelecionada);
  botaoEncerrar.addEventListener("click", encerrarConversa);
  if (botaoExcluir) botaoExcluir.addEventListener("click", excluirConversa);
  formulario.addEventListener("submit", enviarMensagem);

  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return;
  }
  carregarListaConversas().catch(erro => {
    status.textContent = erro.message || "Não foi possível carregar suas conversas.";
  });
})();
