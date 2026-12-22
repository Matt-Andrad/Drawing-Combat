"""Equipar, escolher habilidades, girar a roleta e salvar desenhos."""

import base64
import binascii
import io
import json
import random
import uuid

from django.conf import settings
from django.db import transaction
from PIL import Image

from contas.services import mover_moeda
from personagens.models import Personagem

from . import armazenamento
from .models import (
    Arte,
    Equipamento,
    EquipamentoTitulo,
    Giro,
    ItemModelo,
    PersonagemEquipamento,
    PersonagemHabilidade,
    Raridade,
    Titulo,
)

SLOTS = ["mao_1", "mao_2", "mao_3"]
ARMA_INICIAL = {
    "guerreiro": "espada",
    "mago": "cajado",
    "berserker": "machado",
    "clerigo": "grimorio",
    "atirador": "arco",
}


class RegraViolada(Exception):
    """Erro que pode ser mostrado ao jogador."""


def equipamentos_de(personagem):
    return (
        Equipamento.objects.filter(personagem_dono=personagem)
        .select_related("item_modelo__categoria__habilidade_base", "raridade", "arte", "uso")
        .prefetch_related(
            "titulos_rel__titulo__raridade_minima",
            "titulos_rel__titulo__habilidades__habilidade",
            "item_modelo__bonus__atributo",
        )
    )


def equipados(personagem):
    return list(equipamentos_de(personagem).filter(uso__isnull=False).order_by("uso__slot"))


def maos_ocupadas(equipamento):
    tem_maozinha = any(t.chave == "com_maos" for t in equipamento.titulos)
    return max(0, equipamento.item_modelo.maos - (1 if tem_maozinha else 0))


def habilidades_do_item(equipamento):
    """Lista (habilidade, título ou None) que um item concede."""
    titulos = equipamento.titulos
    if not titulos:
        return [(equipamento.item_modelo.categoria.habilidade_base, None)]
    categoria_id = equipamento.item_modelo.categoria_id
    return [
        (th.habilidade, t)
        for t in titulos
        for th in t.habilidades.all()
        if th.categoria_id == categoria_id
    ]


def habilidades_disponiveis(personagem):
    """Tudo que o personagem pode usar: habilidades dos itens equipados e da classe."""
    lista, vistas = [], set()
    for eq in equipados(personagem):
        for habilidade, _ in habilidades_do_item(eq):
            if habilidade.pk not in vistas:
                vistas.add(habilidade.pk)
                lista.append({"habilidade": habilidade, "equipamento": eq})
    for habilidade in personagem.classe.habilidades.all():
        lista.append({"habilidade": habilidade, "equipamento": None})
    return lista


def ajustar_habilidades(personagem):
    """Tira o que deixou de existir e preenche as vagas livres (até 4 ativas)."""
    ativas = [
        d["habilidade"] for d in habilidades_disponiveis(personagem) if d["habilidade"].tipo != "passiva"
    ]
    validas = {h.pk for h in ativas}
    personagem.escolhidas.exclude(habilidade_id__in=validas).delete()
    escolhidas = set(personagem.escolhidas.values_list("habilidade_id", flat=True))
    for h in ativas:
        if len(escolhidas) >= settings.MAX_HABILIDADES:
            break
        if h.pk not in escolhidas:
            PersonagemHabilidade.objects.create(personagem=personagem, habilidade=h)
            escolhidas.add(h.pk)


@transaction.atomic
def escolher_habilidades(personagem, ids):
    validas = {
        str(d["habilidade"].pk): d["habilidade"]
        for d in habilidades_disponiveis(personagem)
        if d["habilidade"].tipo != "passiva"
    }
    ids = list(dict.fromkeys(ids))
    if len(ids) > settings.MAX_HABILIDADES:
        raise RegraViolada(f"Escolha no máximo {settings.MAX_HABILIDADES} habilidades.")
    if any(i not in validas for i in ids):
        raise RegraViolada("Essa habilidade não está disponível com o equipamento atual.")
    personagem.escolhidas.all().delete()
    for i in ids:
        PersonagemHabilidade.objects.create(personagem=personagem, habilidade=validas[i])


def _travar(personagem):
    """Trava o personagem e impede mexer no equipamento durante a dungeon."""
    Personagem.objects.select_for_update().get(pk=personagem.pk)
    if personagem.expedicoes.filter(status__in=["em_combate", "entre_andares"]).exists():
        raise RegraViolada("Saia da dungeon antes de trocar de equipamento.")


@transaction.atomic
def equipar(personagem, equipamento):
    """Equipa o item, soltando os mais antigos se faltar mão."""
    _travar(personagem)
    if equipamento.personagem_dono_id != personagem.pk:
        raise RegraViolada("Esse item não é deste personagem.")
    atuais = [e for e in equipados(personagem) if e.pk != equipamento.pk]
    soltos = []
    while atuais and (
        sum(map(maos_ocupadas, atuais)) + maos_ocupadas(equipamento) > 2
        or len(atuais) >= len(SLOTS)
    ):
        soltos.append(atuais.pop(0))
    PersonagemEquipamento.objects.filter(equipamento__in=[*soltos, equipamento]).delete()
    ocupados = set(personagem.equipados.values_list("slot", flat=True))
    slot = next(s for s in SLOTS if s not in ocupados)
    PersonagemEquipamento.objects.create(personagem=personagem, equipamento=equipamento, slot=slot)
    ajustar_habilidades(personagem)
    return soltos


