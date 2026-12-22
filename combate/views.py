from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from itens.models import Habilidade
from itens.services import RegraViolada, equipados
from personagens import services as ficha_services
from personagens.acesso import personagem_do_jogador

from . import services
from .models import Combate, DungeonAndar, Expedicao

NOMES_EFEITO = {
    "queimando": "queimando",
    "sangramento": "sangrando",
    "congelado": "congelado",
    "radioativo": "radioativo",
    "grudento": "grudento",
}
NOMES_ATRIBUTO = {
    "ataque_fisico": "ataque físico",
    "ataque_magico": "ataque mágico",
    "defesa_fisica": "defesa física",
    "defesa_magica": "defesa mágica",
}


def _etiquetas(lutador):
    itens = [f"{NOMES_EFEITO.get(n, n)} ({e['turnos']})" for n, e in lutador["efeitos"].items()]
    for chave, valor in lutador["mods"].items():
        if valor:
            itens.append(f"{NOMES_ATRIBUTO[chave]} {valor:+d}")
    return itens


def _situacao(personagem):
    """Expedição e combate que a tela de luta deve mostrar."""
    expedicao = services.expedicao_ativa(personagem)
    if not expedicao:
        expedicao = (
            personagem.expedicoes.filter(
                status__in=[Expedicao.Status.DERROTA, Expedicao.Status.CONCLUIDA]
            )
            .order_by("-criado_em")
            .first()
        )
    return expedicao, (services.ultimo_combate(expedicao) if expedicao else None)


def _pct(atual, maximo):
    return max(0, min(100, round(100 * atual / maximo))) if maximo else 0


def _contexto_arena(personagem, expedicao, combate, erro=None):
    estado = combate.estado
    jogador, inimigo = estado["jogador"], estado["inimigo"]
    ativo = combate.resultado == Combate.Resultado.EM_ANDAMENTO
    acoes, consumiveis = [], []
    if ativo:
        golpes, _ = services.montar_golpes(personagem)
        textos = {h.chave: h.descricao for h in Habilidade.objects.filter(chave__in=golpes)}
        for chave, golpe in golpes.items():
            acoes.append(
                {
                    "chave": chave,
                    "nome": golpe.nome,
                    "custo": golpe.custo_mana,
                    "descricao": textos.get(chave, "Ataque simples, sem gastar mana."),
                    "milagre": golpe.tipo == "milagre",
                    "sem_mana": golpe.custo_mana > jogador["mana"],
                }
            )
        consumiveis = list(personagem.consumiveis.filter(quantidade__gt=0).select_related("consumivel"))
    itens = equipados(personagem)
    return {
        "personagem": personagem,
        "expedicao": expedicao,
        "combate": combate,
        "turno": estado["turno"],
        "jogador": jogador,
        "inimigo": inimigo,
        "inimigo_modelo": combate.inimigo,
        "vida_pct": _pct(jogador["vida"], jogador["vida_max"]),
        "mana_pct": _pct(jogador["mana"], jogador["mana_max"]),
        "inimigo_pct": _pct(inimigo["vida"], inimigo["vida_max"]),
        "etiquetas_jogador": _etiquetas(jogador),
        "etiquetas_inimigo": _etiquetas(inimigo),
        "arma": itens[0] if itens else None,
        "relato": estado["log"][-8:],
        "novas": len(estado.get("ultimo", [])),
        "ativo": ativo,
        "acoes": acoes,
        "consumiveis": consumiveis,
        "andares_total": DungeonAndar.objects.count(),
        "erro": erro,
    }


@login_required
def dungeon(request, pk):
    personagem = personagem_do_jogador(request, pk)
    if services.expedicao_ativa(personagem):
        return redirect("luta", pk=pk)
    andares = list(DungeonAndar.objects.all())
    for andar in andares:
        andar.inimigos_lista = list(andar.inimigos.all())
    itens = equipados(personagem)
    return render(
        request,
        "combate/dungeon.html",
        {
            "personagem": personagem,
            "aba": "dungeon",
            "andares": andares,
            "ferido": services.precisa_curar(personagem),
            "perda_pct": settings.DERROTA_PERDA_PRATA_PCT,
            "arma": itens[0] if itens else None,
            "valores": ficha_services.totais(personagem, itens),
            "escolhidas": personagem.escolhidas.select_related("habilidade"),
        },
    )


@login_required
@require_POST
def iniciar(request, pk):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.iniciar(personagem)
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect("dungeon", pk=pk)
    return redirect("luta", pk=pk)


@login_required
def luta(request, pk):
    personagem = personagem_do_jogador(request, pk)
    expedicao, combate = _situacao(personagem)
    if not combate:
        return redirect("dungeon", pk=pk)
    contexto = _contexto_arena(personagem, expedicao, combate)
    contexto["aba"] = "dungeon"
    return render(request, "combate/luta.html", contexto)


@login_required
@require_POST
def agir(request, pk):
    personagem = personagem_do_jogador(request, pk)
    erro = None
    try:
        turno = int(request.POST["turno"])
        acao, modo = request.POST["acao"], "dano"
        if not acao.startswith("item:") and ":" in acao:
            acao, modo = acao.split(":", 1)
        services.agir(personagem, turno, acao, "cura" if modo == "cura" else "dano")
    except (KeyError, ValueError):
        erro = "Ação inválida."
    except RegraViolada as e:
        erro = str(e)
    if request.headers.get("HX-Request") != "true":
        if erro:
            messages.error(request, erro)
        return redirect("luta", pk=pk)
    expedicao, combate = _situacao(personagem)
    if not combate:
        return redirect("dungeon", pk=pk)
    return render(request, "combate/_arena.html", {**_contexto_arena(personagem, expedicao, combate, erro), "parcial": True})


@login_required
@require_POST
def avancar(request, pk):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.avancar(personagem)
    except RegraViolada as erro:
        messages.error(request, str(erro))
    return redirect("luta", pk=pk)


@login_required
@require_POST
def voltar(request, pk):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.voltar(personagem)
        messages.success(request, "Você voltou à superfície com tudo que ganhou.")
    except RegraViolada as erro:
        messages.error(request, str(erro))
        return redirect("luta", pk=pk)
    return redirect("ficha", pk=pk)


@login_required
def curandeira(request, pk):
    personagem = personagem_do_jogador(request, pk)
    ferido = services.precisa_curar(personagem)
    if request.method == "POST":
        if ferido:
            services.curar(personagem)
            messages.success(request, "A Curandeira cuidou de você. Pode voltar à dungeon.")
        return redirect("curandeira", pk=pk)
    ultima = (
        personagem.expedicoes.filter(status__in=[Expedicao.Status.DERROTA, Expedicao.Status.CURADO])
        .order_by("-criado_em")
        .first()
    )
    derrota = services.ultimo_combate(ultima) if ultima else None
    return render(
        request,
        "combate/curandeira.html",
        {"personagem": personagem, "aba": "dungeon", "ferido": ferido, "derrota": derrota},
    )
