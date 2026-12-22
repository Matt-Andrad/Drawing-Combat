"""Gera os sprites provisórios (rabiscos em SVG) de personagens, armas e monstros.

São desenhos temporários: para usar a sua arte, substitua o arquivo de mesmo nome
em static/img/. Rode com: python ferramentas/gerar_sprites.py
"""

import random
from pathlib import Path

IMG = Path(__file__).resolve().parent.parent / "static" / "img"
INK = "#1f2430"
RED, BLUE, GREEN, YELLOW = "#ff3131", "#2f6fd0", "#3fa65a", "#ffcb2f"
BROWN, GREY, PURPLE, SKIN, ORANGE = "#a86b32", "#aab3bd", "#8a56c2", "#f6c9a0", "#ff8a1f"


class Desenho:
    """Acumula traços tremidos, como canetinha na mão de criança."""

    def __init__(self, semente, w, h):
        self.r = random.Random(semente)
        self.w, self.h = w, h
        self.partes = []

    def _j(self, v, q=1.6):
        return round(v + self.r.uniform(-q, q), 1)

    def linha(self, *pts, cor=INK, esp=4, fill="none", fecha=False):
        d = f"M{self._j(pts[0][0])} {self._j(pts[0][1])}"
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            mx, my = self._j((x0 + x1) / 2, 2.5), self._j((y0 + y1) / 2, 2.5)
            d += f" Q{mx} {my} {self._j(x1)} {self._j(y1)}"
        if fecha:
            d += " Z"
        self.partes.append(
            f'<path d="{d}" stroke="{cor}" stroke-width="{esp}" fill="{fill}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def forma(self, *pts, fill, cor=INK, esp=4):
        self.linha(*pts, pts[0], cor=cor, esp=esp, fill=fill, fecha=True)

    def bola(self, cx, cy, rx, ry=None, fill="none", cor=INK, esp=4):
        import math

        ry = ry or rx
        pts = [
            (cx + rx * math.cos(a * math.pi / 5), cy + ry * math.sin(a * math.pi / 5))
            for a in range(10)
        ]
        self.forma(*pts, fill=fill, cor=cor, esp=esp)

    def ponto(self, x, y, r=3.5, cor=INK):
        self.partes.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{cor}"/>')

    def salvar(self, caminho):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}">{"".join(self.partes)}</svg>\n',
            encoding="utf-8",
        )


def personagem(raca, genero):
    d = Desenho(f"{raca}{genero}", 200, 240)
    baixo = {"anao": 30, "goblin": 26, "hobbit": 40}.get(raca, -6 if raca == "elfo" else 0)
    cx, cy, r = 100, 58 + baixo, 30
    pele = {"orc": "#9ccf7a", "goblin": "#bfe06a"}.get(raca, SKIN)
    roupa = {"humano": BLUE, "elfo": GREEN, "orc": BROWN, "anao": RED, "goblin": PURPLE,
             "hobbit": YELLOW}[raca]
    cabelo = {"humano": BROWN, "elfo": YELLOW, "orc": INK, "anao": ORANGE, "goblin": INK,
              "hobbit": BROWN}[raca]
    quadril = cy + r + (58 if raca not in ("anao", "hobbit") else 40)

    if genero == "f":
        d.forma((cx - 34, cy - 8), (cx - 40, cy + 44), (cx - 20, cy + 30), fill=cabelo, esp=3)
        d.forma((cx + 34, cy - 8), (cx + 40, cy + 44), (cx + 20, cy + 30), fill=cabelo, esp=3)
    if raca in ("elfo", "goblin"):
        ponta = 26 if raca == "goblin" else 17
        d.forma((cx - 27, cy - 8), (cx - 27 - ponta, cy - 22), (cx - 25, cy + 8), fill=pele, esp=3)
        d.forma((cx + 27, cy - 8), (cx + 27 + ponta, cy - 22), (cx + 25, cy + 8), fill=pele, esp=3)
    d.bola(cx, cy, r, fill=pele)
    if genero == "f":
        d.forma((cx - 28, cy - 12), (cx - 12, cy - 34), (cx + 16, cy - 34), (cx + 29, cy - 12),
                (cx + 4, cy - 20), fill=cabelo, esp=3)
    else:
        for dx in (-18, -6, 6, 18):
            d.linha((cx + dx * 0.8, cy - 27), (cx + dx, cy - 42), cor=cabelo, esp=5)
    d.ponto(cx - 10, cy - 4)
    d.ponto(cx + 10, cy - 4)
    d.linha((cx - 11, cy + 10), (cx, cy + 16), (cx + 11, cy + 10), esp=3)
    if raca == "orc":
        d.forma((cx - 9, cy + 15), (cx - 6, cy + 4), (cx - 3, cy + 15), fill="#fff", esp=2)
        d.forma((cx + 3, cy + 15), (cx + 6, cy + 4), (cx + 9, cy + 15), fill="#fff", esp=2)
    if raca == "anao" and genero == "m":
        d.forma((cx - 24, cy + 8), (cx - 14, cy + 46), (cx, cy + 56), (cx + 14, cy + 46),
                (cx + 24, cy + 8), (cx, cy + 20), fill=cabelo, esp=3)
    pescoco = cy + r
    # tronco, braços e pernas de stickman
    d.forma((cx, pescoco + 8), (cx - 22, quadril), (cx + 22, quadril), fill=roupa, esp=3)
    d.linha((cx, pescoco), (cx, quadril))
    d.linha((cx - 48, pescoco + 40), (cx, pescoco + 14), (cx + 48, pescoco + 40))
    d.linha((cx - 26, 228), (cx, quadril), (cx + 26, 228))
    d.linha((cx - 40, 228), (cx - 26, 228))
    d.linha((cx + 26, 228), (cx + 40, 228))
    d.salvar(IMG / "sprites" / f"{raca}-{genero}.svg")


