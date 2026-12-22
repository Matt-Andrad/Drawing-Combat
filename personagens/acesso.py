from django.shortcuts import get_object_or_404

from .models import Personagem


def personagem_do_jogador(request, pk):
    """Só devolve personagens da conta logada; qualquer outro id dá 404."""
    return get_object_or_404(
        Personagem.objects.select_related("raca", "classe__categoria_vantagem", "sprite", "usuario"),
        pk=pk,
        usuario=request.user,
    )
