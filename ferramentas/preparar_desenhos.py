"""Prepara os desenhos originais (1000x1000 com fundo transparente) para o jogo.

Corta o espaço em branco, reduz todos com a MESMA escala (o hobbit continua menor que o
elfo) e alinha os pés embaixo, para que os personagens fiquem no mesmo "chão" na arena.

Uso: python ferramentas/preparar_desenhos.py PASTA_ORIGINAIS PASTA_DESTINO ESCALA
"""

import sys
from pathlib import Path

from PIL import Image

MARGEM = 6


def preparar(entrada, saida, escala):
    arquivos = sorted(Path(entrada).glob("*.png"))
    cortados = {}
    for arquivo in arquivos:
        imagem = Image.open(arquivo).convert("RGBA")
        caixa = imagem.getchannel("A").getbbox()
        recorte = imagem.crop(caixa)
        novo = (max(1, round(recorte.width * escala)), max(1, round(recorte.height * escala)))
        cortados[arquivo.name] = recorte.resize(novo, Image.LANCZOS)
    largura = max(i.width for i in cortados.values()) + 2 * MARGEM
    altura = max(i.height for i in cortados.values()) + 2 * MARGEM
    Path(saida).mkdir(parents=True, exist_ok=True)
    for nome, imagem in cortados.items():
        folha = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
        folha.paste(imagem, ((largura - imagem.width) // 2, altura - MARGEM - imagem.height), imagem)
        folha.save(Path(saida) / nome, optimize=True)
    print(f"{len(cortados)} arquivos, {largura}x{altura}px cada")


if __name__ == "__main__":
    preparar(sys.argv[1], sys.argv[2], float(sys.argv[3]))
