"""Dungeon: liga o motor de combate ao banco, paga recompensas e aplica penalidades."""

import random

from django.conf import settings
from django.db import transaction

from contas.services import mover_moeda
from itens import armazenamento
from itens.models import Consumivel, InventarioConsumivel
from itens.services import RegraViolada, equipados, equipamentos_de, habilidades_disponiveis
from personagens.models import Personagem
from personagens.services import ganhar_xp, totais

from . import motor
from .models import Combate, DungeonAndar, Expedicao, Inimigo

ATRIBUTOS = (
    "ataque_fisico",
    "ataque_magico",
    "defesa_fisica",
    "defesa_magica",
    "velocidade",
)
# Golpe livre, sempre disponível: não ocupa uma das 4 vagas.
ATACAR = "atacar"


def montar_golpes(personagem):
    """Golpes que o jogador pode usar agora, mais as passivas que valem na luta."""
    equipamentos = equipados(personagem)
    escolhidas = set(personagem.escolhidas.values_list("habilidade_id", flat=True))
    principal = equipamentos[0] if equipamentos else None

    def golpe(habilidade, equipamento):
        dano, bonus, potencia = "fisico", 0, 1
        if equipamento:
            categoria = equipamento.item_modelo.categoria
            titulos = {t.chave for t in equipamento.titulos}
            dano = categoria.tipo_dano
            vantagem = personagem.classe.categoria_vantagem
            longa = "longa" in titulos and vantagem.chave == "distancia"
            if categoria.pk == vantagem.pk or longa:
                bonus = personagem.classe.bonus_percentual
            potencia = 2 if "a_melhor" in titulos else 1
        return motor.Golpe(
            chave=habilidade.chave,
            nome=habilidade.nome,
            tipo=habilidade.tipo,
            poder=habilidade.poder,
            custo_mana=habilidade.custo_mana,
            efeito=habilidade.efeito,
            dano=dano,
            bonus=bonus,
            potencia=potencia,
        )

    basico = golpe(motor.Golpe(ATACAR, "Atacar", poder=80), principal)
    golpes = {ATACAR: basico}
    passivas = {}
    for item in habilidades_disponiveis(personagem):
        habilidade, equipamento = item["habilidade"], item["equipamento"] or principal
        if habilidade.tipo == "passiva":
            dobro = 2 if equipamento and any(t.chave == "a_melhor" for t in equipamento.titulos) else 1
            passivas[habilidade.efeito] = dobro
        elif habilidade.pk in escolhidas:
            golpes[habilidade.chave] = golpe(habilidade, equipamento)
    return golpes, passivas


def montar_jogador(personagem, vida=None, mana=None):
    valores = totais(personagem)
    _, passivas = montar_golpes(personagem)
    return motor.Lutador(
        nome=personagem.nome,
        vida=valores["vida"] if vida is None else min(vida, valores["vida"]),
        vida_max=valores["vida"],
        mana=valores["mana"] if mana is None else min(mana, valores["mana"]),
        mana_max=valores["mana"],
        prioridade=1 if "preparado" in passivas else 0,
        roubo_vida=25 * passivas.get("roubo_vida", 0),
        **{a: valores[a] for a in ATRIBUTOS},
    )


def montar_inimigo(inimigo):
    return motor.Lutador(
        nome=inimigo.nome,
        vida=inimigo.vida,
        vida_max=inimigo.vida,
        mana=0,
        mana_max=0,
        chefe=inimigo.chefe,
        **{a: getattr(inimigo, a) for a in ATRIBUTOS},
    )


def expedicao_ativa(personagem):
    return personagem.expedicoes.filter(status__in=Expedicao.ATIVAS).first()


def precisa_curar(personagem):
    return personagem.expedicoes.filter(status=Expedicao.Status.DERROTA).exists()


def ultimo_combate(expedicao):
    return expedicao.combates.select_related("inimigo").order_by("-criado_em").first()


def _travar(personagem):
    return Personagem.objects.select_for_update().get(pk=personagem.pk)


def _novo_combate(expedicao, rng):
    inimigo = rng.choice(list(Inimigo.objects.filter(andar_id=expedicao.andar_atual).order_by("chave")))
    jogador = montar_jogador(expedicao.personagem, expedicao.vida_atual, expedicao.mana_atual)
    return Combate.objects.create(
        expedicao=expedicao,
        inimigo=inimigo,
        estado={
            "turno": 1,
            "jogador": jogador.para_dict(),
            "inimigo": montar_inimigo(inimigo).para_dict(),
            "log": [f"{inimigo.nome} apareceu!"],
        },
    )


@transaction.atomic
def iniciar(personagem, rng=None):
    rng = rng or random.SystemRandom()
    _travar(personagem)
    if precisa_curar(personagem):
        raise RegraViolada("Passe na Cabana da Curandeira antes de voltar à dungeon.")
    if expedicao_ativa(personagem):
        raise RegraViolada("Você já está na dungeon.")
    valores = totais(personagem)
    expedicao = Expedicao.objects.create(
        personagem=personagem, vida_atual=valores["vida"], mana_atual=valores["mana"]
    )
    _novo_combate(expedicao, rng)
    return expedicao


@transaction.atomic
def avancar(personagem, rng=None):
    rng = rng or random.SystemRandom()
    _travar(personagem)
    expedicao = expedicao_ativa(personagem)
    if not expedicao or expedicao.status != Expedicao.Status.ENTRE_ANDARES:
        raise RegraViolada("Não dá para avançar agora.")
    expedicao.andar_atual += 1
    expedicao.status = Expedicao.Status.EM_COMBATE
    expedicao.save(update_fields=["andar_atual", "status"])
    _novo_combate(expedicao, rng)


