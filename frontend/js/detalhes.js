const paletasDetalhes = [
  ["#6e3f58", "#18223a"], ["#345d70", "#171d35"], ["#8a4b32", "#27172b"],
  ["#62508a", "#17172b"], ["#9a653d", "#282033"], ["#426a58", "#14252d"]
];

let tituloAtualId = "";
let notaAtual = 0;

function escaparDetalhe(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function nomeTipoDetalhe(tipo) {
  return ({ filme: "Filme", "série": "Série", anime: "Anime" })[tipo] || tipo;
}

function atualizarMenuDetalhes() {
  const area = document.querySelector("#acoes-autenticacao");
  const token = localStorage.getItem("cinematch_token");
  if (!area) return;

  if (token) {
    area.innerHTML = `
      <a class="link-entrar" href="conta.html">Minha conta</a>
      <button class="botao botao-topo" id="botao-sair-detalhes" type="button">Sair</button>
    `;
    document.querySelector("#botao-sair-detalhes")?.addEventListener("click", () => {
      localStorage.removeItem("cinematch_token");
      location.reload();
    });
  }
}

function definirNota(nota) {
  notaAtual = Number(nota);
  document.querySelector("#nota-selecionada").value = String(notaAtual);
  document.querySelectorAll(".estrela-opcao").forEach(botao => {
    const selecionada = Number(botao.dataset.nota) <= notaAtual;
    botao.classList.toggle("selecionada", selecionada);
    botao.setAttribute("aria-checked", Number(botao.dataset.nota) === notaAtual ? "true" : "false");
  });
}

function formatarData(data) {
  if (!data) return "";
  const dataValida = new Date(data.replace(" ", "T") + (data.includes("Z") ? "" : ""));
  if (Number.isNaN(dataValida.getTime())) return data;
  return dataValida.toLocaleDateString("pt-BR");
}

function renderizarAvaliacoes(dados) {
  const media = Number(dados.average || 0);
  document.querySelector("#media-avaliacoes").textContent = media ? media.toFixed(1).replace(".", ",") : "—";
  const total = Number(dados.total || 0);
  document.querySelector("#total-avaliacoes").textContent =
    `${total} ${total === 1 ? "avaliação" : "avaliações"}`;

  const lista = document.querySelector("#lista-avaliacoes");
  if (!Array.isArray(dados.items) || dados.items.length === 0) {
    lista.innerHTML = '<p class="estado-lista">Este título ainda não recebeu avaliações. Seja o primeiro a avaliar!</p>';
    return;
  }

  lista.innerHTML = dados.items.map(item => {
    const estrelas = "★".repeat(Number(item.score)) + "☆".repeat(5 - Number(item.score));
    const comentario = item.comment
      ? `<p class="avaliacao-comentario">${escaparDetalhe(item.comment)}</p>`
      : '<p class="avaliacao-sem-comentario">Avaliação sem comentário.</p>';

    return `
      <article class="avaliacao-item">
        <div class="avaliacao-cabecalho">
          <div>
            <div class="avaliacao-autor">${escaparDetalhe(item.user_name || "Usuário CineMatch")}</div>
            <div class="avaliacao-data">${escaparDetalhe(formatarData(item.updated_at || item.created_at))}</div>
          </div>
          <div class="avaliacao-nota" aria-label="${Number(item.score)} de 5 estrelas">${estrelas}</div>
        </div>
        ${comentario}
      </article>`;
  }).join("");
}

async function carregarListaAvaliacoes() {
  const lista = document.querySelector("#lista-avaliacoes");
  try {
    const dados = await apiRequest(`/api/ratings/${encodeURIComponent(tituloAtualId)}`);
    renderizarAvaliacoes(dados);
  } catch (erro) {
    lista.innerHTML = `<p class="estado-lista">Não foi possível carregar as avaliações: ${escaparDetalhe(erro.message)}</p>`;
  }
}

async function carregarMinhaAvaliacao() {
  const formulario = document.querySelector("#form-avaliacao");
  const avisoLogin = document.querySelector("#aviso-login-avaliacao");

  if (!localStorage.getItem("cinematch_token")) {
    formulario.hidden = true;
    avisoLogin.hidden = false;
    return;
  }

  avisoLogin.hidden = true;
  formulario.hidden = false;

  try {
    const avaliacao = await apiRequest(`/api/ratings/${encodeURIComponent(tituloAtualId)}/mine`);
    if (avaliacao) {
      definirNota(avaliacao.score);
      document.querySelector("#comentario-avaliacao").value = avaliacao.comment || "";
      document.querySelector("#titulo-formulario").textContent = "Edite sua avaliação";
      document.querySelector("#botao-enviar-avaliacao").textContent = "Atualizar avaliação";
      document.querySelector("#botao-excluir-avaliacao").hidden = false;
    }
  } catch (erro) {
    document.querySelector("#mensagem-avaliacao").textContent = erro.message;
  }
}

async function salvarAvaliacao(evento) {
  evento.preventDefault();
  const mensagem = document.querySelector("#mensagem-avaliacao");
  const botao = document.querySelector("#botao-enviar-avaliacao");

  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return;
  }
  if (!notaAtual) {
    mensagem.textContent = "Selecione uma nota de 1 a 5 estrelas.";
    return;
  }

  botao.disabled = true;
  mensagem.textContent = "Salvando avaliação...";

  try {
    const comentario = document.querySelector("#comentario-avaliacao").value.trim();
    await apiRequest(`/api/ratings/${encodeURIComponent(tituloAtualId)}`, {
      method: "PUT",
      body: JSON.stringify({ score: notaAtual, comment: comentario || null })
    });
    mensagem.textContent = "Sua avaliação foi salva com sucesso.";
    document.querySelector("#titulo-formulario").textContent = "Edite sua avaliação";
    document.querySelector("#botao-enviar-avaliacao").textContent = "Atualizar avaliação";
    document.querySelector("#botao-excluir-avaliacao").hidden = false;
    await carregarListaAvaliacoes();
  } catch (erro) {
    mensagem.textContent = erro.message;
  } finally {
    botao.disabled = false;
  }
}

