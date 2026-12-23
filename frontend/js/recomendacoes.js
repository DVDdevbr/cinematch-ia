function exigirLogin() {
  if (!localStorage.getItem("cinematch_token")) {
    location.href = "login.html";
    return false;
  }
  return true;
}

document.querySelector("#botao-sair-recomendacoes")?.addEventListener("click", () => {
  localStorage.removeItem("cinematch_token");
  location.href = "index.html";
});

exigirLogin();