@transaction.atomic
def desequipar(personagem, equipamento):
    _travar(personagem)
    personagem.equipados.filter(equipamento=equipamento).delete()
    ajustar_habilidades(personagem)


def criar_equipamento(personagem, modelo, raridade, titulos=()):
    equipamento = Equipamento.objects.create(
        item_modelo=modelo, raridade=raridade, personagem_dono=personagem
    )
    for titulo in titulos:
        EquipamentoTitulo.objects.create(equipamento=equipamento, titulo=titulo)
    return equipamento


def dar_arma_inicial(personagem):
    """Rolagem pré-definida: uma arma comum ligada à classe."""
    modelo = ItemModelo.objects.get(chave=ARMA_INICIAL[personagem.classe.chave])
    arma = criar_equipamento(personagem, modelo, Raridade.objects.get(chave="comum"))
    equipar(personagem, arma)
    return arma


def sortear_raridade(rng):
    raridades = list(Raridade.objects.all())
    return rng.choices(raridades, weights=[r.chance for r in raridades])[0]


def sortear_titulos(raridade, rng):
    """Raro: 1 título raro. Épico: 1 épico + 1. Lendário: 1 lendário + 2."""
    if raridade.quantidade_titulos == 0:
        return []
    por_raridade = {}
    for titulo in Titulo.objects.select_related("raridade_minima"):
        por_raridade.setdefault(titulo.raridade_minima.chave, []).append(titulo)
    principal = rng.choice(por_raridade[raridade.chave])
    resto = [
        t
        for t in por_raridade.get("raro", []) + por_raridade.get("epico", [])
        if t.pk != principal.pk
    ]
    return [principal, *rng.sample(resto, raridade.quantidade_titulos - 1)]


@transaction.atomic
def girar_roleta(personagem, rng=None):
    rng = rng or random.SystemRandom()
    custo = settings.CUSTO_GIRO_OURO
    mover_moeda(personagem.usuario, "ouro", -custo, "Giro na roleta")
    raridade = sortear_raridade(rng)
    modelo = rng.choice(list(ItemModelo.objects.all()))
    arma = criar_equipamento(personagem, modelo, raridade, sortear_titulos(raridade, rng))
    Giro.objects.create(personagem=personagem, equipamento=arma, custo_ouro=custo)
    return arma


# --- Desenho -----------------------------------------------------------------

LADO_MAXIMO = 1024
PNG_MAXIMO = 1_500_000
JSON_MAXIMO = 800_000


def validar_desenho(png_data_url, json_texto):
    """Confere os arquivos vindos do navegador antes de guardar qualquer coisa."""
    prefixo = "data:image/png;base64,"
    if not png_data_url.startswith(prefixo):
        raise RegraViolada("Imagem inválida.")
    try:
        bruto = base64.b64decode(png_data_url[len(prefixo) :], validate=True)
    except (binascii.Error, ValueError):
        raise RegraViolada("Imagem inválida.") from None
    if len(bruto) > PNG_MAXIMO or len(json_texto) > JSON_MAXIMO:
        raise RegraViolada("Desenho grande demais. Apague alguns traços e tente de novo.")
    try:
        imagem = Image.open(io.BytesIO(bruto))
        if imagem.format != "PNG" or max(imagem.size) > LADO_MAXIMO:
            raise RegraViolada("Imagem inválida.")
        imagem = imagem.convert("RGBA")
    except RegraViolada:
        raise
    except Exception:
        raise RegraViolada("Imagem inválida.") from None
    if imagem.getchannel("A").getbbox() is None:
        raise RegraViolada("A folha está em branco. Desenhe sua arma antes de salvar.")
    try:
        desenho = json.loads(json_texto)
        objetos = desenho["objects"]
        # Só traços: um objeto de imagem faria o navegador buscar endereços externos.
        if not isinstance(objetos, list) or any(o.get("type") != "Path" for o in objetos):
            raise RegraViolada("O desenho só pode ter traços.")
    except RegraViolada:
        raise
    except Exception:
        raise RegraViolada("Arquivo de desenho inválido.") from None
    limpo = io.BytesIO()
    imagem.save(limpo, "PNG", optimize=True)  # regrava e descarta metadados
    seguro = json.dumps({"version": str(desenho.get("version", "")), "objects": objetos})
    return limpo.getvalue(), seguro.encode()


def salvar_desenho(usuario, equipamento, png_data_url, json_texto):
    png, traços = validar_desenho(png_data_url, json_texto)
    nome = f"artes/{usuario.pk}/{uuid.uuid4().hex}"
    caminho_png = armazenamento.salvar(f"{nome}.png", png, "image/png")
    caminho_json = armazenamento.salvar(f"{nome}.json", traços, "application/json")
    antiga = equipamento.arte
    with transaction.atomic():
        equipamento.arte = Arte.objects.create(
            autor=usuario, url_imagem=caminho_png, url_json=caminho_json
        )
        equipamento.save(update_fields=["arte"])
        if antiga:
            antiga.delete()
    if antiga:
        for caminho in (antiga.url_imagem, antiga.url_json):
            try:
                armazenamento.apagar(caminho)
            except Exception:  # arquivo órfão não deve derrubar o salvamento
                pass
    return equipamento.arte
