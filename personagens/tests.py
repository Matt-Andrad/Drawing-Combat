from django.urls import reverse

from contas.testes_util import JogoTestCase
from itens.services import RegraViolada, equipados
from personagens.models import Classe, Personagem, Sprite
from personagens.services import criar_personagem, distribuir_ponto, excluir_personagem, ficha, ganhar_xp, totais


class CriacaoTests(JogoTestCase):
    def test_limite_de_3_personagens_por_conta(self):
        usuario = self.novo_jogador()
        for i in range(3):
            self.novo_personagem(usuario, nome=f"P{i}")
        with self.assertRaises(RegraViolada):
            self.novo_personagem(usuario, nome="P4")
        self.assertEqual(usuario.personagens.count(), 3)

    def test_excluir_libera_o_espaco(self):
        usuario = self.novo_jogador()
        personagens = [self.novo_personagem(usuario, nome=f"P{i}") for i in range(3)]
        excluir_personagem(personagens[1])
        novo = self.novo_personagem(usuario, nome="Outro")
        self.assertEqual(novo.slot, 2)

    def test_cada_classe_ganha_sua_arma_comum_ja_equipada(self):
        esperado = {
            "guerreiro": "espada",
            "mago": "cajado",
            "berserker": "machado",
            "clerigo": "grimorio",
            "atirador": "arco",
        }
        usuario = self.novo_jogador()
        for classe, arma in esperado.items():
            usuario.personagens.all().delete()
            personagem = self.novo_personagem(usuario, classe=classe)
            itens = equipados(personagem)
            self.assertEqual([i.item_modelo.chave for i in itens], [arma])
            self.assertEqual(itens[0].raridade.chave, "comum")

    def test_raca_vem_do_sprite_e_altera_atributos(self):
        usuario = self.novo_jogador()
        elfo = self.novo_personagem(usuario, raca="elfo", nome="E")
        humano = self.novo_personagem(usuario, raca="humano", nome="H")
        self.assertEqual(elfo.raca.chave, "elfo")
        e, h = totais(elfo), totais(humano)
        self.assertGreater(e["ataque_magico"], h["ataque_magico"])  # elfo: + atq mágico
        self.assertLess(e["ataque_fisico"], h["ataque_fisico"])  # elfo: − atq físico
        self.assertGreater(h["vida"], e["vida"])  # humano: + vida

    def test_ficha_mostra_de_onde_vem_cada_parte(self):
        personagem = self.novo_personagem(self.novo_jogador(), raca="elfo")
        linha = next(l for l in ficha(personagem) if l["chave"] == "ataque_fisico")
        self.assertLess(linha["raca"], 0)  # elfo: − ataque físico
        self.assertGreater(linha["itens"], 0)  # espada leve: + ataque físico
        self.assertEqual(linha["total"], linha["base"] + linha["raca"] + linha["itens"])


class ExperienciaTests(JogoTestCase):
    def setUp(self):
        super().setUp()
        self.personagem = self.novo_personagem(self.novo_jogador())

    def test_xp_para_o_proximo_nivel_e_nivel_vezes_100(self):
        self.assertEqual(self.personagem.xp_necessario, 100)
        ganhar_xp(self.personagem, 100)
        self.assertEqual(self.personagem.nivel, 2)
        self.assertEqual(self.personagem.xp_necessario, 200)

    def test_subir_de_nivel_da_3_pontos_e_sobra_xp(self):
        subiu = ganhar_xp(self.personagem, 130)
        self.assertEqual((subiu, self.personagem.nivel, self.personagem.xp_atual), (1, 2, 30))
        self.assertEqual(self.personagem.pontos_livres, 3)

    def test_pode_subir_varios_niveis_de_uma_vez(self):
        subiu = ganhar_xp(self.personagem, 350)  # 100 + 200 + sobra 50
        self.assertEqual((subiu, self.personagem.nivel, self.personagem.xp_atual), (2, 3, 50))
        self.assertEqual(self.personagem.pontos_livres, 6)

    def test_distribuir_ponto_aumenta_o_atributo_e_gasta_o_ponto(self):
        ganhar_xp(self.personagem, 100)
        antes = totais(self.personagem)["vida"]
        distribuir_ponto(self.personagem, "vida")
        self.assertGreater(totais(self.personagem)["vida"], antes)
        self.assertEqual(Personagem.objects.get(pk=self.personagem.pk).pontos_livres, 2)

    def test_sem_pontos_nao_distribui(self):
        with self.assertRaises(RegraViolada):
            distribuir_ponto(self.personagem, "vida")


class AcessoTests(JogoTestCase):
    def test_so_o_dono_ve_o_personagem(self):
        dono, intruso = self.novo_jogador("a@example.com"), self.novo_jogador("b@example.com")
        personagem = self.novo_personagem(dono)
        self.entrar(intruso)
        for nome in ("ficha", "mochila", "roleta", "dungeon", "curandeira", "personagem_excluir"):
            resposta = self.client.get(reverse(nome, args=[personagem.pk]))
            self.assertEqual(resposta.status_code, 404, nome)
        resposta = self.client.post(reverse("ponto", args=[personagem.pk]), {"atributo": "vida"})
        self.assertEqual(resposta.status_code, 404)

    def test_sem_login_vai_para_a_entrada(self):
        personagem = self.novo_personagem(self.novo_jogador())
        resposta = self.client.get(reverse("ficha", args=[personagem.pk]))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/entrar/", resposta["Location"])

    def test_criacao_pela_tela_exige_classe_coerente_e_respeita_o_limite(self):
        usuario = self.novo_jogador()
        self.entrar(usuario)
        sprite = Sprite.objects.filter(raca__chave="anao", genero="f").first()
        classe = Classe.objects.get(chave="mago")
        dados = {"nome": "Brunhilda", "raca": sprite.raca_id, "genero": "f", "sprite": sprite.pk, "classe": classe.pk}
        resposta = self.client.post(reverse("personagem_novo"), dados)
        self.assertEqual(resposta.status_code, 302)
        personagem = usuario.personagens.get()
        self.assertEqual((personagem.raca.chave, personagem.classe.chave), ("anao", "mago"))
        # sprite de outra raça com a raça escolhida = recusado
        outro = Sprite.objects.filter(raca__chave="orc").first()
        resposta = self.client.post(reverse("personagem_novo"), {**dados, "sprite": outro.pk, "nome": "X"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(usuario.personagens.count(), 1)
