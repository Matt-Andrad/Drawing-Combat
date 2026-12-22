"""Regras de conta: código por e-mail e movimentação de moedas."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import Carteira, CodigoVerificacao, Transacao, Usuario


class SaldoInsuficiente(Exception):
    pass


def _hash(usuario, codigo):
    return salted_hmac("contas.codigo", f"{usuario.pk}:{codigo}", algorithm="sha256").hexdigest()


def enviar_codigo(usuario):
    """Gera um código novo (invalida o anterior). Respeita o intervalo de reenvio."""
    agora = timezone.now()
    limite = agora - timedelta(seconds=settings.CODIGO_REENVIO_SEGUNDOS)
    if usuario.codigos.filter(criado_em__gt=limite, usado_em__isnull=True).exists():
        return False
    codigo = f"{secrets.randbelow(10**6):06d}"
    with transaction.atomic():
        usuario.codigos.filter(usado_em__isnull=True).update(expira_em=agora)
        registro = CodigoVerificacao.objects.create(
            usuario=usuario,
            codigo_hash=_hash(usuario, codigo),
            expira_em=agora + timedelta(minutes=settings.CODIGO_MINUTOS),
        )
    try:
        send_mail(
            "Seu código do Drawing & Combat",
            f"Seu código é {codigo}. Ele vale por {settings.CODIGO_MINUTOS} minutos.\n"
            "Se você não pediu este cadastro, ignore este e-mail.",
            None,
            [usuario.email],
        )
    except Exception:
        registro.delete()  # permite tentar de novo sem esperar o intervalo
        raise
    return True


def avisar_conta_existente(email):
    """Quem tenta cadastrar um e-mail já usado recebe só um aviso, sem revelar isso na tela."""
    send_mail(
        "Você já tem conta no Drawing & Combat",
        "Alguém tentou criar uma conta com este e-mail. Se foi você, é só entrar com sua senha.",
        None,
        [email],
    )


@transaction.atomic
def verificar_codigo(usuario, codigo):
    registro = (
        usuario.codigos.select_for_update()
        .filter(usado_em__isnull=True, expira_em__gt=timezone.now())
        .order_by("-criado_em")
        .first()
    )
    if registro is None:
        return False, "O código expirou. Peça um novo."
    if registro.tentativas >= settings.CODIGO_TENTATIVAS:
        return False, "Muitas tentativas. Peça um código novo."
    if not constant_time_compare(registro.codigo_hash, _hash(usuario, codigo)):
        registro.tentativas += 1
        registro.save(update_fields=["tentativas"])
        return False, "Código incorreto. Confira o e-mail e tente de novo."
    registro.usado_em = timezone.now()
    registro.save(update_fields=["usado_em"])
    return True, ""


@transaction.atomic
def ativar_conta(usuario, senha_hash):
    usuario = Usuario.objects.select_for_update().get(pk=usuario.pk)
    usuario.password = senha_hash
    usuario.email_verificado_em = timezone.now()
    usuario.save(update_fields=["password", "email_verificado_em"])
    Carteira.objects.get_or_create(usuario=usuario)
    return usuario


@transaction.atomic
def mover_moeda(usuario, moeda, valor, motivo):
    """Soma (ou subtrai) moedas com a carteira travada, para não haver gasto duplo."""
    if not valor:
        return
    Carteira.objects.get_or_create(usuario=usuario)
    carteira = Carteira.objects.select_for_update().get(usuario=usuario)
    novo = getattr(carteira, moeda) + valor
    if novo < 0:
        raise SaldoInsuficiente(f"Você não tem {moeda} suficiente.")
    setattr(carteira, moeda, novo)
    carteira.save(update_fields=[moeda])
    Transacao.objects.create(usuario=usuario, moeda=moeda, valor=valor, motivo=motivo)
