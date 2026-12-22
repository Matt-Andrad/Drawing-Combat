"""Dá moedas a uma conta para testes: python manage.py dar_moedas email --ouro 50 --prata 100"""

from django.core.management.base import BaseCommand, CommandError

from contas.models import Usuario
from contas.services import mover_moeda


class Command(BaseCommand):
    help = "Soma moedas à carteira de uma conta (uso em testes)."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--prata", type=int, default=0)
        parser.add_argument("--ouro", type=int, default=0)

    def handle(self, *args, **o):
        try:
            usuario = Usuario.objects.get(email=o["email"].strip().lower())
        except Usuario.DoesNotExist:
            raise CommandError("Não existe conta com esse e-mail.") from None
        mover_moeda(usuario, "prata", o["prata"], "Moedas de teste")
        mover_moeda(usuario, "ouro", o["ouro"], "Moedas de teste")
        self.stdout.write(self.style.SUCCESS(f"{usuario.email}: +{o['prata']} prata, +{o['ouro']} ouro"))
