import base64
import io
import json
import random
from collections import Counter

from django.urls import reverse
from PIL import Image

from contas.models import Carteira
from contas.services import SaldoInsuficiente
from contas.testes_util import JogoTestCase
from itens import services
from itens.models import Equipamento, Raridade, Titulo
from itens.services import RegraViolada, equipados


def png_url(cor=(0, 0, 0, 255), tamanho=(64, 64), vazio=False):
    imagem = Image.new("RGBA", tamanho, (0, 0, 0, 0))
    if not vazio:
        for x in range(10, 30):
            imagem.putpixel((x, x), cor)
    buf = io.BytesIO()
    imagem.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


TRACOS = json.dumps({"version": "6.0", "objects": [{"type": "Path", "path": [["M", 1, 1], ["L", 5, 5]]}]})


class RoletaTests(JogoTestCase):
    def setUp(self):
        super().setUp()
        self.usuario = self.novo_jogador(ouro=25)
        self.personagem = self.novo_personagem(self.usuario)

    def test_giro_custa_10_de_ouro_e_entrega_uma_arma_na_mochila(self):
        antes = Equipamento.objects.filter(personagem_dono=self.personagem).count()
        arma = services.girar_roleta(self.personagem, random.Random(1))
        self.assertEqual(Carteira.objects.get(usuario=self.usuario).ouro, 15)
        self.assertEqual(Equipamento.objects.filter(personagem_dono=self.personagem).count(), antes + 1)
        self.assertEqual(arma.personagem_dono, self.personagem)
        self.assertIsNone(arma.arte)
        self.assertFalse(self.personagem.equipados.filter(equipamento=arma).exists())  # vai guardada

    def test_sem_ouro_nao_gira_e_nada_muda(self):
        Carteira.objects.filter(usuario=self.usuario).update(ouro=9)
        antes = Equipamento.objects.count()
        with self.assertRaises(SaldoInsuficiente):
            services.girar_roleta(self.personagem, random.Random(1))
        self.assertEqual(Equipamento.objects.count(), antes)
        self.assertEqual(Carteira.objects.get(usuario=self.usuario).ouro, 9)

    def test_chances_de_raridade_seguem_60_27_10_3(self):
        rng = random.Random(7)
        contagem = Counter(services.sortear_raridade(rng).chave for _ in range(20000))
        for chave, esperado in {"comum": 60, "raro": 27, "epico": 10, "lendario": 3}.items():
            self.assertAlmostEqual(contagem[chave] / 200, esperado, delta=1.2, msg=chave)

    def test_quantidade_de_titulos_por_raridade(self):
        rng = random.Random(3)
        for chave, qtd in {"comum": 0, "raro": 1, "epico": 2, "lendario": 3}.items():
            raridade = Raridade.objects.get(chave=chave)
            for _ in range(30):
                titulos = services.sortear_titulos(raridade, rng)
                self.assertEqual(len(titulos), qtd, chave)
                self.assertEqual(len({t.pk for t in titulos}), qtd)  # sem repetir

    def test_titulo_principal_tem_a_raridade_da_arma(self):
        rng = random.Random(5)
        for chave in ("raro", "epico", "lendario"):
            raridade = Raridade.objects.get(chave=chave)
            for _ in range(20):
                principal = services.sortear_titulos(raridade, rng)[0]
                self.assertEqual(principal.raridade_minima.chave, chave)


