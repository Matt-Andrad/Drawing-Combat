from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from contas.models import ModeloBase


class Atributo(ModeloBase):
    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=30)
    valor_base = models.PositiveIntegerField()
    ganho_por_ponto = models.PositiveIntegerField(default=1)
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem"]

    def __str__(self):
        return self.nome


class Raca(ModeloBase):
    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=20)

    class Meta:
        ordering = ["nome"]
        verbose_name = "raça"

    def __str__(self):
        return self.nome


class RacaModificador(models.Model):
    raca = models.ForeignKey(Raca, on_delete=models.CASCADE, related_name="modificadores")
    atributo = models.ForeignKey(Atributo, on_delete=models.CASCADE)
    modificador = models.IntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["raca", "atributo"], name="raca_atributo")]


class Sprite(ModeloBase):
    class Genero(models.TextChoices):
        MASCULINO = "m", "Masculino"
        FEMININO = "f", "Feminino"

    raca = models.ForeignKey(Raca, on_delete=models.CASCADE, related_name="sprites")
    genero = models.CharField(max_length=1, choices=Genero.choices)
    variante = models.PositiveSmallIntegerField(default=1)
    url = models.CharField("arquivo em static/", max_length=200)

    class Meta:
        ordering = ["raca__nome", "genero", "variante"]
        constraints = [
            models.UniqueConstraint(fields=["raca", "genero", "variante"], name="sprite_unico")
        ]

    def __str__(self):
        return f"{self.raca} ({self.get_genero_display()}, aparência {self.variante})"


class Classe(ModeloBase):
    chave = models.SlugField(unique=True)
    nome = models.CharField(max_length=20)
    categoria_vantagem = models.ForeignKey("itens.CategoriaEquipamento", on_delete=models.PROTECT)
    bonus_percentual = models.PositiveIntegerField()
    habilidades = models.ManyToManyField("itens.Habilidade", through="ClasseHabilidade")

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class ClasseHabilidade(models.Model):
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE)
    habilidade = models.ForeignKey("itens.Habilidade", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["classe", "habilidade"], name="classe_habilidade")
        ]


class Personagem(ModeloBase):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="personagens"
    )
    raca = models.ForeignKey(Raca, on_delete=models.PROTECT)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT)
    sprite = models.ForeignKey(Sprite, on_delete=models.PROTECT)
    nome = models.CharField(max_length=24)
    nivel = models.PositiveIntegerField(default=1)
    xp_atual = models.PositiveIntegerField(default=0)
    pontos_livres = models.PositiveIntegerField(default=0)
    slot = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(3)]
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slot"]
        verbose_name_plural = "personagens"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "slot"], name="um_personagem_por_slot"),
            models.CheckConstraint(condition=models.Q(slot__gte=1, slot__lte=3), name="slot_1_a_3"),
        ]

    @property
    def xp_necessario(self):
        return self.nivel * 100

    def __str__(self):
        return self.nome


class PersonagemAtributo(models.Model):
    personagem = models.ForeignKey(
        Personagem, on_delete=models.CASCADE, related_name="atributos_distribuidos"
    )
    atributo = models.ForeignKey(Atributo, on_delete=models.CASCADE)
    pontos_distribuidos = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["personagem", "atributo"], name="personagem_atributo")
        ]
