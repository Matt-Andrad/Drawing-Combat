import logging

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import services
from .forms import CadastroForm, CodigoForm, EntrarForm
from .models import Usuario

log = logging.getLogger(__name__)


def _excedeu(chave, maximo, segundos=600):
    """Limite simples de tentativas, guardado em cache."""
    cache.add(chave, 0, segundos)
    try:
        return cache.incr(chave) > maximo
    except ValueError:
        return False


def _ip(request):
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return encaminhado.split(",")[-1].strip() or request.META.get("REMOTE_ADDR", "")


def inicio(request):
    return redirect("personagens" if request.user.is_authenticated else "entrar")


def _mandar(request, funcao, arg):
    try:
        funcao(arg)
    except Exception:
        log.exception("Falha ao enviar e-mail")
        messages.error(request, "Não conseguimos enviar o e-mail agora. Tente de novo em instantes.")


def cadastro(request):
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if _excedeu(f"cadastro:{_ip(request)}", 10):
            messages.error(request, "Muitos cadastros seguidos. Espere alguns minutos.")
            return redirect("cadastro")
        email = form.cleaned_data["email"]
        # A senha fica na sessão de quem digitou: só vale depois de informar o código.
        request.session["pendente_email"] = email
        request.session["pendente_senha"] = make_password(form.cleaned_data["senha"])
        usuario = Usuario.objects.filter(email=email).first()
        if usuario and usuario.email_verificado_em:
            _mandar(request, services.avisar_conta_existente, email)
        else:
            usuario = usuario or Usuario.objects.create_user(email=email)
            _mandar(request, services.enviar_codigo, usuario)
        return redirect("verificar")
    return render(request, "contas/cadastro.html", {"form": form})


def verificar(request):
    email = request.session.get("pendente_email")
    if not email:
        return redirect("cadastro")
    usuario = Usuario.objects.filter(email=email, email_verificado_em__isnull=True).first()
    form = CodigoForm(request.POST or None)
    if request.method == "POST":
        if "reenviar" in request.POST:
            if usuario:
                _mandar(request, services.enviar_codigo, usuario)
            messages.info(request, "Se passou 1 minuto desde o último, enviamos um código novo.")
            return redirect("verificar")
        if form.is_valid():
            if usuario:
                ok, erro = services.verificar_codigo(usuario, form.cleaned_data["codigo"])
            else:
                ok, erro = False, "Código incorreto. Confira o e-mail e tente de novo."
            if ok:
                usuario = services.ativar_conta(usuario, request.session["pendente_senha"])
                login(request, usuario)
                request.session.pop("pendente_email", None)
                request.session.pop("pendente_senha", None)
                messages.success(request, "Conta confirmada. Agora crie seu personagem.")
                return redirect("personagem_novo")
            form.add_error("codigo", erro)
    return render(request, "contas/verificar.html", {"form": form, "email": email})


def entrar(request):
    form = EntrarForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        if _excedeu(f"entrar:{_ip(request)}:{email}", 8):
            form.add_error(None, "Muitas tentativas. Espere 10 minutos.")
        else:
            usuario = authenticate(request, email=email, password=form.cleaned_data["senha"])
            if usuario and usuario.email_verificado_em:
                login(request, usuario)
                return redirect("personagens")
            form.add_error(
                None,
                "E-mail ou senha incorretos. Se ainda não confirmou o cadastro, faça o cadastro de novo.",
            )
    return render(request, "contas/entrar.html", {"form": form})


@require_POST
def sair(request):
    logout(request)
    return redirect("entrar")
