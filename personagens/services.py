"""Criação de personagem, ficha de atributos, experiência e pontos."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

from itens.services import (
    RegraViolada,
    ajustar_habilidades,
    dar_arma_inicial,
    equipados,
    habilidades_do_item,
)

from .models import Atributo, Personagem, PersonagemAtributo

# Passivas que somam atributo enquanto o item está equipado.
PASSIVAS_ATRIBUTO = {
    "frulufrufru": {"defesa_magica": 3},
    "impressionante": {"ataque_fisico": 3, "ataque_magico": 3},
}


@transaction.atomic
def criar_personagem(usuario, nome, sprite, classe):
    """A raça vem do sprite escolhido (raça, gênero e aparência)."""
    get_user_model().objects.select_for_update().get(pk=usuario.pk)
    usados = set(usuario.personagens.values_list("slot", flat=True))
    livres = [s for s in range(1, settings.MAX_PERSONAGENS + 1) if s not in usados]
    if not livres:
        raise RegraViolada(f"Cada conta pode ter até {settings.MAX_PERSONAGENS} personagens.")
    personagem = Personagem.objects.create(
        usuario=usuario,
        nome=nome,
        raca=sprite.raca,
        classe=classe,
        sprite=sprite,
        slot=livres[0],
    )
    dar_arma_inicial(personagem)
    return personagem


@transaction.atomic
def excluir_personagem(personagem):
    """Libera o espaço para criar outro. Equipamentos e desenhos dele vão junto."""
    from itens import armazenamento
    from itens.models import Arte

    artes = list(Arte.objects.filter(equipamento__personagem_dono=personagem))
    personagem.delete()
    for arte in artes:
        for caminho in (arte.url_imagem, arte.url_json):
            transaction.on_commit(lambda c=caminho: armazenamento.apagar(c), robust=True)
        arte.delete()


def ficha(personagem, equipamentos=None):
    """Atributos finais, separando de onde vem cada parte."""
    equipamentos = equipados(personagem) if equipamentos is None else equipamentos
    raca = {m.atributo_id: m.modificador for m in personagem.raca.modificadores.all()}
    pontos = {
        p.atributo_id: p.pontos_distribuidos for p in personagem.atributos_distribuidos.all()
    }
    itens, passivas = {}, {}
    for eq in equipamentos:
        dobro = 2 if any(t.chave == "a_melhor" for t in eq.titulos) else 1
        for bonus in eq.item_modelo.bonus.all():
            chave = bonus.atributo.chave
            itens[chave] = itens.get(chave, 0) + bonus.valor
        for habilidade, _ in habilidades_do_item(eq):
            for chave, valor in PASSIVAS_ATRIBUTO.get(habilidade.efeito, {}).items():
                passivas[chave] = passivas.get(chave, 0) + valor * dobro
    linhas = []
    for a in Atributo.objects.all():
        parte = {
            "chave": a.chave,
            "nome": a.nome,
            "base": a.valor_base,
            "raca": raca.get(a.pk, 0),
            "pontos": pontos.get(a.pk, 0),
            "ganho": a.ganho_por_ponto,
            "itens": itens.get(a.chave, 0) + passivas.get(a.chave, 0),
        }
        parte["total"] = max(
            1, parte["base"] + parte["raca"] + parte["pontos"] * a.ganho_por_ponto + parte["itens"]
        )
        linhas.append(parte)
    return linhas


def totais(personagem, equipamentos=None):
    return {linha["chave"]: linha["total"] for linha in ficha(personagem, equipamentos)}


def ganhar_xp(personagem, xp):
    """Aplica a experiência; pode subir vários níveis. Devolve quantos subiu."""
    personagem.xp_atual += xp
    subiu = 0
    while personagem.xp_atual >= personagem.xp_necessario:
        personagem.xp_atual -= personagem.xp_necessario
        personagem.nivel += 1
        personagem.pontos_livres += settings.PONTOS_POR_NIVEL
        subiu += 1
    personagem.save(update_fields=["xp_atual", "nivel", "pontos_livres"])
    return subiu


@transaction.atomic
def distribuir_ponto(personagem, chave):
    atual = Personagem.objects.select_for_update().get(pk=personagem.pk)
    if atual.pontos_livres < 1:
        raise RegraViolada("Você não tem pontos para distribuir.")
    atributo = Atributo.objects.get(chave=chave)
    registro, _ = PersonagemAtributo.objects.get_or_create(personagem=atual, atributo=atributo)
    registro.pontos_distribuidos += 1
    registro.save(update_fields=["pontos_distribuidos"])
    atual.pontos_livres -= 1
    atual.save(update_fields=["pontos_livres"])
    personagem.pontos_livres = atual.pontos_livres


__all__ = [
    "ajustar_habilidades",
    "criar_personagem",
    "distribuir_ponto",
    "excluir_personagem",
    "ficha",
    "ganhar_xp",
    "totais",
]
