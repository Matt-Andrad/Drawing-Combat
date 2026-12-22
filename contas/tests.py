from datetime import timedelta

from django.core import mail
from django.test import TestCase
from django.utils import timezone

from contas import services
from contas.models import CodigoVerificacao, Usuario
from contas.testes_util import SENHA
from django.core.cache import cache


def _codigo_do_email():
    return mail.outbox[-1].body.split("Seu código é ")[1][:6]


class CodigoPorEmailTests(TestCase):
    def setUp(self):
        cache.clear()
        self.usuario = Usuario.objects.create_user(email="novo@example.com")

    def test_codigo_vale_10_minutos_e_fica_guardado_so_como_hash(self):
        services.enviar_codigo(self.usuario)
        codigo = _codigo_do_email()
        registro = CodigoVerificacao.objects.get()
        self.assertNotIn(codigo, registro.codigo_hash)
        self.assertAlmostEqual(
            (registro.expira_em - registro.criado_em).total_seconds(), 600, delta=5
        )
        ok, _ = services.verificar_codigo(self.usuario, codigo)
        self.assertTrue(ok)

    def test_codigo_vencido_e_recusado(self):
        services.enviar_codigo(self.usuario)
        codigo = _codigo_do_email()
        CodigoVerificacao.objects.update(expira_em=timezone.now() - timedelta(seconds=1))
        ok, erro = services.verificar_codigo(self.usuario, codigo)
        self.assertFalse(ok)
        self.assertIn("expirou", erro)

    def test_codigo_nao_pode_ser_usado_duas_vezes(self):
        services.enviar_codigo(self.usuario)
        codigo = _codigo_do_email()
        self.assertTrue(services.verificar_codigo(self.usuario, codigo)[0])
        self.assertFalse(services.verificar_codigo(self.usuario, codigo)[0])

    def test_depois_de_5_erros_nem_o_codigo_certo_vale(self):
        services.enviar_codigo(self.usuario)
        codigo = _codigo_do_email()
        errado = "000000" if codigo != "000000" else "111111"
        for _ in range(5):
            self.assertFalse(services.verificar_codigo(self.usuario, errado)[0])
        ok, erro = services.verificar_codigo(self.usuario, codigo)
        self.assertFalse(ok)
        self.assertIn("tentativas", erro)

    def test_reenvio_so_depois_de_1_minuto_e_invalida_o_anterior(self):
        self.assertTrue(services.enviar_codigo(self.usuario))
        primeiro = _codigo_do_email()
        self.assertFalse(services.enviar_codigo(self.usuario))  # cedo demais
        self.assertEqual(len(mail.outbox), 1)
        CodigoVerificacao.objects.update(criado_em=timezone.now() - timedelta(seconds=61))
        self.assertTrue(services.enviar_codigo(self.usuario))
        segundo = _codigo_do_email()
        if primeiro != segundo:
            self.assertFalse(services.verificar_codigo(self.usuario, primeiro)[0])
        self.assertTrue(services.verificar_codigo(self.usuario, segundo)[0])


class CadastroTests(TestCase):
    def setUp(self):
        cache.clear()

    def _cadastrar(self, email="ana@example.com", senha=SENHA):
        return self.client.post(
            "/cadastro/", {"email": email, "senha": senha, "confirmar": senha}
        )

    def test_fluxo_completo_cadastro_codigo_login(self):
        resposta = self._cadastrar()
        self.assertRedirects(resposta, "/verificar/")
        usuario = Usuario.objects.get(email="ana@example.com")
        self.assertIsNone(usuario.email_verificado_em)
        self.assertFalse(usuario.has_usable_password())  # senha só vale depois do código
        resposta = self.client.post("/verificar/", {"codigo": _codigo_do_email()})
        self.assertRedirects(resposta, "/personagens/novo/")
        usuario.refresh_from_db()
        self.assertIsNotNone(usuario.email_verificado_em)
        self.assertTrue(usuario.check_password(SENHA))
        self.assertEqual((usuario.carteira.prata, usuario.carteira.ouro), (0, 0))

    def test_conta_sem_codigo_nao_consegue_entrar(self):
        self._cadastrar()
        self.client.logout()
        resposta = self.client.post("/entrar/", {"email": "ana@example.com", "senha": SENHA})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "incorretos")

    def test_senha_curta_ou_diferente_e_recusada(self):
        resposta = self.client.post(
            "/cadastro/", {"email": "a@example.com", "senha": "123", "confirmar": "123"}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(email="a@example.com").exists())
        resposta = self.client.post(
            "/cadastro/", {"email": "a@example.com", "senha": SENHA, "confirmar": SENHA + "x"}
        )
        self.assertContains(resposta, "não são iguais")

    def test_email_ja_cadastrado_recebe_aviso_sem_revelar_na_tela(self):
        self._cadastrar()
        self.client.post("/verificar/", {"codigo": _codigo_do_email()})
        mail.outbox.clear()
        outro = self.client_class()
        resposta = outro.post(
            "/cadastro/", {"email": "ana@example.com", "senha": "outra-senha-9988", "confirmar": "outra-senha-9988"}
        )
        self.assertRedirects(resposta, "/verificar/")  # mesma resposta de um cadastro novo
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("já tem conta", mail.outbox[0].subject)
        usuario = Usuario.objects.get(email="ana@example.com")
        self.assertTrue(usuario.check_password(SENHA))  # senha antiga intacta

    def test_limite_de_tentativas_de_login(self):
        Usuario.objects.create_user(email="b@example.com", password=SENHA)
        for _ in range(8):
            self.client.post("/entrar/", {"email": "b@example.com", "senha": "errada-errada"})
        resposta = self.client.post("/entrar/", {"email": "b@example.com", "senha": SENHA})
        self.assertContains(resposta, "Muitas tentativas")
