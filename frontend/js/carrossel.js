(() => {
  const carrossel = document.querySelector('.hero-carousel');
  if (!carrossel || carrossel.dataset.inicializado === 'true') return;
  carrossel.dataset.inicializado = 'true';

  const slides = [...carrossel.querySelectorAll('.carrossel-slide')];
  const pontos = [...carrossel.querySelectorAll('.carrossel-ponto')];
  const botaoPausar = carrossel.querySelector('.carrossel-pausar');
  const botaoAnterior = carrossel.querySelector('[data-direcao="anterior"]');
  const botaoProximo = carrossel.querySelector('[data-direcao="proximo"]');
  const intervalo = 5000;
  const movimentoReduzido = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  if (slides.length < 2) return;

  let indiceAtual = 0;
  let temporizador = null;
  let pausado = movimentoReduzido;

  function renderizar(indice) {
    indiceAtual = (indice + slides.length) % slides.length;

    slides.forEach((slide, i) => {
      const ativo = i === indiceAtual;
      slide.classList.toggle('ativo', ativo);
      slide.setAttribute('aria-hidden', String(!ativo));
      if (ativo) slide.removeAttribute('inert');
      else slide.setAttribute('inert', '');
    });

    pontos.forEach((ponto, i) => {
      const ativo = i === indiceAtual;
      ponto.classList.toggle('ativo', ativo);
      if (ativo) ponto.setAttribute('aria-current', 'true');
      else ponto.removeAttribute('aria-current');
    });
  }

  function pararTemporizador() {
    if (temporizador !== null) {
      window.clearInterval(temporizador);
      temporizador = null;
    }
  }

  function atualizarBotao() {
    if (!botaoPausar) return;
    botaoPausar.textContent = pausado ? '▶' : 'Ⅱ';
    botaoPausar.setAttribute('aria-label', pausado ? 'Retomar troca automática' : 'Pausar troca automática');
    botaoPausar.setAttribute('aria-pressed', String(pausado));
  }

  function sincronizarReproducao() {
    pararTemporizador();
    atualizarBotao();

    // A reprodução não depende do foco do mouse/teclado. Assim, o botão
    // de pausa pode continuar focado depois de "Retomar" sem travar o carrossel.
    if (!pausado && !document.hidden) {
      temporizador = window.setInterval(() => {
        renderizar(indiceAtual + 1);
      }, intervalo);
    }
  }

  function irPara(indice) {
    renderizar(indice);
    // Reinicia os cinco segundos após uma navegação manual, preservando
    // o estado pausado escolhido pelo usuário.
    sincronizarReproducao();
  }

  pontos.forEach(ponto => {
    ponto.addEventListener('click', () => {
      const destino = Number(ponto.dataset.ir);
      if (Number.isInteger(destino)) irPara(destino);
    });
  });

  botaoAnterior?.addEventListener('click', () => irPara(indiceAtual - 1));
  botaoProximo?.addEventListener('click', () => irPara(indiceAtual + 1));

  botaoPausar?.addEventListener('click', () => {
    pausado = !pausado;
    sincronizarReproducao();
  });

  document.addEventListener('visibilitychange', sincronizarReproducao);

  carrossel.addEventListener('keydown', evento => {
    if (evento.key === 'ArrowLeft') {
      evento.preventDefault();
      irPara(indiceAtual - 1);
    } else if (evento.key === 'ArrowRight') {
      evento.preventDefault();
      irPara(indiceAtual + 1);
    }
  });

  slides.forEach(slide => {
    const imagem = slide.querySelector('.carrossel-imagem');
    if (!imagem) return;
    imagem.addEventListener('error', () => {
      slide.classList.add('sem-imagem');
      imagem.remove();
    }, { once: true });
  });

  renderizar(0);
  sincronizarReproducao();
})();