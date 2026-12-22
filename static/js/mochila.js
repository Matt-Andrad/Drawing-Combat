// Limita as habilidades marcadas ao máximo permitido.
(function () {
  const form = document.getElementById("form-habilidades");
  if (!form) return;
  const max = parseInt(form.dataset.max, 10);
  const caixas = form.querySelectorAll("input[type=checkbox]");
  const contagem = document.getElementById("contagem-hab");
  function atualizar() {
    const marcadas = form.querySelectorAll("input:checked").length;
    caixas.forEach((c) => { c.disabled = !c.checked && marcadas >= max; });
    contagem.textContent = `${marcadas} de ${max} escolhidas`;
  }
  form.addEventListener("change", atualizar);
  atualizar();
})();
