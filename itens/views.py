import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from contas.services import SaldoInsuficiente
from personagens.acesso import personagem_do_jogador

from . import armazenamento, services
from .models import Equipamento, Giro
from django.conf import settings

logger = logging.getLogger(__name__)


def _equipamento(personagem, eid):
    return get_object_or_404(
        services.equipamentos_de(personagem), pk=eid, personagem_dono=personagem
    )


@login_required
def mochila(request, pk):
    personagem = personagem_do_jogador(request, pk)
    todos = list(services.equipamentos_de(personagem))
    for eq in todos:
        eq.habs = services.habilidades_do_item(eq)
        eq.equipado = hasattr(eq, "uso")
        eq.maos_usadas = services.maos_ocupadas(eq)
    disponiveis = services.habilidades_disponiveis(personagem)
    escolhidas = set(personagem.escolhidas.values_list("habilidade_id", flat=True))
    return render(
        request,
        "itens/mochila.html",
        {
            "personagem": personagem,
            "aba": "mochila",
            "equipados": [e for e in todos if e.equipado],
            "guardados": [e for e in todos if not e.equipado],
            "ativas": [d for d in disponiveis if d["habilidade"].tipo != "passiva"],
            "passivas": [d for d in disponiveis if d["habilidade"].tipo == "passiva"],
            "escolhidas": escolhidas,
            "max_habilidades": settings.MAX_HABILIDADES,
            "consumiveis": personagem.consumiveis.filter(quantidade__gt=0).select_related("consumivel"),
        },
    )


@login_required
@require_POST
def equipar(request, pk, eid):
    personagem = personagem_do_jogador(request, pk)
    try:
        soltos = services.equipar(personagem, _equipamento(personagem, eid))
    except services.RegraViolada as erro:
        messages.error(request, str(erro))
    else:
        if soltos:
            nomes = ", ".join(s.nome for s in soltos)
            messages.info(request, f"Faltou mão: {nomes} voltou para a mochila.")
    return redirect("mochila", pk=pk)


@login_required
@require_POST
def desequipar(request, pk, eid):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.desequipar(personagem, _equipamento(personagem, eid))
    except services.RegraViolada as erro:
        messages.error(request, str(erro))
    return redirect("mochila", pk=pk)


@login_required
@require_POST
def habilidades(request, pk):
    personagem = personagem_do_jogador(request, pk)
    try:
        services.escolher_habilidades(personagem, request.POST.getlist("habilidade"))
        messages.success(request, "Habilidades salvas.")
    except services.RegraViolada as erro:
        messages.error(request, str(erro))
    return redirect("mochila", pk=pk)


@login_required
def roleta(request, pk):
    personagem = personagem_do_jogador(request, pk)
    if request.method == "POST":
        try:
            arma = services.girar_roleta(personagem)
        except SaldoInsuficiente:
            messages.error(
                request, f"Você precisa de {settings.CUSTO_GIRO_OURO} de ouro. O ouro vem dos chefes da dungeon."
            )
            return redirect("roleta", pk=pk)
        return redirect(f"{request.path}?item={arma.pk}")
    revelada = None
    if request.GET.get("item"):
        try:
            revelada = services.equipamentos_de(personagem).filter(pk=request.GET["item"]).first()
        except (ValueError, Exception):
            revelada = None
        if revelada:
            revelada.habs = services.habilidades_do_item(revelada)
    ultimos = Giro.objects.filter(personagem=personagem).select_related(
        "equipamento__item_modelo", "equipamento__raridade"
    )[:5]
    return render(
        request,
        "itens/roleta.html",
        {
            "personagem": personagem,
            "aba": "roleta",
            "custo": settings.CUSTO_GIRO_OURO,
            "revelada": revelada,
            "ultimos": ultimos,
        },
    )


@login_required
def desenhar(request, pk, eid):
    personagem = personagem_do_jogador(request, pk)
    equipamento = _equipamento(personagem, eid)
    return render(
        request,
        "itens/desenhar.html",
        {"personagem": personagem, "aba": "mochila", "equipamento": equipamento},
    )


@login_required
@require_POST
def desenho_salvar(request, pk, eid):
    personagem = personagem_do_jogador(request, pk)
    equipamento = _equipamento(personagem, eid)
    try:
        arte = services.salvar_desenho(
            request.user, equipamento, request.POST.get("png", ""), request.POST.get("json", "")
        )
    except services.RegraViolada as erro:
        return JsonResponse({"ok": False, "erro": str(erro)}, status=400)
    except Exception as erro:
        corpo = getattr(getattr(erro, "response", None), "text", "")[:300]
        logger.exception("Falha ao salvar desenho: %s %s", erro, corpo)
        return JsonResponse(
            {"ok": False, "erro": "Não conseguimos guardar o desenho agora. Tente de novo."}, status=502
        )
    return JsonResponse({"ok": True, "imagem": armazenamento.url_publica(arte.url_imagem)})


@login_required
def desenho_json(request, pk, eid):
    """Entrega os traços salvos para o editor poder continuar de onde parou."""
    personagem = personagem_do_jogador(request, pk)
    equipamento = _equipamento(personagem, eid)
    if not equipamento.arte:
        raise Http404
    try:
        dados = armazenamento.ler(equipamento.arte.url_json)
        json.loads(dados)
    except Exception:
        raise Http404 from None
    return HttpResponse(dados, content_type="application/json")