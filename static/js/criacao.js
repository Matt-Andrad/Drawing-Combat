// Tela de criação: mostra só as aparências da raça e do gênero escolhidos e atualiza a prévia.
(function () {
  const form = document.getElementById("form-personagem");
  if (!form) return;
  const aparencias = form.querySelectorAll(".aparencia");
  const dica = document.getElementById("dica-aparencia");
  const previa = document.getElementById("previa-sprite");
  const vazia = document.getElementById("previa-vazia");
  const nome = document.getElementById("id_nome");
  const titulo = document.getElementById("previa-nome");
  const arma = document.getElementById("previa-arma");

  const marcado = (nomeCampo) => form.querySelector(`input[name=${nomeCampo}]:checked`);

  function atualizar() {
    const raca = marcado("raca"), genero = marcado("genero");
    let visiveis = [];
    aparencias.forEach((el) => {
      const ok = raca && genero && el.dataset.raca === raca.value && el.dataset.genero === genero.value;
      el.hidden = !ok;
      if (ok) visiveis.push(el);
    });
    let escolhida = marcado("sprite");
    if (escolhida && escolhida.closest(".aparencia").hidden) { escolhida.checked = false; escolhida = null; }
    if (!escolhida && visiveis.length) { escolhida = visiveis[0].querySelector("input"); escolhida.checked = true; }
    dica.hidden = visiveis.length > 0;
    if (escolhida) {
      previa.src = escolhida.closest(".aparencia").dataset.imagem;
      previa.alt = "Prévia do personagem";
    }
    previa.hidden = !escolhida;
    vazia.hidden = !!escolhida;
    titulo.textContent = nome.value.trim() || "Seu herói";
    const classe = marcado("classe");
    arma.textContent = classe ? `Arma inicial: ${classe.dataset.armaNome} (comum)` : "";
  }

  form.addEventListener("change", atualizar);
  nome.addEventListener("input", atualizar);
  atualizar();
})();
