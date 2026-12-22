"""Cria (ou atualiza) os dados do jogo: raças, classes, armas, títulos, dungeon e monstros.

Sem opções, só cria o que falta e NÃO mexe no que já existe (assim ajustes feitos no /admin
sobrevivem a novos deploys). Com --atualizar, sobrescreve tudo com os valores deste arquivo.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from combate.models import DungeonAndar, Inimigo
from itens.models import (
    CategoriaEquipamento,
    Consumivel,
    Habilidade,
    ItemBonus,
    ItemModelo,
    Raridade,
    Titulo,
    TituloHabilidade,
)
from personagens.models import (
    Atributo,
    Classe,
    ClasseHabilidade,
    Raca,
    RacaModificador,
    Sprite,
)

# ---- Valores do jogo (todos ajustáveis) ---------------------------------------------------

ATRIBUTOS = [  # chave, nome, valor inicial, ganho por ponto
    ("vida", "Vida", 60, 5),
    ("mana", "Mana", 30, 3),
    ("ataque_fisico", "Ataque físico", 8, 1),
    ("ataque_magico", "Ataque mágico", 8, 1),
    ("defesa_fisica", "Defesa física", 4, 1),
    ("defesa_magica", "Defesa mágica", 4, 1),
    ("velocidade", "Velocidade", 5, 1),
]

RACAS = {  # chave: (nome, {atributo: modificador})
    "humano": ("Humano", {"vida": 10, "velocidade": -2}),
    "elfo": ("Elfo", {"ataque_magico": 2, "ataque_fisico": -2}),
    "orc": ("Orc", {"ataque_fisico": 2, "ataque_magico": -2}),
    "anao": ("Anão", {"defesa_fisica": 2, "defesa_magica": -2}),
    "goblin": ("Goblin", {"velocidade": 2, "vida": -10}),
    "hobbit": ("Hobbit", {"defesa_magica": 2, "defesa_fisica": -2}),
}
# Aparências desenhadas: (raça, gênero, variante) -> arquivo em static/img/sprites/
APARENCIAS = {
    (r, g, v): f"img/sprites/{r}-{g}{v}.png"
    for r in ("humano", "elfo", "anao", "goblin", "hobbit")
    for g in "mf"
    for v in (1, 2)
}
APARENCIAS.update({("orc", "m", 1): "img/sprites/orc-m1.svg", ("orc", "f", 1): "img/sprites/orc-f1.svg"})

HABILIDADES_BASE = {  # chave: (nome, descrição)
    "corte_rapido": ("Corte rápido", "Golpe simples com a arma."),
    "pancada": ("Pancada", "Golpe pesado e direto."),
    "rajada_arcana": ("Rajada arcana", "Descarga de energia mágica."),
    "disparo_certeiro": ("Disparo certeiro", "Tiro à distância."),
}
CATEGORIAS = {  # chave: (nome, tipo de dano, habilidade base)
    "leves": ("Armas leves", "fisico", "corte_rapido"),
    "pesadas": ("Armas pesadas", "fisico", "pancada"),
    "magicas": ("Armas mágicas", "magico", "rajada_arcana"),
    "distancia": ("Armas de distância", "fisico", "disparo_certeiro"),
}
# chave: (categoria, nome, feminino, mãos, bônus de atributo)
ARMAS = {
    "espada": ("leves", "Espada", True, 1, ("ataque_fisico", 4)),
    "katana": ("leves", "Katana", True, 1, ("ataque_fisico", 4)),
    "luvas": ("leves", "Luvas de Combate", True, 1, ("ataque_fisico", 4)),
    "facas": ("leves", "Facas", True, 1, ("ataque_fisico", 4)),
    "lanca": ("leves", "Lança", True, 1, ("ataque_fisico", 4)),
    "escudo": ("leves", "Escudo", False, 1, ("defesa_fisica", 3)),
    "espadona": ("pesadas", "Espadona", True, 2, ("ataque_fisico", 5)),
    "maca": ("pesadas", "Maça", True, 1, ("ataque_fisico", 5)),
    "martelo": ("pesadas", "Martelo", False, 2, ("ataque_fisico", 5)),
    "porrete": ("pesadas", "Porrete", False, 1, ("ataque_fisico", 5)),
    "machado": ("pesadas", "Machado", False, 2, ("ataque_fisico", 5)),
    "cajado": ("magicas", "Cajado", False, 1, ("ataque_magico", 5)),
    "grimorio": ("magicas", "Grimório", False, 1, ("ataque_magico", 5)),
    "bola-cristal": ("magicas", "Bola de Cristal", True, 1, ("ataque_magico", 5)),
    "varinha": ("magicas", "Varinha", True, 1, ("ataque_magico", 5)),
    "vassoura": ("magicas", "Vassoura", True, 2, ("ataque_magico", 5)),
    "arco": ("distancia", "Arco", False, 2, ("ataque_fisico", 4)),
    "besta": ("distancia", "Besta", True, 2, ("ataque_fisico", 4)),
    "estilingue": ("distancia", "Estilingue", False, 1, ("ataque_fisico", 4)),
    "funda": ("distancia", "Funda", True, 1, ("ataque_fisico", 4)),
}

HABILIDADES_CLASSE = {  # chave: (nome, descrição, tipo, poder, mana, efeito)
    "golpe_impactante": ("Golpe impactante", "Dano da arma e mais metade por cima.", "ataque", 150, 8, ""),
    "contemplem_o_mago": ("Contemplem o Mago", "Reduz 1 ponto de ataque e defesa do inimigo.", "debuff", 100, 8, "feitico"),
    "ark_killer": ("Ark killer", "Sobe seu ataque físico em 1 ponto.", "buff", 100, 6, "ark_killer"),
    "sementinha_dos_deuses": ("Sementinha dos Deuses", "Cura você.", "cura", 100, 8, ""),
    "preparado": ("Preparado", "Você ataca primeiro.", "passiva", 100, 0, "preparado"),
}
CLASSES = {  # chave: (nome, categoria com vantagem, habilidade)
    "guerreiro": ("Guerreiro", "leves", "golpe_impactante"),
    "mago": ("Mago", "magicas", "contemplem_o_mago"),
    "berserker": ("Berserker", "pesadas", "ark_killer"),
    "clerigo": ("Clérigo", "magicas", "sementinha_dos_deuses"),
    "atirador": ("Atirador", "distancia", "preparado"),
}
BONUS_CLASSE = 20

RARIDADES = [  # chave, nome, títulos, chance (%), ordem
    ("comum", "Comum", 0, 60, 1),
    ("raro", "Raro", 1, 27, 2),
    ("epico", "Épico", 2, 10, 3),
    ("lendario", "Lendário", 3, 3, 4),
]
# chave: (raridade do título, masculino, feminino, habilidade(nome, descrição, tipo, poder, mana, efeito))
TITULOS = {
    "flamejante": ("raro", "Flamejante", "Flamejante", ("Ataque flamejante", "Ataque que pode queimar o inimigo se for crítico.", "ataque", 100, 6, "queimando")),
    "congelante": ("raro", "Congelante", "Congelante", ("Ataque congelante", "Ataque que pode congelar o inimigo se for crítico.", "ataque", 100, 6, "congelado")),
    "de_slime": ("raro", "De Slime", "De Slime", ("Grudento", "Você toma menos dano por 3 turnos.", "buff", 100, 5, "grudento")),
    "longa": ("raro", "Longo", "Longa", ("Até onde isso vai?", "A arma passa a valer como arma de distância.", "passiva", 100, 0, "longa")),
    "possuida": ("raro", "Possuído", "Possuída", ("Possessão", "Sobe as duas defesas até o fim da luta.", "buff", 100, 6, "possessao")),
    "delicado": ("raro", "Delicado", "Delicada", ("Frulufrufru", "Sobe a defesa mágica enquanto equipado.", "passiva", 100, 0, "frulufrufru")),
    "brutal": ("raro", "Brutal", "Brutal", ("Ataque brutal", "Transforma o dano mágico em físico.", "ataque_fisico", 100, 5, "brutal")),
    "sanguinario": ("raro", "Sanguinário", "Sanguinária", ("Gore More", "Ataque que pode causar sangramento se for crítico.", "ataque", 100, 6, "sangramento")),
    "com_maos": ("epico", "Com Mãos", "Com Mãos", ("Quer uma mãozinha?", "A arma ocupa 1 mão a menos.", "passiva", 100, 0, "maozinha")),
    "dourado": ("epico", "Dourado", "Dourada", ("Toque de Midas", "Mais 25% de moedas na dungeon.", "passiva", 100, 0, "midas")),
    "semiautomatica": ("epico", "Semiautomático", "Semiautomática", ("TATATATATA!", "Três golpes com metade do dano cada.", "ataque", 50, 8, "triplo")),
    "impressionante": ("epico", "Com um título realmente impressionante", "Com um título realmente impressionante", ("Impressionante", "Sobe ataque físico e mágico enquanto equipado.", "passiva", 100, 0, "impressionante")),
    "quadrado": ("epico", "²", "²", ("Ataque²", "Dano do ataque somado ao seu ataque físico.", "ataque", 100, 8, "quadrado")),
    "nuclear": ("lendario", "Nuclear", "Nuclear", ("Radioativo", "Ataque que deixa o inimigo radioativo (dano por vários turnos).", "ataque", 90, 10, "radioativo")),
    "a_melhor": ("lendario", "A Melhor", "A Melhor", ("A Melhor...", "Dobra o efeito dos outros títulos do item.", "passiva", 100, 0, "a_melhor")),
    "divina": ("lendario", "Divino", "Divina", ("Milagre", "Escolha: dano enorme ou cura grande.", "milagre", 250, 15, "milagre")),
    "sanguineo": ("lendario", "Sanguíneo", "Sanguínea", ("Tipo O-", "Recupera 25% do dano causado.", "passiva", 100, 0, "roubo_vida")),
}

CONSUMIVEIS = [  # chave, nome, tipo, efeito, preço
    ("pocao_vida", "Poção de vida", "vida", 30, 15),
    ("pocao_mana", "Poção de mana", "mana", 20, 15),
    ("tonico_forca", "Tônico de força", "forca", 3, 25),
]

ANDARES = [  # número, nome, prata, ouro, consumíveis
    (1, "Entrada", 20, 0, 1),
    (2, "Corredores", 40, 0, 2),
    (3, "Covil do chefe", 60, 5, 3),
]
INIMIGOS = [  # chave, andar, nome, chefe, vida, atq fís, atq mág, def fís, def mág, vel, xp, imagem
    ("slime", 1, "Slime", False, 32, 7, 0, 1, 1, 3, 40, "slime.png"),
    ("zumbi", 1, "Zumbi", False, 38, 9, 0, 2, 0, 2, 40, "zumbi.png"),
    ("esqueleto", 1, "Esqueleto", False, 28, 9, 0, 1, 3, 5, 40, "esqueleto.png"),
    ("goblin", 1, "Goblin", False, 26, 8, 0, 1, 1, 8, 40, "goblin.png"),
    ("fantasma", 2, "Fantasma", False, 40, 3, 12, 6, 2, 7, 70, "fantasma.png"),
    ("troll", 2, "Troll", False, 55, 12, 0, 3, 2, 3, 70, "troll.svg"),
    ("ogro", 2, "Ogro", False, 60, 13, 0, 3, 1, 2, 70, "ogro.svg"),
    ("cavaleiro-negro", 2, "Cavaleiro Negro", False, 45, 11, 0, 5, 2, 6, 70, "cavaleiro-negro.png"),
    ("ent", 2, "Ent", False, 58, 10, 3, 4, 4, 1, 70, "ent.png"),
    ("elemental-fogo", 2, "Elemental de fogo", False, 40, 0, 12, 1, 5, 6, 70, "elemental-fogo.png"),
    ("dragao", 3, "Dragão", True, 100, 14, 14, 5, 5, 6, 150, "dragao.png"),
    ("rei-fantasma", 3, "Rei Fantasma", True, 85, 4, 15, 6, 3, 7, 150, "rei-fantasma.png"),
    ("lich", 3, "Lich", True, 85, 0, 16, 3, 7, 4, 150, "lich.svg"),
    ("mago-negro", 3, "Mago Negro", True, 80, 0, 16, 3, 6, 7, 150, "mago-negro.svg"),
]


class Command(BaseCommand):
    help = "Cria os dados do jogo (raças, classes, armas, títulos, dungeon, monstros)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--atualizar", action="store_true", help="sobrescreve valores já existentes"
        )

    def handle(self, *args, **opcoes):
        self.atualizar = opcoes["atualizar"]
        with transaction.atomic():
            self.atributos()
            self.racas()
            self.habilidades_e_categorias()
            self.armas()
            self.classes()
            self.raridades_e_titulos()
            self.consumiveis()
            self.dungeon()
        if opcoes.get("verbosity", 1) > 0:
            self.stdout.write(self.style.SUCCESS("Dados do jogo prontos."))

    def obter(self, modelo, busca, valores):
        """get_or_create; só reescreve os valores quando --atualizar."""
        objeto, criado = modelo.objects.get_or_create(**busca, defaults=valores)
        if not criado and self.atualizar:
            for campo, valor in valores.items():
                setattr(objeto, campo, valor)
            objeto.save()
        return objeto

    def atributos(self):
        self.attr = {}
        for ordem, (chave, nome, base, ganho) in enumerate(ATRIBUTOS):
            self.attr[chave] = self.obter(
                Atributo,
                {"chave": chave},
                {"nome": nome, "valor_base": base, "ganho_por_ponto": ganho, "ordem": ordem},
            )

    def racas(self):
        for chave, (nome, mods) in RACAS.items():
            raca = self.obter(Raca, {"chave": chave}, {"nome": nome})
            for atributo, valor in mods.items():
                self.obter(
                    RacaModificador,
                    {"raca": raca, "atributo": self.attr[atributo]},
                    {"modificador": valor},
                )
        for (chave, genero, variante), url in APARENCIAS.items():
            self.obter(
                Sprite,
                {"raca": Raca.objects.get(chave=chave), "genero": genero, "variante": variante},
                {"url": url},
            )

    def habilidade(self, chave, nome, descricao, tipo, poder, mana, efeito):
        return self.obter(
            Habilidade,
            {"chave": chave},
            {"nome": nome, "descricao": descricao, "tipo": tipo, "poder": poder,
             "custo_mana": mana, "efeito": efeito},
        )

    def habilidades_e_categorias(self):
        self.cat = {}
        for chave, (nome, tipo_dano, base) in CATEGORIAS.items():
            n, d = HABILIDADES_BASE[base]
            hab = self.habilidade(base, n, d, "ataque", 110, 0, "")
            self.cat[chave] = self.obter(
                CategoriaEquipamento,
                {"chave": chave},
                {"nome": nome, "tipo": "arma", "tipo_dano": tipo_dano, "habilidade_base": hab},
            )

    def armas(self):
        for chave, (cat, nome, fem, maos, (atributo, valor)) in ARMAS.items():
            modelo = self.obter(
                ItemModelo,
                {"chave": chave},
                {"categoria": self.cat[cat], "nome": nome, "feminino": fem, "maos": maos,
                 "sprite_padrao_url": f"img/armas/{chave}.svg"},
            )
            self.obter(
                ItemBonus,
                {"item_modelo": modelo, "atributo": self.attr[atributo]},
                {"valor": valor},
            )

    def classes(self):
        for chave, (nome, cat, hab) in CLASSES.items():
            classe = self.obter(
                Classe,
                {"chave": chave},
                {"nome": nome, "categoria_vantagem": self.cat[cat], "bonus_percentual": BONUS_CLASSE},
            )
            n, d, tipo, poder, mana, efeito = HABILIDADES_CLASSE[hab]
            habilidade = self.habilidade(hab, n, d, tipo, poder, mana, efeito)
            self.obter(ClasseHabilidade, {"classe": classe, "habilidade": habilidade}, {})

    def raridades_e_titulos(self):
        rar = {}
        for chave, nome, qtd, chance, ordem in RARIDADES:
            rar[chave] = self.obter(
                Raridade, {"chave": chave},
                {"nome": nome, "quantidade_titulos": qtd, "chance": chance, "ordem": ordem},
            )
        for chave, (raridade, masc, fem, hab) in TITULOS.items():
            titulo = self.obter(
                Titulo, {"chave": chave},
                {"nome": masc, "nome_feminino": fem, "raridade_minima": rar[raridade]},
            )
            n, d, tipo, poder, mana, efeito = hab
            habilidade = self.habilidade(f"t_{chave}", n, d, tipo, poder, mana, efeito)
            for categoria in self.cat.values():
                self.obter(
                    TituloHabilidade,
                    {"titulo": titulo, "categoria": categoria},
                    {"habilidade": habilidade},
                )

    def consumiveis(self):
        for chave, nome, tipo, valor, preco in CONSUMIVEIS:
            self.obter(
                Consumivel, {"chave": chave},
                {"nome": nome, "tipo": tipo, "valor_efeito": valor, "preco_prata": preco},
            )

    def dungeon(self):
        andares = {}
        for numero, nome, prata, ouro, qtd in ANDARES:
            andares[numero] = self.obter(
                DungeonAndar, {"numero": numero},
                {"nome": nome, "prata": prata, "ouro": ouro, "qtd_consumiveis": qtd},
            )
        for chave, andar, nome, chefe, vida, af, am, df, dm, vel, xp, imagem in INIMIGOS:
            self.obter(
                Inimigo, {"chave": chave},
                {"andar": andares[andar], "nome": nome, "chefe": chefe, "vida": vida,
                 "ataque_fisico": af, "ataque_magico": am, "defesa_fisica": df,
                 "defesa_magica": dm, "velocidade": vel, "xp_recompensa": xp,
                 "sprite_url": f"img/monstros/{imagem}"},
            )
