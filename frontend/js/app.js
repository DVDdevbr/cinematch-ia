let tipoAtual = "";
let temporizadorBusca;

// Paletas próprias para diferenciar visualmente os títulos do catálogo.
const paletasCapas = [
  ["#6e3f58", "#18223a"], ["#345d70", "#171d35"], ["#8a4b32", "#27172b"],
  ["#62508a", "#17172b"], ["#9a653d", "#282033"], ["#426a58", "#14252d"],
  ["#765044", "#1c1b2d"], ["#3e5485", "#15182b"], ["#8b3f50", "#20172b"],
  ["#596b42", "#17212a"], ["#805c36", "#282039"], ["#4c6579", "#171b2d"]
];

function escapar(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, caractere => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[caractere]);
}

function obterPaleta(item, indice) {
  const numero = [...String(item.id || item.title)].reduce((total, letra) => total + letra.charCodeAt(0), 0);
  return paletasCapas[(numero + indice) % paletasCapas.length];
}

function nomeTipo(tipo) {
  return ({ filme: "Filme", "série": "Série", anime: "Anime" })[tipo] || tipo;
}

function criarCard(item, indice) {
  const generos = Array.isArray(item.genres) ? item.genres.slice(0, 2).join(" · ") : "";
  const simbolo = item.type === "anime" ? "✧" : item.type === "série" ? "◈" : "✦";
  const caminhoPoster = item.poster || `assets/posters/${item.id}.jpg`;

  return `
    <article class="card-titulo">
      <a href="detalhes.html?id=${encodeURIComponent(item.id)}" aria-label="Ver detalhes de ${escapar(item.title)}">
        <div class="capa-titulo">
          <img class="poster-card-img" src="${escapar(caminhoPoster)}"
               alt="Pôster de ${escapar(item.title)}" loading="lazy" decoding="async">
          <span class="capa-ano">${escapar(item.year)}</span>
          <span class="capa-simbolo" aria-hidden="true">${simbolo}</span>
          <span class="capa-tipo">${escapar(nomeTipo(item.type))}</span>
          <strong>${escapar(item.title)}</strong>
        </div>
        <div class="card-conteudo">
          <div class="card-meta"><span>${escapar(nomeTipo(item.type))}</span><span class="card-generos">${escapar(generos)}</span></div>
          <h3 title="${escapar(item.title)}">${escapar(item.title)}</h3>
          <span class="card-link">Ver detalhes <span aria-hidden="true">→</span></span>
        </div>
      </a>
      <div class="acoes-card-catalogo" aria-label="Ações do título">
        <button class="botao-favorito" type="button" data-favorito-id="${escapar(item.id)}" aria-pressed="false"><span class="favorito-coracao" aria-hidden="true">♡</span><span class="favorito-texto">Favoritar</span></button>
        <button class="botao-assistido" type="button" data-assistido-id="${escapar(item.id)}" aria-pressed="false"><span aria-hidden="true">◷</span><span>Já assisti</span></button>
        <button class="botao-lista" type="button" data-lista-id="${escapar(item.id)}" aria-pressed="false"><span aria-hidden="true">+</span><span>Salvar na lista</span></button>
      </div>
    </article>`;
}

async function carregarCatalogo() {
  const area = document.querySelector("#catalogo-lista");
  if (!area) return;

  const busca = document.querySelector("#busca")?.value.trim() || "";
  area.innerHTML = '<div class="estado-carregamento"><span class="spinner"></span> Carregando títulos...</div>';

  try {
    const parametros = new URLSearchParams();
    if (tipoAtual) parametros.set("type", tipoAtual);
    if (busca) parametros.set("q", busca);

    const dados = await apiRequest(`/api/catalog?${parametros.toString()}`);
    const itens = Array.isArray(dados.items) ? dados.items : [];
    const contador = document.querySelector("#total-titulos");
    if (contador) contador.textContent = dados.total ?? itens.length;

    if (!itens.length) {
      area.innerHTML = '<div class="estado-vazio">Nenhum título encontrado. Tente outra busca ou categoria.</div>';
      return;
    }

    area.innerHTML = itens.map(criarCard).join("");

    // Mantém o card utilizável caso um arquivo de imagem esteja ausente ou corrompido.
    area.querySelectorAll(".poster-card-img").forEach(imagem => {
      imagem.addEventListener("error", () => {
        imagem.closest(".capa-titulo")?.classList.add("poster-indisponivel");
        imagem.remove();
      }, { once: true });
    });
  } catch (erro) {
    area.innerHTML = `<div class="estado-erro">Não foi possível carregar o catálogo: ${escapar(erro.message)}</div>`;
  }
}

// Filtros de categoria.
document.querySelectorAll(".filtro").forEach(botao => {
  botao.addEventListener("click", () => {
    document.querySelectorAll(".filtro").forEach(item => item.classList.remove("ativo"));
    botao.classList.add("ativo");
    tipoAtual = botao.dataset.tipo || "";
    carregarCatalogo();
  });
});

// Pequeno atraso para evitar uma requisição a cada tecla digitada.
document.querySelector("#busca")?.addEventListener("input", () => {
  clearTimeout(temporizadorBusca);
  temporizadorBusca = setTimeout(carregarCatalogo, 250);
});

// Atalho de teclado para acessar a pesquisa.
document.addEventListener("keydown", evento => {
  if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "k") {
    evento.preventDefault();
    document.querySelector("#busca")?.focus();
  }
});

async function carregarDetalhe() {
  const area = document.querySelector("#detalhe");
  if (!area) return;

  const id = new URLSearchParams(location.search).get("id");
  if (!id) {
    area.textContent = "Nenhum título foi selecionado.";
    return;
  }

  try {
    const item = await apiRequest(`/api/catalog/${encodeURIComponent(id)}`);
    area.innerHTML = `
      <div class="sobretitulo">${escapar(nomeTipo(item.type))} · ${escapar(item.year)}</div>
      <h1>${escapar(item.title)}</h1>
      <p>${escapar(item.synopsis)}</p>
      <p>Gêneros: ${(item.genres || []).map(escapar).join(" · ")}</p>
      <a href="index.html#catalogo">← Voltar ao catálogo</a>`;
  } catch (erro) {
    area.textContent = erro.message;
  }
}

carregarCatalogo();
carregarDetalhe();


// Atualiza o cabeçalho conforme o estado de autenticação salvo no navegador.
function atualizarMenuAutenticacao() {
  const area = document.querySelector(".acoes-topo");
  if (!area) return;

  const token = localStorage.getItem("cinematch_token");

  if (token) {
    area.innerHTML = `
      <a class="link-entrar" href="conta.html">Minha conta</a>
      <button class="botao botao-topo" id="botao-sair" type="button">Sair</button>
    `;

    document.querySelector("#botao-sair")?.addEventListener("click", () => {
      localStorage.removeItem("cinematch_token");
      location.href = "index.html";
    });
  } else {
    area.innerHTML = `
      <a class="link-entrar" href="login.html">Entrar</a>
      <a class="botao botao-topo" href="cadastro.html">Criar conta <span aria-hidden="true">↗</span></a>
    `;
  }
}

// Executa ao abrir a página inicial.
atualizarMenuAutenticacao();