async function excluirMinhaAvaliacao() {
  const botao = document.querySelector("#botao-excluir-avaliacao");
  const mensagem = document.querySelector("#mensagem-avaliacao");
  if (!confirm("Tem certeza de que deseja excluir sua avaliação?")) return;

  botao.disabled = true;
  try {
    await apiRequest(`/api/ratings/${encodeURIComponent(tituloAtualId)}`, { method: "DELETE" });
    notaAtual = 0;
    document.querySelector("#nota-selecionada").value = "";
    document.querySelector("#comentario-avaliacao").value = "";
    document.querySelectorAll(".estrela-opcao").forEach(estrela => {
      estrela.classList.remove("selecionada");
      estrela.setAttribute("aria-checked", "false");
    });
    document.querySelector("#titulo-formulario").textContent = "Deixe sua avaliação";
    document.querySelector("#botao-enviar-avaliacao").textContent = "Enviar avaliação";
    botao.hidden = true;
    mensagem.textContent = "Sua avaliação foi excluída.";
    await carregarListaAvaliacoes();
  } catch (erro) {
    mensagem.textContent = erro.message;
  } finally {
    botao.disabled = false;
  }
}

function urlImagemTmdb(caminho, tamanho = "w185") {
  return caminho ? `https://image.tmdb.org/t/p/${tamanho}${caminho}` : "";
}

