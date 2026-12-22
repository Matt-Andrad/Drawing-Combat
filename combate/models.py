from django.db import models

from contas.models import ModeloBase


class DungeonAndar(models.Model):
    numero = models.PositiveSmallIntegerField(primary_key=True)
    nome = models.CharField(max_length=30)
    prata = models.PositiveIntegerField()
    ouro = models.PositiveIntegerField(default=0)
    qtd_consumiveis = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["numero"]
        verbose_name = "andar da dungeon"
        verbose_name_plural = "andares da dungeon"

    def __str__(self):
        return f"{self.numero}º andar"


class Inimigo(ModeloBase):
    chave = models.SlugField(unique=True)
    andar = models.ForeignKey(
        DungeonAndar, on_delete=models.PROTECT, db_column="andar", related_name="inimigos"
    )
    nome = models.CharField(max_length=30)
    chefe = models.BooleanField(default=False)
    vida = models.PositiveIntegerField()
    ataque_fisico = models.PositiveIntegerField()
    ataque_magico = models.PositiveIntegerField()
    defesa_fisica = models.PositiveIntegerField()
    defesa_magica = models.PositiveIntegerField()
    velocidade = models.PositiveIntegerField()
    xp_recompensa = models.PositiveIntegerField()
    sprite_url = models.CharField(max_length=200)

    def __str__(self):
        return self.nome


class Expedicao(ModeloBase):
    class Status(models.TextChoices):
        EM_COMBATE = "em_combate", "Em combate"
        ENTRE_ANDARES = "entre_andares", "Entre andares"
        CONCLUIDA = "concluida", "Concluída"
        SAIU = "saiu", "Voltou à superfície"
        DERROTA = "derrota", "Derrotado (precisa se curar)"
        CURADO = "curado", "Derrotado e curado"

    ATIVAS = [Status.EM_COMBATE, Status.ENTRE_ANDARES]

    personagem = models.ForeignKey(
        "personagens.Personagem", on_delete=models.CASCADE, related_name="expedicoes"
    )
    andar_atual = models.PositiveSmallIntegerField(default=1)
    vida_atual = models.IntegerField()
    mana_atual = models.IntegerField()
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.EM_COMBATE)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "expedição"
        verbose_name_plural = "expedições"
        constraints = [
            models.UniqueConstraint(
                fields=["personagem"],
                condition=models.Q(status__in=["em_combate", "entre_andares"]),
                name="uma_expedicao_por_vez",
            )
        ]


class Combate(ModeloBase):
    class Resultado(models.TextChoices):
        EM_ANDAMENTO = "em_andamento", "Em andamento"
        VITORIA = "vitoria", "Vitória"
        DERROTA = "derrota", "Derrota"

    expedicao = models.ForeignKey(Expedicao, on_delete=models.CASCADE, related_name="combates")
    inimigo = models.ForeignKey(Inimigo, on_delete=models.PROTECT)
    resultado = models.CharField(
        max_length=12, choices=Resultado.choices, default=Resultado.EM_ANDAMENTO
    )
    xp_ganho = models.PositiveIntegerField(default=0)
    estado = models.JSONField(default=dict)  # vida, efeitos e relato da luta
    recompensa = models.JSONField(default=dict)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