@transaction.atomic
def voltar(personagem):
    _travar(personagem)
    expedicao = expedicao_ativa(personagem)
    if not expedicao or expedicao.status != Expedicao.Status.ENTRE_ANDARES:
        raise RegraViolada("Só dá para voltar depois de vencer um andar.")
    expedicao.status = Expedicao.Status.SAIU
    expedicao.save(update_fields=["status"])


@transaction.atomic
def curar(personagem):
    _travar(personagem)
    personagem.expedicoes.filter(status=Expedicao.Status.DERROTA).update(
        status=Expedicao.Status.CURADO
    )


@transaction.atomic
def agir(personagem, turno, acao, modo="dano", rng=None):
    """Um turno da luta. `turno` evita que um clique duplo conte duas vezes."""
    rng = rng or random.SystemRandom()
    personagem = _travar(personagem)
    combate = (
        Combate.objects.filter(
            expedicao__personagem=personagem, resultado=Combate.Resultado.EM_ANDAMENTO
        )
        .select_related("expedicao", "inimigo")
        .first()
    )
    if not combate:
        raise RegraViolada("Não há luta em andamento.")
    estado = combate.estado
    if turno != estado["turno"]:
        return combate
    jogador = motor.Lutador(**estado["jogador"])
    inimigo = motor.Lutador(**estado["inimigo"])
    golpes, _ = montar_golpes(personagem)

    if acao.startswith("item:"):
        pilha = (
            InventarioConsumivel.objects.select_for_update()
            .select_related("consumivel")
            .filter(personagem=personagem, consumivel__chave=acao[5:], quantidade__gt=0)
            .first()
        )
        if not pilha:
            raise RegraViolada("Você não tem mais esse consumível.")
        pilha.quantidade -= 1
        pilha.save(update_fields=["quantidade"])
        c = pilha.consumivel
        escolha = {"tipo": c.tipo, "valor": c.valor_efeito, "nome": c.nome}
    else:
        escolha = golpes.get(acao)
        if not escolha:
            raise RegraViolada("Essa habilidade não está equipada.")
        if escolha.custo_mana > jogador.mana:
            raise RegraViolada("Mana insuficiente.")

    relato = motor.resolver_turno(
        jogador, inimigo, escolha, rng, settings.CHANCE_CRITICO, modo
    )
    estado.update(
        turno=turno + 1,
        jogador=jogador.para_dict(),
        inimigo=inimigo.para_dict(),
        log=(estado["log"] + relato)[-30:],
        ultimo=relato,
    )
    expedicao = combate.expedicao
    expedicao.vida_atual, expedicao.mana_atual = max(0, jogador.vida), jogador.mana
    if inimigo.vida <= 0:
        _vencer(personagem, combate, rng)
    elif jogador.vida <= 0:
        _perder(personagem, combate, rng)
    expedicao.save(update_fields=["vida_atual", "mana_atual", "status"])
    combate.save()
    return combate


def _vencer(personagem, combate, rng):
    expedicao, inimigo = combate.expedicao, combate.inimigo
    andar = DungeonAndar.objects.get(numero=expedicao.andar_atual)
    _, passivas = montar_golpes(personagem)
    multiplicador = 1 + 0.25 * passivas.get("midas", 0)
    prata, ouro = round(andar.prata * multiplicador), round(andar.ouro * multiplicador)
    mover_moeda(personagem.usuario, "prata", prata, f"Dungeon: {inimigo.nome}")
    mover_moeda(personagem.usuario, "ouro", ouro, f"Dungeon: {inimigo.nome}")

    consumiveis = list(Consumivel.objects.order_by("chave"))
    ganhos = {}
    for _ in range(andar.qtd_consumiveis):
        item = rng.choice(consumiveis)
        pilha, _novo = InventarioConsumivel.objects.get_or_create(
            personagem=personagem, consumivel=item
        )
        pilha.quantidade += 1
        pilha.save(update_fields=["quantidade"])
        ganhos[item.nome] = ganhos.get(item.nome, 0) + 1

    niveis = ganhar_xp(personagem, inimigo.xp_recompensa)
    combate.resultado = Combate.Resultado.VITORIA
    combate.xp_ganho = inimigo.xp_recompensa
    combate.recompensa = {
        "prata": prata,
        "ouro": ouro,
        "consumiveis": ganhos,
        "niveis": niveis,
    }
    ultimo_andar = DungeonAndar.objects.order_by("-numero").first().numero
    expedicao.status = (
        Expedicao.Status.CONCLUIDA
        if expedicao.andar_atual >= ultimo_andar
        else Expedicao.Status.ENTRE_ANDARES
    )


def _perder(personagem, combate, rng):
    expedicao = combate.expedicao
    combate.resultado = Combate.Resultado.DERROTA
    expedicao.status = Expedicao.Status.DERROTA
    carteira = personagem.usuario.carteira
    carteira.refresh_from_db()
    prata = carteira.prata * settings.DERROTA_PERDA_PRATA_PCT // 100
    mover_moeda(personagem.usuario, "prata", -prata, "Derrota na dungeon")
    item_perdido = None
    if combate.inimigo.chefe and rng.random() < settings.CHEFE_CHANCE_PERDER_ITEM:
        soltos = list(equipamentos_de(personagem).filter(uso__isnull=True).order_by("criado_em"))
        if soltos:  # nunca tira o que está na mão
            perdido = rng.choice(soltos)
            item_perdido = perdido.nome
            arte = perdido.arte
            perdido.delete()
            if arte:
                for caminho in (arte.url_imagem, arte.url_json):
                    transaction.on_commit(
                        lambda c=caminho: armazenamento.apagar(c), robust=True
                    )
                arte.delete()
    combate.recompensa = {"perdeu_prata": prata, "perdeu_item": item_perdido}