class EquiparTests(JogoTestCase):
    def setUp(self):
        super().setUp()
        self.usuario = self.novo_jogador(ouro=100)
        self.personagem = self.novo_personagem(self.usuario)  # espada de 1 mão equipada

    def _uma_mao(self):
        from itens.models import ItemModelo

        modelo = ItemModelo.objects.filter(maos=1).exclude(chave="espada").first()
        return services.criar_equipamento(self.personagem, modelo, Raridade.objects.get(chave="comum"))

    def test_duas_armas_de_uma_mao_cabem(self):
        services.equipar(self.personagem, self._uma_mao())
        self.assertEqual(len(equipados(self.personagem)), 2)

    def test_arma_de_duas_maos_solta_as_mais_antigas(self):
        from itens.models import ItemModelo

        duas = ItemModelo.objects.filter(maos=2).first()
        grande = services.criar_equipamento(self.personagem, duas, Raridade.objects.get(chave="comum"))
        soltos = services.equipar(self.personagem, grande)
        self.assertEqual([e.pk for e in equipados(self.personagem)], [grande.pk])
        self.assertEqual(len(soltos), 1)
        self.assertTrue(Equipamento.objects.filter(pk=soltos[0].pk).exists())  # voltou para a mochila

    def test_nao_equipa_item_de_outro_personagem(self):
        outro = self.novo_personagem(self.novo_jogador("o@example.com"), nome="Outro")
        item = equipados(outro)[0]
        with self.assertRaises(RegraViolada):
            services.equipar(self.personagem, item)

    def test_no_maximo_4_habilidades_ativas(self):
        import uuid

        with self.assertRaisesMessage(RegraViolada, "no máximo 4"):
            services.escolher_habilidades(self.personagem, [str(uuid.uuid4()) for _ in range(5)])

    def test_so_escolhe_habilidade_que_o_equipamento_oferece(self):
        import uuid

        with self.assertRaisesMessage(RegraViolada, "não está disponível"):
            services.escolher_habilidades(self.personagem, [str(uuid.uuid4())])
        ativas = [
            str(i["habilidade"].pk)
            for i in services.habilidades_disponiveis(self.personagem)
            if i["habilidade"].tipo != "passiva"
        ]
        services.escolher_habilidades(self.personagem, ativas[:1])
        self.assertEqual(self.personagem.escolhidas.count(), 1)


class DesenhoTests(JogoTestCase):
    def setUp(self):
        super().setUp()
        self.usuario = self.novo_jogador()
        self.personagem = self.novo_personagem(self.usuario)
        self.arma = equipados(self.personagem)[0]

    def test_desenho_valido_e_guardado_e_substitui_o_anterior(self):
        arte1 = services.salvar_desenho(self.usuario, self.arma, png_url(), TRACOS)
        self.arma.refresh_from_db()
        self.assertEqual(self.arma.arte_id, arte1.pk)
        arte2 = services.salvar_desenho(self.usuario, self.arma, png_url((255, 0, 0, 255)), TRACOS)
        self.arma.refresh_from_db()
        self.assertEqual(self.arma.arte_id, arte2.pk)
        self.assertEqual(type(arte1).objects.count(), 1)

    def test_recusa_folha_em_branco(self):
        with self.assertRaisesMessage(RegraViolada, "branco"):
            services.validar_desenho(png_url(vazio=True), TRACOS)

    def test_recusa_o_que_nao_e_png(self):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "JPEG")
        jpg = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        for lixo in ("data:text/html;base64,PGI+", "data:image/png;base64,@@@", jpg, "oi"):
            with self.assertRaises(RegraViolada, msg=lixo[:20]):
                services.validar_desenho(lixo, TRACOS)

    def test_recusa_imagem_gigante(self):
        with self.assertRaises(RegraViolada):
            services.validar_desenho(png_url(tamanho=(2000, 2000)), TRACOS)

    def test_json_so_aceita_tracos(self):
        externo = json.dumps({"objects": [{"type": "Image", "src": "http://exemplo.com/x.png"}]})
        with self.assertRaises(RegraViolada):
            services.validar_desenho(png_url(), externo)
        for ruim in ("não é json", "[]", json.dumps({"x": 1})):
            with self.assertRaises(RegraViolada, msg=ruim):
                services.validar_desenho(png_url(), ruim)

    def test_json_guardado_so_tem_os_campos_conhecidos(self):
        _, guardado = services.validar_desenho(png_url(), json.dumps({"objects": [{"type": "Path"}], "extra": "<script>"}))
        self.assertEqual(set(json.loads(guardado)), {"version", "objects"})

    def test_pela_tela_salvar_e_so_do_dono(self):
        self.entrar(self.usuario)
        url = reverse("desenho_salvar", args=[self.personagem.pk, self.arma.pk])
        resposta = self.client.post(url, {"png": png_url(), "json": TRACOS})
        self.assertEqual(resposta.json()["ok"], True)
        resposta = self.client.post(url, {"png": png_url(vazio=True), "json": TRACOS})
        self.assertEqual(resposta.status_code, 400)
        intruso = self.novo_jogador("i@example.com")
        self.entrar(intruso)
        resposta = self.client.post(url, {"png": png_url(), "json": TRACOS})
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(self.client.get(reverse("desenho_json", args=[self.personagem.pk, self.arma.pk])).status_code, 404)

    def test_desenho_nao_muda_atributos_da_arma(self):
        from personagens.services import totais

        antes = totais(self.personagem)
        services.salvar_desenho(self.usuario, self.arma, png_url(), TRACOS)
        self.assertEqual(totais(self.personagem), antes)
