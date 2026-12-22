// Editor de desenho da arma (Fabric.js). O desenho é só visual: o servidor valida tudo de novo.
(function () {
  const oficina = document.getElementById("oficina");
  if (!oficina || !window.fabric) return;

  const LADO = 512;
  const CORES = [
    ["Preto", "#1f2430"], ["Grafite", "#8a92a3"], ["Vermelho", "#e63946"], ["Laranja", "#f4811f"],
    ["Amarelo", "#ffcb2f"], ["Verde", "#3fa65a"], ["Verde-escuro", "#1e6b3a"], ["Azul-claro", "#5bb4f0"],
    ["Azul", "#2f6fd0"], ["Roxo", "#7b4fc9"], ["Rosa", "#f48fb1"], ["Marrom", "#8a5a2b"],
  ];

  const tela = new fabric.Canvas("tela", { isDrawingMode: true, width: LADO, height: LADO, selection: false });
  const pincel = new fabric.PencilBrush(tela);
  pincel.strokeLineCap = "round";
  pincel.strokeLineJoin = "round";
  tela.freeDrawingBrush = pincel;

  window.telaDesenho = tela; // usado nos testes automáticos
  const estado = document.getElementById("estado");
  const lapis = document.getElementById("lapis");
  const botaoBorracha = document.getElementById("borracha");
  let cor = CORES[0][1], largura = 8, apagando = false;
  let refeitos = [];

  function aplicar() {
    pincel.width = apagando ? largura * 2 : largura;
    pincel.color = apagando ? "rgba(230, 120, 120, 0.35)" : cor;
  }
  function dizer(texto) { estado.textContent = texto; }

  CORES.forEach(([nome, valor], i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.style.setProperty("--cor", valor);
    b.setAttribute("aria-label", nome);
    b.setAttribute("aria-pressed", String(i === 0));
    b.addEventListener("click", () => {
      cor = valor; apagando = false;
      botaoBorracha.setAttribute("aria-pressed", "false");
      lapis.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      aplicar();
    });
    lapis.appendChild(b);
  });

  document.querySelectorAll("#espessuras button").forEach((b) => {
    b.addEventListener("click", () => {
      largura = parseInt(b.dataset.largura, 10);
      document.querySelectorAll("#espessuras button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      aplicar();
    });
  });

  botaoBorracha.addEventListener("click", () => {
    apagando = !apagando;
    botaoBorracha.setAttribute("aria-pressed", String(apagando));
    if (apagando) lapis.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", "false"));
    aplicar();
  });

  // Cada traço vira um objeto Path. A borracha é um traço que "apaga" o que está por baixo.
  tela.on("path:created", (e) => {
    if (apagando) e.path.set({ globalCompositeOperation: "destination-out", stroke: "#000" });
    refeitos = [];
    tela.requestRenderAll();
    dizer("");
  });

  document.getElementById("desfazer").addEventListener("click", () => {
    const objetos = tela.getObjects();
    if (!objetos.length) return;
    const ultimo = objetos[objetos.length - 1];
    tela.remove(ultimo);
    refeitos.push(ultimo);
  });
  document.getElementById("refazer").addEventListener("click", () => {
    const objeto = refeitos.pop();
    if (objeto) tela.add(objeto);
  });
  document.getElementById("limpar").addEventListener("click", () => {
    if (!tela.getObjects().length) return;
    if (confirm("Apagar o desenho inteiro?")) { tela.remove(...tela.getObjects()); refeitos = []; }
  });

  function cookie(nome) {
    return document.cookie.split("; ").find((c) => c.startsWith(nome + "="))?.split("=")[1] || "";
  }

  document.getElementById("salvar").addEventListener("click", async (ev) => {
    const botao = ev.currentTarget;
    if (!tela.getObjects().length) { dizer("A folha está em branco. Desenhe algo antes de salvar."); return; }
    botao.disabled = true;
    dizer("Salvando…");
    const dados = new URLSearchParams();
    dados.set("png", tela.toDataURL({ format: "png", multiplier: 1 }));
    dados.set("json", JSON.stringify(tela.toJSON()));
    try {
      const resposta = await fetch(oficina.dataset.salvar, {
        method: "POST",
        headers: { "X-CSRFToken": cookie("csrftoken"), "Content-Type": "application/x-www-form-urlencoded" },
        body: dados,
        credentials: "same-origin",
      });
      const corpo = await resposta.json().catch(() => ({}));
      if (resposta.ok && corpo.ok) {
        dizer("Salvo! A arma já aparece assim nas lutas.");
      } else {
        dizer(corpo.erro || "Não deu para salvar agora. Tente de novo.");
      }
    } catch (erro) {
      dizer("Sem conexão. Seu desenho continua aqui, tente salvar de novo.");
    } finally {
      botao.disabled = false;
    }
  });

  aplicar();

  // Continua de onde parou, se já existe um desenho salvo.
  if (oficina.dataset.tracos) {
    fetch(oficina.dataset.tracos, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((json) => (json ? tela.loadFromJSON(json) : null))
      .then(() => tela.requestRenderAll())
      .catch(() => dizer("Não consegui abrir o desenho salvo. Você pode desenhar de novo."));
  }
})();