def armas():
    def novo(n):
        return Desenho(n, 100, 100)

    def fim(d, n):
        d.salvar(IMG / "armas" / f"{n}.svg")

    for nome, larg, curva in (("espada", 7, 0), ("katana", 5, 9), ("espadona", 12, 0)):
        d = novo(nome)
        d.forma((28, 66), (76 + curva / 2, 10), (88, 12), (86, 24 + curva), (36, 74), fill=GREY, esp=3)
        d.linha((18, 58), (32 + larg, 82), esp=7, cor=YELLOW)
        d.linha((28, 72), (13, 87), esp=9, cor=BROWN)
        fim(d, nome)
    d = novo("luvas")
    d.forma((20, 60), (22, 30), (40, 20), (70, 22), (78, 44), (62, 62), fill=RED)
    d.forma((24, 62), (60, 64), (58, 84), (28, 82), fill=YELLOW)
    d.linha((70, 40), (56, 46), (48, 40))
    fim(d, "luvas")
    d = novo("facas")
    for dx in (0, 34):
        d.forma((18 + dx, 56), (44 + dx, 12), (50 + dx, 44), (34 + dx, 64), fill=GREY, esp=3)
        d.linha((28 + dx, 62), (12 + dx, 84), esp=8, cor=BROWN)
    fim(d, "facas")
    d = novo("lanca")
    d.linha((12, 90), (68, 32), esp=6, cor=BROWN)
    d.forma((62, 26), (90, 10), (76, 40), fill=GREY, esp=3)
    fim(d, "lanca")
    d = novo("escudo")
    d.forma((16, 16), (50, 10), (84, 16), (80, 60), (50, 90), (20, 60), fill=BLUE)
    d.linha((50, 24), (50, 70), cor=YELLOW, esp=8)
    d.linha((30, 40), (70, 40), cor=YELLOW, esp=8)
    fim(d, "escudo")
    for nome in ("maca", "martelo", "porrete", "machado"):
        d = novo(nome)
        d.linha((18, 90), (64, 32), esp=8, cor=BROWN)
        if nome == "maca":
            d.bola(68, 28, 17, fill=GREY)
            for a, b in ((68, 3), (93, 28), (86, 10), (48, 10)):
                d.linha((68, 28), (a, b), esp=3)
        elif nome == "martelo":
            d.forma((42, 14), (60, 2), (94, 38), (78, 52), fill=GREY)
        elif nome == "porrete":
            d.forma((52, 40), (58, 8), (84, 6), (92, 26), (68, 46), fill=BROWN)
            d.ponto(72, 20, 3)
        else:
            d.forma((56, 30), (46, 4), (74, 6), (96, 26), (94, 52), (72, 40), fill=GREY)
        fim(d, nome)
    d = novo("cajado")
    d.linha((26, 92), (58, 36), esp=7, cor=BROWN)
    d.bola(66, 22, 15, fill=PURPLE)
    d.linha((84, 6), (92, 2), cor=YELLOW)
    fim(d, "cajado")
    d = novo("grimorio")
    d.forma((20, 14), (80, 18), (78, 86), (18, 82), fill=PURPLE)
    d.linha((30, 16), (28, 82), esp=3)
    d.bola(55, 48, 14, fill=YELLOW, esp=3)
    d.ponto(55, 48, 5)
    fim(d, "grimorio")
    d = novo("bola-cristal")
    d.bola(50, 42, 30, fill="#bfe3ff")
    d.linha((34, 30), (46, 20), cor="#fff", esp=5)
    d.forma((28, 70), (72, 70), (82, 88), (18, 88), fill=BROWN)
    fim(d, "bola-cristal")
    d = novo("varinha")
    d.linha((16, 88), (62, 40), esp=6, cor=BROWN)
    d.forma((72, 8), (77, 24), (93, 26), (80, 35), (86, 51), (71, 41), (58, 50), (62, 34),
            (50, 24), (66, 23), fill=YELLOW, esp=3)
    fim(d, "varinha")
    d = novo("vassoura")
    d.linha((88, 10), (42, 58), esp=6, cor=BROWN)
    d.forma((36, 52), (48, 64), (32, 92), (8, 68), fill=YELLOW)
    for a, b in ((14, 76), (22, 84), (30, 88)):
        d.linha((40, 60), (a, b), esp=2)
    fim(d, "vassoura")
    d = novo("arco")
    d.linha((26, 8), (66, 22), (80, 52), (62, 88), esp=7, cor=BROWN)
    d.linha((26, 8), (62, 88), esp=2)
    d.linha((12, 66), (70, 36), esp=3)
    d.forma((66, 30), (82, 30), (73, 44), fill=GREY, esp=2)
    fim(d, "arco")
    d = novo("besta")
    d.linha((16, 84), (64, 36), esp=10, cor=BROWN)
    d.linha((38, 14), (74, 28), (86, 62), esp=7, cor=GREY)
    d.linha((38, 14), (48, 52), (86, 62), esp=2)
    fim(d, "besta")
    d = novo("estilingue")
    d.linha((50, 92), (50, 56), (24, 18), esp=9, cor=BROWN)
    d.linha((50, 56), (76, 18), esp=9, cor=BROWN)
    d.linha((24, 20), (50, 44), (76, 20), cor=RED, esp=3)
    d.bola(50, 44, 8, fill=GREY, esp=3)
    fim(d, "estilingue")
    d = novo("funda")
    d.linha((20, 8), (36, 50), (48, 66), esp=4, cor=BROWN)
    d.linha((80, 10), (70, 54), (62, 68), esp=4, cor=BROWN)
    d.bola(55, 72, 18, 12, fill=YELLOW)
    d.bola(55, 66, 9, fill=GREY, esp=3)
    fim(d, "funda")