function renderizarMetadados(meta) {
  const area = document.querySelector("#metadados-titulo");
  if (!area) return;

  const diretores = (meta.directors || []).filter(Boolean);
  const elenco = meta.cast || [];
  const provedores = meta.providers || [];

  const blocoDirecao = diretores.length
    ? `<div class="metadado-linha"><span class="metadado-rotulo">Direção</span><strong>${diretores.map(escaparDetalhe).join(", ")}</strong></div>`
    : "";

  const blocoElenco = elenco.length
    ? `<div class="metadado-elenco"><span class="metadado-rotulo">Elenco principal</span><div class="elenco-lista">${elenco.map(pessoa => `
        <span class="elenco-pessoa"><strong>${escaparDetalhe(pessoa.name)}</strong>${pessoa.character ? `<small>${escaparDetalhe(pessoa.character)}</small>` : ""}</span>
      `).join("")}</div></div>`
    : "";

  let blocoStreaming = "";
  if (provedores.length) {
    blocoStreaming = `
      <div class="metadado-streaming">
        <span class="metadado-rotulo">Onde assistir no Brasil</span>
        <div class="provedores-lista">
          ${provedores.map(provider => `
            <div class="provedor-item" title="${escaparDetalhe(provider.name)} · ${escaparDetalhe(provider.category)}">
              ${provider.logo
                ? `<img src="${escaparDetalhe(urlImagemTmdb(provider.logo || provider.logo_path, "w92"))}" alt="" loading="lazy">`
                : ""}
              <span>${escaparDetalhe(provider.name)}</span>
              <small>${escaparDetalhe(provider.category)}</small>
            </div>
          `).join("")}
        </div>
        ${meta.watch_link ? `<a class="link-disponibilidade" href="${escaparDetalhe(meta.watch_link)}" target="_blank" rel="noopener noreferrer">Ver opções e disponibilidade <span aria-hidden="true">↗</span></a>` : ""}
        <small class="credito-provedores">Disponibilidade fornecida pelo JustWatch via TMDB. Pode mudar conforme o plano e a região.</small>
      </div>`;
  } else {
    blocoStreaming = `
      <div class="metadado-streaming">
        <span class="metadado-rotulo">Onde assistir no Brasil</span>
        <p class="metadado-vazio">Nenhuma opção de streaming foi informada para este título no momento.</p>
      </div>`;
  }

  area.innerHTML = `${blocoDirecao}${blocoElenco}${blocoStreaming}`;
}

async function carregarMetadadosTitulo() {
  const area = document.querySelector("#metadados-titulo");
  if (!area) return;
  try {
    const meta = await apiRequest(`/api/catalog/${encodeURIComponent(tituloAtualId)}/metadata`);
    renderizarMetadados(meta);
  } catch (erro) {
    area.innerHTML = `
      <div class="metadado-streaming">
        <span class="metadado-rotulo">Informações adicionais</span>
        <p class="metadado-vazio">Não foi possível carregar elenco e disponibilidade agora. As informações básicas continuam disponíveis.</p>
      </div>`;
  }
}

async function configurarBotaoAssistido() {
  const botao = document.querySelector("#botao-assistido-detalhe");
  if (!botao) return;

  if (!localStorage.getItem("cinematch_token")) {
    botao.addEventListener("click", () => { location.href = "login.html"; });
    return;
  }

  botao.disabled = true;
  try {
    const dados = await apiRequest("/api/watched");
    const ids = dados.ids || (dados.items || []).map(item => item.id);
    const atualizar = assistido => {
      botao.classList.toggle("ativo", assistido);
      botao.setAttribute("aria-pressed", assistido ? "true" : "false");
      botao.textContent = assistido ? "✓ Assistido" : "◷ Já assisti";
      botao.dataset.assistido = assistido ? "true" : "false";
    };
    atualizar(ids.map(String).includes(String(tituloAtualId)));

    botao.addEventListener("click", async () => {
      if (botao.disabled) return;
      const estavaAssistido = botao.dataset.assistido === "true";
      botao.disabled = true;
      try {
        if (estavaAssistido) {
          await apiRequest(`/api/watched/${encodeURIComponent(tituloAtualId)}`, { method: "DELETE" });
        } else {
          await apiRequest(`/api/watched/${encodeURIComponent(tituloAtualId)}`, { method: "POST" });
        }
        atualizar(!estavaAssistido);
      } catch (erro) {
        alert(erro.message || "Não foi possível atualizar a marcação de assistido.");
      } finally {
        botao.disabled = false;
      }
    });
  } catch (erro) {
    botao.textContent = "↻ Tentar novamente";
    botao.title = erro.message || "Não foi possível consultar seus títulos assistidos.";
    botao.addEventListener("click", () => {
      botao.disabled = true;
      configurarBotaoAssistido();
    }, { once: true });
  } finally {
    botao.disabled = false;
  }
}

