"""Apoio para os testes: dados do jogo já semeados e atalhos para criar jogadores."""

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings

from contas import services
from contas.models import Carteira, Usuario
from personagens.models import Classe, Sprite
from personagens.services import criar_personagem

SENHA = "caderno-de-desenhos-42"


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
    SUPABASE_URL="",
    SUPABASE_SERVICE_KEY="",
)
class JogoTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("popular_jogo", verbosity=0)

    def setUp(self):
        cache.clear()

    def novo_jogador(self, email="jogador@example.com", prata=0, ouro=0):
        usuario = Usuario.objects.create_user(email=email, password=SENHA)
        services.ativar_conta(usuario, usuario.password)
        usuario.refresh_from_db()
        Carteira.objects.filter(usuario=usuario).update(prata=prata, ouro=ouro)
        return usuario

    def novo_personagem(self, usuario, classe="guerreiro", raca="humano", nome="Teste"):
        sprite = Sprite.objects.filter(raca__chave=raca).first()
        return criar_personagem(usuario, nome, sprite, Classe.objects.get(chave=classe))

    def entrar(self, usuario):
        self.client.force_login(usuario)