def monstros():
    def novo(n):
        return Desenho(n, 200, 200)

    def olhos(d, x, y, dx=18, r=5, cor=INK):
        d.ponto(x - dx, y, r, cor)
        d.ponto(x + dx, y, r, cor)

    def boca(d, x, y, brava=True):
        d.linha((x - 22, y + (8 if brava else 0)), (x, y - (2 if brava else -12)),
                (x + 22, y + (8 if brava else 0)))

    def humanoide(d, pele, roupa, escala=1.0):
        d.bola(100, 58, 30 * escala, fill=pele)
        d.forma((74, 88), (126, 88), (100 + 40 * escala, 150), (100 - 40 * escala, 150), fill=roupa)
        d.linha((30, 130), (76, 94))
        d.linha((170, 130), (124, 94))
        d.linha((70, 192), (84, 150))
        d.linha((130, 192), (116, 150))

    def salvar(d, n):
        d.salvar(IMG / "monstros" / f"{n}.svg")

    d = novo("slime")
    d.forma((24, 180), (34, 112), (66, 74), (100, 62), (140, 78), (170, 118), (178, 180),
            (130, 172), (100, 184), (62, 172), fill="#7fd86b")
    olhos(d, 100, 122, 24, 7)
    boca(d, 100, 146, False)
    d.linha((60, 100), (76, 86), cor="#fff", esp=6)
    salvar(d, "slime")
    d = novo("zumbi")
    humanoide(d, "#a9c99a", GREY)
    d.ponto(88, 52, 8)
    d.ponto(114, 56, 3)
    boca(d, 100, 70)
    d.linha((82, 34), (108, 30), (100, 44), cor=RED, esp=3)
    salvar(d, "zumbi")
    d = novo("esqueleto")
    d.bola(100, 56, 32, fill="#fff")
    olhos(d, 100, 52, 13, 8)
    d.linha((86, 74), (114, 74))
    for x in (92, 100, 108):
        d.linha((x, 70), (x, 80), esp=3)
    d.linha((100, 88), (100, 148))
    for y in (102, 116, 130):
        d.linha((76, y + 6), (100, y - 4), (124, y + 6))
    d.linha((40, 140), (100, 100), (160, 140))
    d.linha((66, 192), (100, 148), (134, 192))
    salvar(d, "esqueleto")
    d = novo("goblin")
    d.forma((68, 56), (16, 30), (70, 86), fill="#bfe06a")
    d.forma((132, 56), (184, 30), (130, 86), fill="#bfe06a")
    humanoide(d, "#bfe06a", BROWN, 1.15)
    olhos(d, 100, 54, 13, 6, RED)
    boca(d, 100, 70, False)
    salvar(d, "goblin")
    d = novo("fantasma")
    d.forma((48, 180), (46, 80), (70, 36), (100, 26), (132, 38), (154, 82), (156, 182),
            (134, 162), (114, 184), (92, 162), (70, 184), fill="#e8f1ff")
    olhos(d, 100, 80, 20, 9)
    d.bola(100, 116, 11, 15, fill=INK)
    salvar(d, "fantasma")
    for nome, pele, roupa in (("troll", "#86b98a", BROWN), ("ogro", "#d9a066", GREEN)):
        d = novo(nome)
        humanoide(d, pele, roupa, 1.35)
        olhos(d, 100, 48, 14, 4)
        boca(d, 100, 70)
        if nome == "troll":
            d.bola(100, 60, 9, fill=pele, esp=3)
            d.linha((84, 22), (92, 6), (100, 24), (110, 4), (116, 24), cor=GREEN)
        else:
            d.forma((92, 26), (100, 2), (108, 26), fill="#fff", esp=3)
            d.linha((150, 140), (186, 60), esp=14, cor=BROWN)
        salvar(d, nome)
    d = novo("cavaleiro-negro")
    humanoide(d, "#39404f", "#39404f", 1.1)
    d.forma((70, 30), (130, 30), (132, 86), (68, 86), fill="#39404f")
    d.linha((78, 54), (122, 54), cor=RED, esp=6)
    d.linha((100, 30), (112, 6), (132, 14), cor=RED, esp=8)
    d.linha((170, 130), (188, 30), esp=8, cor=GREY)
    salvar(d, "cavaleiro-negro")
    d = novo("ent")
    d.forma((70, 190), (78, 84), (122, 84), (132, 190), fill=BROWN)
    d.bola(100, 56, 62, 40, fill=GREEN)
    d.linha((78, 112), (34, 90), (22, 60), esp=8, cor=BROWN)
    d.linha((122, 112), (168, 92), (180, 60), esp=8, cor=BROWN)
    olhos(d, 100, 112, 13, 6)
    boca(d, 100, 142)
    salvar(d, "ent")
    d = novo("elemental-fogo")
    d.forma((100, 8), (122, 58), (150, 38), (150, 90), (176, 132), (148, 182), (100, 192),
            (52, 182), (26, 132), (52, 88), (50, 40), (78, 60), fill=ORANGE, cor=RED)
    d.forma((100, 78), (128, 140), (100, 176), (72, 140), fill=YELLOW, cor=ORANGE)
    olhos(d, 100, 122, 16, 6)
    boca(d, 100, 146)
    salvar(d, "elemental-fogo")
    d = novo("dragao")
    d.forma((60, 110), (8, 42), (46, 58), (40, 28), (76, 62), (90, 100), fill=ORANGE)
    d.forma((140, 110), (192, 42), (154, 58), (160, 28), (124, 62), (110, 100), fill=ORANGE)
    d.bola(100, 144, 44, 40, fill=RED)
    d.forma((66, 60), (100, 42), (134, 60), (128, 106), (100, 118), (72, 106), fill=RED)
    d.linha((76, 58), (64, 26), (90, 48), esp=6, cor=YELLOW)
    d.linha((124, 58), (136, 26), (110, 48), esp=6, cor=YELLOW)
    olhos(d, 100, 72, 15, 6, YELLOW)
    d.linha((82, 98), (90, 108), (100, 98), (110, 108), (118, 98), cor="#fff")
    d.linha((134, 168), (184, 182), (190, 156), esp=10, cor=RED)
    salvar(d, "dragao")
    for nome, pele, manto in (("rei-fantasma", "#e8f1ff", "#9db8e8"), ("lich", "#fff", PURPLE),
                              ("mago-negro", "#39404f", "#1f2430")):
        d = novo(nome)
        d.forma((64, 90), (136, 90), (168, 190), (32, 190), fill=manto)
        d.bola(100, 68, 28, fill=pele)
        olhos(d, 100, 66, 11, 6, {"mago-negro": RED, "lich": GREEN}.get(nome, INK))
        boca(d, 100, 80)
        if nome == "mago-negro":
            d.forma((52, 48), (148, 48), (114, 40), (128, 2), (82, 38), fill=PURPLE)
        else:
            d.forma((70, 46), (68, 14), (86, 32), (100, 6), (114, 32), (132, 14), (130, 46),
                    fill=YELLOW)
        d.linha((172, 190), (164, 56), esp=7, cor=BROWN)
        d.bola(163, 42, 13, fill=GREEN if nome == "lich" else RED)
        salvar(d, nome)


if __name__ == "__main__":
    for raca in ("humano", "elfo", "orc", "anao", "goblin", "hobbit"):
        for genero in ("m", "f"):
            personagem(raca, genero)
    armas()
    monstros()
    print("sprites gerados em", IMG)
