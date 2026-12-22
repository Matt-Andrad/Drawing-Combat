import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone


class ModeloBase(models.Model):
    """Chave primária UUID, como no DER."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("E-mail obrigatório")
        usuario = self.model(email=email.strip().lower(), **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, password=None, **extra):
        extra.update(
            papel=Usuario.Papel.ADMIN,
            is_staff=True,
            is_superuser=True,
            email_verificado_em=timezone.now(),
        )
        return self.create_user(email, password, **extra)


class Usuario(ModeloBase, AbstractBaseUser, PermissionsMixin):
    class Papel(models.TextChoices):
        JOGADOR = "jogador", "Jogador"
        MODERADOR = "moderador", "Moderador"
        ADMIN = "admin", "Administrador"

    class Status(models.TextChoices):
        ATIVO = "ativo", "Ativo"
        SUSPENSO = "suspenso", "Suspenso"
        BANIDO = "banido", "Banido"

    password = models.CharField("senha", max_length=128, db_column="senha_hash")
    email = models.EmailField("e-mail", unique=True)
    email_verificado_em = models.DateTimeField(null=True, blank=True)
    papel = models.CharField(max_length=10, choices=Papel.choices, default=Papel.JOGADOR)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ATIVO)
    suspenso_ate = models.DateTimeField(null=True, blank=True)
    is_staff = models.BooleanField("acessa o admin", default=False)

    objects = UsuarioManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "usuário"

    @property
    def is_active(self):
        if self.status == self.Status.BANIDO:
            return False
        if self.status == self.Status.SUSPENSO:
            return bool(self.suspenso_ate) and self.suspenso_ate <= timezone.now()
        return True

    def __str__(self):
        return self.email


class CodigoVerificacao(ModeloBase):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="codigos")
    codigo_hash = models.CharField(max_length=64)
    expira_em = models.DateTimeField()
    usado_em = models.DateTimeField(null=True, blank=True)
    tentativas = models.PositiveSmallIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)


class Carteira(models.Model):
    usuario = models.OneToOneField(
        Usuario, on_delete=models.CASCADE, primary_key=True, related_name="carteira"
    )
    prata = models.PositiveIntegerField(default=0)
    ouro = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.usuario}: {self.prata} prata, {self.ouro} ouro"


class Transacao(ModeloBase):
    class Moeda(models.TextChoices):
        PRATA = "prata", "Prata"
        OURO = "ouro", "Ouro"

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="transacoes")
    moeda = models.CharField(max_length=5, choices=Moeda.choices)
    valor = models.IntegerField()
    motivo = models.CharField(max_length=80)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
