from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from combate import services as dungeon
from itens.models import ItemModelo
from itens.services import ARMA_INICIAL, RegraViolada, equipados, habilidades_do_item

from . import services
from .acesso import personagem_do_jogador
from .forms import PersonagemForm
from .models import Atributo, Classe, Raca, Sprite


def _situacao(personagem):
    if dungeon.expedicao_ativa(personagem):
        return "na_dungeon"
    if dungeon.precisa_curar(personagem):
        return "ferido"
    return ""


@login_required
def lista(request):
    personagens = {p.slot: p for p in request.user.personagens.select_related("raca", "classe", "sprite")}
    slots = []
    for numero in range(1, settings.MAX_PERSONAGENS + 1):
        personagem = personagens.get(numero)
        if personagem:
            personagem.situacao = _situacao(personagem)
        slots.append({"numero": numero, "personagem": personagem})
    return render(request, "personagens/lista.html", {"slots": slots})


@login_required
def novo(request):
    if request.user.personagens.count() >= settings.MAX_PERSONAGENS:
        messages.info(request, "Você já tem 3 personagens. Exclua um para criar outro.")
        return redirect("personagens")
    form = PersonagemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            personagem = services.criar_personagem(
                request.user,
                form.cleaned_data["nome"],
                form.cleaned_data["sprite"],
                form.cleaned_data["classe"],
            )
        except RegraViolada as erro:
            messages.error(request, str(erro))
            return redirect("personagens")
        messages.success(request, f"{personagem.nome} nasceu! Ele já veio com uma arma comum.")
        return redirect("ficha", pk=personagem.pk)

    racas = list(Raca.objects.prefetch_related("modificadores__atributo"))
    sprites = list(Sprite.objects.select_related("raca"))
    for raca in racas:
        raca.mods = [(m.atributo.nome, m.modificador) for m in raca.modificadores.all()]
        raca.rosto = next(s for s in sprites if s.raca_id == raca.pk).url
    armas = {m.chave: m for m in ItemModelo.objects.all()}
    classes = list(Classe.objects.select_related("categoria_vantagem").prefetch_related("habilidades"))
    for classe in classes:
        classe.hab = classe.habilidades.first()
        classe.arma = armas[ARMA_INICIAL[classe.chave]]
    return render(
        request,
        "personagens/novo.html",
        {"form": form, "racas": racas, "sprites": sprites, "classes": classes},
    )


@login_required
def ficha(request, pk):
    personagem = personagem_do_jogador(request, pk)
    itens = equipados(personagem)
    for eq in itens:
        eq.habs = habilidades_do_item(eq)
    return render(
        request,
        "personagens/ficha.html",
        {
            "personagem": personagem,
            "aba": "ficha",
            "atributos": services.ficha(personagem, itens),
            "equipados": itens,
            "escolhidas": personagem.escolhidas.select_related("habilidade"),
            "xp_pct": min(100, personagem.xp_atual * 100 // personagem.xp_necessario),
            "situacao": _situacao(personagem),
        },
    )


@login_required
@require_POST
def ponto(request, pk):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.distribuir_ponto(personagem, request.POST.get("chave", ""))
    except RegraViolada as erro:
        messages.error(request, str(erro))
    except Atributo.DoesNotExist:
        messages.error(request, "Atributo inválido.")
    return redirect("ficha", pk=pk)


@login_required
def excluir(request, pk):
    personagem = personagem_do_jogador(request, pk)
    if request.method == "POST":
        nome = personagem.nome
        services.excluir_personagem(personagem)
        messages.success(request, f"{nome} foi excluído. Você já pode criar outro personagem.")
        return redirect("personagens")
    return render(request, "personagens/excluir.html", {"personagem": personagem, "aba": ""})
