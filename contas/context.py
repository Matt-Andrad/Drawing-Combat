from .models import Carteira


def carteira(request):
    """Deixa o saldo de moedas disponível em todas as telas."""
    if request.user.is_authenticated:
        return {"carteira": Carteira.objects.filter(usuario=request.user).first()}
    return {}