async function carregarDetalhes() {
  const estado = document.querySelector("#estado-detalhe");
  const area = document.querySelector("#detalhe");
  const secaoAvaliacoes = document.querySelector("#secao-avaliacoes");
  tituloAtualId = new URLSearchParams(location.search).get("id") || "";

  if (!tituloAtualId) {
    estado.textContent = "Nenhum título foi selecionado. Volte ao catálogo e escolha um título.";
    return;
  }

  try {
    const item = await apiRequest(`/api/catalog/${encodeURIComponent(tituloAtualId)}`);
    const poster = item.poster || `assets/posters/${item.id}.jpg`;
    const backdrop = item.backdrop || "";
    const imagemPoster = escaparDetalhe(poster);
    const imagemBackdrop = escaparDetalhe(backdrop);

    area.innerHTML = `
      <div class="detalhe-capa-fundo" ${backdrop ? `style="--detalhe-backdrop:url('${imagemBackdrop}')"` : ""} aria-hidden="true"></div>
      <div class="poster-detalhe">
        <img class="poster-detalhe-imagem" src="${imagemPoster}" alt="Pôster de ${escaparDetalhe(item.title)}" loading="eager">
        <span class="poster-tipo">${escaparDetalhe(nomeTipoDetalhe(item.type))}</span>
      </div>
      <div class="informacoes-detalhe">
        <span class="sobretitulo">${escaparDetalhe(nomeTipoDetalhe(item.type))} · ${escaparDetalhe(item.year)}</span>
        <h1>${escaparDetalhe(item.title)}</h1>
        <p class="sinopse-detalhe">${escaparDetalhe(item.synopsis)}</p>
        <div class="generos-detalhe">
          ${(item.genres || []).map(genero => `<span class="genero-detalhe">${escaparDetalhe(genero)}</span>`).join("")}
        </div>
        <div class="acoes-detalhe">
          <a class="botao botao-secundario" href="index.html#catalogo">← Voltar ao catálogo</a>
          <a class="botao botao-secundario" href="https://www.themoviedb.org/${item.type === "filme" ? "movie" : "tv"}/${encodeURIComponent(item.tmdb_id)}" target="_blank" rel="noopener noreferrer">Mais informações ↗</a>
          <button class="botao botao-secundario botao-assistido-detalhe" id="botao-assistido-detalhe" type="button" aria-pressed="false">◷ Já assisti</button>
          <button class="botao botao-secundario botao-lista-detalhe" id="botao-lista-detalhe" data-lista-id="${escaparDetalhe(item.id)}" type="button" aria-pressed="false">+ Salvar na lista</button>
        </div>
        <div id="metadados-titulo" class="metadados-titulo" aria-live="polite">
          <p class="metadado-vazio">Carregando elenco e plataformas disponíveis...</p>
        </div>
        <p class="credito-tmdb">Dados: <a href="https://www.themoviedb.org/" target="_blank" rel="noopener noreferrer">TMDB</a>. Disponibilidade: <a href="https://www.justwatch.com/br" target="_blank" rel="noopener noreferrer">JustWatch</a>. Este produto utiliza a API do TMDB, mas não é endossado nem certificado pelo TMDB.</p>
      </div>`;

    const imagem = area.querySelector(".poster-detalhe-imagem");
    imagem.addEventListener("error", () => {
      imagem.remove();
      area.querySelector(".poster-detalhe").classList.add("poster-sem-imagem");
    }, { once: true });

    document.title = `${item.title} | CineMatch IA`;
    estado.hidden = true;
    area.hidden = false;
    secaoAvaliacoes.hidden = false;

    await window.sincronizarBotoesLista?.(area);
    await configurarBotaoAssistido();
    await Promise.all([
      carregarListaAvaliacoes(),
      carregarMinhaAvaliacao(),
      carregarMetadadosTitulo()
    ]);
  } catch (erro) {
    estado.textContent = `Não foi possível carregar este título: ${erro.message}`;
  }
}

document.querySelector("#seletor-estrelas")?.addEventListener("click", evento => {
  const botao = evento.target.closest("[data-nota]");
  if (botao) definirNota(botao.dataset.nota);
});
document.querySelector("#form-avaliacao")?.addEventListener("submit", salvarAvaliacao);
document.querySelector("#botao-excluir-avaliacao")?.addEventListener("click", excluirMinhaAvaliacao);

atualizarMenuDetalhes();
carregarDetalhes();
