"""Simula expedições para ver quanto cada classe e nível aguenta da dungeon.

Uso (com o banco já populado): python ferramentas/simular_balanceamento.py [tentativas]
Cria contas temporárias e apaga tudo no final.
"""

import os
import random
import sys
import uuid
from collections import Counter
from pathlib import Path

import django

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from combate import services  # noqa: E402
from combate.models import Combate  # noqa: E402
from contas.models import Usuario  # noqa: E402
from personagens.models import Classe, PersonagemAtributo, Sprite  # noqa: E402
from personagens.services import criar_personagem, distribuir_ponto  # noqa: E402

PRINCIPAL = {  # atributo que cada classe reforça
    "guerreiro": "ataque_fisico",
    "mago": "ataque_magico",
    "berserker": "ataque_fisico",
    "clerigo": "ataque_magico",
    "atirador": "ataque_fisico",
}


def montar(classe, nivel):
    usuario = Usuario.objects.create_user(f"sim-{uuid.uuid4().hex[:8]}@teste.local", "x")
    personagem = criar_personagem(usuario, "Sim", Sprite.objects.first(), classe)
    personagem.nivel = nivel
    personagem.pontos_livres = 3 * (nivel - 1)
    personagem.save()
    for i in range(personagem.pontos_livres):
        distribuir_ponto(personagem, "vida" if i % 2 else PRINCIPAL[classe.chave])
    return usuario, personagem


def escolher(personagem, combate):
    golpes, _ = services.montar_golpes(personagem)
    est = combate.estado["jogador"]
    pocoes = {p.consumivel.chave: p.quantidade for p in personagem.consumiveis.select_related("consumivel")}
    if est["vida"] < 0.4 * est["vida_max"] and pocoes.get("pocao_vida"):
        return "item:pocao_vida"
    if est["mana"] < 8 and pocoes.get("pocao_mana"):
        return "item:pocao_mana"
    melhor, valor = services.ATACAR, 0
    for chave, g in golpes.items():
        if g.custo_mana > est["mana"]:
            continue
        if g.tipo == "cura" and est["vida"] < 0.5 * est["vida_max"]:
            return chave
        if g.tipo == "milagre":
            return chave + (":cura" if est["vida"] < 0.4 * est["vida_max"] else ":dano")
        if g.tipo in ("ataque", "ataque_fisico"):
            v = g.poder * (3 if g.efeito == "triplo" else 1)
            if v > valor:
                melhor, valor = chave, v
    return melhor


def expedicao(personagem, rng):
    services.iniciar(personagem, rng)
    andares = 0
    while True:
        combate = Combate.objects.filter(resultado="em_andamento", expedicao__personagem=personagem).first()
        while combate and combate.resultado == "em_andamento":
            combate = services.agir(personagem, combate.estado["turno"], escolher(personagem, combate), rng=rng)
        if combate.resultado == "derrota":
            services.curar(personagem)
            return andares
        andares += 1
        if combate.expedicao.status == "concluida":
            return andares
        services.avancar(personagem, rng)


if __name__ == "__main__":
    tentativas = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    rng = random.Random(7)
    print(f"{'classe':<10} {'nível':>5}  andares vencidos (0/1/2/3) em %   chefe vencido")
    for classe in Classe.objects.order_by("nome"):
        for nivel in (1, 2, 3, 4, 5):
            contagem = Counter()
            for _ in range(tentativas):
                usuario, personagem = montar(classe, nivel)
                contagem[expedicao(personagem, rng)] += 1
                usuario.delete()
            linha = " / ".join(f"{100 * contagem[n] // tentativas:>3}" for n in range(4))
            print(f"{classe.nome:<10} {nivel:>5}  {linha}   {100 * contagem[3] // tentativas}%")
