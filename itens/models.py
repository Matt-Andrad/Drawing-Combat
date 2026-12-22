from django.conf import settings
from django.db import models

from contas.models import ModeloBase


class Habilidade(ModeloBase):
    class Tipo(models.TextChoices):
        ATAQUE = "ataque", "Ataque (tipo da arma)"
        ATAQUE_FISICO = "ataque_fisico", "Ataque físico"
        CURA = "cura", "Cura"
        BUFF = "buff", "Melhoria própria"
        DEBUFF = "debuff", "Enfraquecimento"
        MILAGRE = "milagre", "Milagre (dano ou cura)"
        PASSIVA = "passiva", "Passiva"

    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=50)
    descricao = models.CharField(max_length=160)
    tipo = models.CharField(max_length=14, choices=Tipo.choices)
    poder = models.PositiveIntegerField("poder (%)", default=100)
    custo_mana = models.PositiveIntegerField(default=0)
    efeito = models.SlugField(blank=True)

    def __str__(self):
        return self.nome


class CategoriaEquipamento(ModeloBase):
    class TipoDano(models.TextChoices):
        FISICO = "fisico", "Físico"
        MAGICO = "magico", "Mágico"

    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=30)
    tipo = models.CharField(max_length=10, default="arma")
    tipo_dano = models.CharField(max_length=6, choices=TipoDano.choices)
    habilidade_base = models.ForeignKey(Habilidade, on_delete=models.PROTECT)

    class Meta:
        verbose_name = "categoria de equipamento"

    def __str__(self):
        return self.nome


class ItemModelo(ModeloBase):
    chave = models.SlugField(unique=True)
    categoria = models.ForeignKey(CategoriaEquipamento, on_delete=models.PROTECT)
    nome = models.CharField(max_length=30)
    feminino = models.BooleanField(default=False)
    maos = models.PositiveSmallIntegerField()
    sprite_padrao_url = models.CharField(max_length=200)

    def __str__(self):
        return self.nome


class ItemBonus(models.Model):
    item_modelo = models.ForeignKey(ItemModelo, on_delete=models.CASCADE, related_name="bonus")
    atributo = models.ForeignKey("personagens.Atributo", on_delete=models.CASCADE)
    valor = models.IntegerField()


class Raridade(ModeloBase):
    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=20)
    quantidade_titulos = models.PositiveSmallIntegerField()
    chance = models.FloatField("chance na roleta (%)")
    ordem = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["ordem"]

    def __str__(self):
        return self.nome


class Titulo(ModeloBase):
    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=60)
    nome_feminino = models.CharField(max_length=60)
    raridade_minima = models.ForeignKey(Raridade, on_delete=models.PROTECT)

    class Meta:
        verbose_name = "título"

    def __str__(self):
        return self.nome


class TituloHabilidade(models.Model):
    titulo = models.ForeignKey(Titulo, on_delete=models.CASCADE, related_name="habilidades")
    categoria = models.ForeignKey(CategoriaEquipamento, on_delete=models.CASCADE)
    habilidade = models.ForeignKey(Habilidade, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["titulo", "categoria"], name="titulo_categoria")
        ]


class Arte(ModeloBase):
    class Status(models.TextChoices):
        ATIVA = "ativa", "Ativa"
        REMOVIDA = "removida", "Removida"

    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    url_imagem = models.CharField(max_length=400)
    url_json = models.CharField(max_length=400)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ATIVA)
    criado_em = models.DateTimeField(auto_now_add=True)


class Equipamento(ModeloBase):
    item_modelo = models.ForeignKey(ItemModelo, on_delete=models.PROTECT)
    raridade = models.ForeignKey(Raridade, on_delete=models.PROTECT)
    personagem_dono = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="equipamentos"
    )
    arte = models.OneToOneField(
        Arte, on_delete=models.SET_NULL, null=True, blank=True, related_name="equipamento"
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    @property
    def titulos(self):
        return sorted(
            (et.titulo for et in self.titulos_rel.all()),
            key=lambda t: (t.raridade_minima.ordem, t.nome),
        )

    @property
    def nome(self):
        """Nome do item seguido dos títulos: "Espada Flamejante com Mãos"."""
        modelo = self.item_modelo
        texto = modelo.nome
        for t in self.titulos:
            parte = t.nome_feminino if modelo.feminino else t.nome
            if t.chave == "a_melhor":
                texto = f"{'A' if modelo.feminino else 'O'} Melhor {texto}"
            elif t.chave == "quadrado":
                texto = f"{texto}²"
            else:
                texto = f"{texto} {parte}"
        return texto

    @property
    def imagem_url(self):
        from .armazenamento import url_publica

        if self.arte and self.arte.status == Arte.Status.ATIVA:
            return url_publica(self.arte.url_imagem)
        from django.templatetags.static import static

        return static(self.item_modelo.sprite_padrao_url)

    def __str__(self):
        return self.nome


class EquipamentoTitulo(models.Model):
    equipamento = models.ForeignKey(
        Equipamento, on_delete=models.CASCADE, related_name="titulos_rel"
    )
    titulo = models.ForeignKey(Titulo, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["equipamento", "titulo"], name="equipamento_titulo")
        ]


class PersonagemEquipamento(models.Model):
    personagem = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="equipados"
    )
    equipamento = models.OneToOneField(Equipamento, on_delete=models.CASCADE, related_name="uso")
    slot = models.CharField(max_length=16)

    class Meta:
        ordering = ["slot"]
        constraints = [models.UniqueConstraint(fields=["personagem", "slot"], name="slot_ocupado")]


class PersonagemHabilidade(models.Model):
    personagem = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="escolhidas"
    )
    habilidade = models.ForeignKey(Habilidade, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["personagem", "habilidade"], name="habilidade_unica")
        ]


class Giro(ModeloBase):
    personagem = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="giros"
    )
    equipamento = models.OneToOneField(Equipamento, on_delete=models.CASCADE)
    custo_ouro = models.PositiveIntegerField()
    criado_em = models.DateTimeField(auto_now_add=True)


class Consumivel(ModeloBase):
    class Tipo(models.TextChoices):
        VIDA = "vida", "Recupera vida"
        MANA = "mana", "Recupera mana"
        FORCA = "forca", "Aumenta ataque"

    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=30)
    tipo = models.CharField(max_length=5, choices=Tipo.choices)
    valor_efeito = models.PositiveIntegerField()
    preco_prata = models.PositiveIntegerField()

    class Meta:
        verbose_name = "consumível"
        verbose_name_plural = "consumíveis"

    def __str__(self):
        return self.nome


class InventarioConsumivel(models.Model):
    personagem = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="consumiveis"
    )
    consumivel = models.ForeignKey(Consumivel, on_delete=models.CASCADE)
    quantidade = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["personagem", "consumivel"], name="pilha_consumivel")
        ]
