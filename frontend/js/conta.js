const estadoConta = document.querySelector("#estado-conta");
const dadosConta = document.querySelector("#dados-conta");
const contaSemSessao = document.querySelector("#conta-sem-sessao");

function mostrarContaSemSessao(mensagem) {
  estadoConta.textContent = mensagem;
  contaSemSessao.hidden = false;
  dadosConta.hidden = true;
}

async function carregarMinhaConta() {
  const token = localStorage.getItem("cinematch_token");

  if (!token) {
    mostrarContaSemSessao("Você ainda não entrou na sua conta.");
    return;
  }

  try {
    const usuario = await apiRequest("/api/auth/me");
    document.querySelector("#conta-nome").textContent = usuario.name;
    document.querySelector("#conta-email").textContent = usuario.email;
    document.querySelector("#conta-id").textContent = usuario.id;
    estadoConta.textContent = "Sua sessão está ativa.";
    dadosConta.hidden = false;
    contaSemSessao.hidden = true;
  } catch (erro) {
    localStorage.removeItem("cinematch_token");
    mostrarContaSemSessao(erro.message || "Sua sessão expirou. Entre novamente.");
  }
}

document.querySelector("#botao-sair-conta")?.addEventListener("click", () => {
  localStorage.removeItem("cinematch_token");
  location.href = "index.html";
});

carregarMinhaConta();
