import random

from django.test import SimpleTestCase
from django.urls import reverse

from combate import motor, services
from combate.models import Combate, DungeonAndar, Expedicao, Inimigo
from contas.models import Carteira
from contas.testes_util import JogoTestCase
from itens import services as itens
from itens.models import Consumivel, InventarioConsumivel, ItemModelo, Raridade
from itens.services import RegraViolada, equipados
from personagens.models import Personagem


class RngFixo:
    """Sorteio previsível: nada de variação de dano e o crítico só quando pedimos."""

    def __init__(self, aleatorio=0.99):
        self.aleatorio = aleatorio

    def random(self):
        return self.aleatorio

    def uniform(self, a, b):
        return 1.0

    def choice(self, itens_):
        return list(itens_)[0]

    def sample(self, itens_, k):
        return list(itens_)[:k]


def lutador(nome="L", **extra):
    base = dict(
        nome=nome, vida=100, vida_max=100, mana=20, mana_max=20,
        ataque_fisico=20, ataque_magico=20, defesa_fisica=10, defesa_magica=10, velocidade=10,
    )
    base.update(extra)
    return motor.Lutador(**base)


def golpe(**extra):
    base = dict(chave="g", nome="Golpe", tipo="ataque", poder=100, dano="fisico")
    base.update(extra)
    return motor.Golpe(**base)


class MotorDanoTests(SimpleTestCase):
    def dano(self, **kw):
        ataque, defesa = kw.pop("ataque", 20), kw.pop("defesa", 10)
        return motor.calcular_dano(ataque, defesa, kw.pop("poder", 100), kw.pop("bonus", 0), RngFixo(kw.pop("sorte", 0.99)), 0.15)

    def test_formula_basica_ataque_menos_metade_da_defesa(self):
        self.assertEqual(self.dano(), (15, False))  # 20 − 10×0,5

    def test_poder_do_golpe_multiplica_o_ataque(self):
        self.assertEqual(self.dano(poder=150)[0], 25)  # 30 − 5

    def test_vantagem_de_classe_soma_20_por_cento(self):
        self.assertEqual(self.dano(bonus=20)[0], 19)  # 24 − 5

    def test_critico_multiplica_por_1_5(self):
        self.assertEqual(self.dano(ataque=20, defesa=20, sorte=0.0), (15, True))  # (20−10)×1,5

    def test_dano_nunca_e_menor_que_1(self):
        self.assertEqual(self.dano(ataque=1, defesa=500)[0], 1)

    def test_fisico_olha_defesa_fisica_e_magico_olha_defesa_magica(self):
        alvo = lutador(defesa_fisica=100, defesa_magica=0)
        a = lutador(ataque_fisico=20, ataque_magico=20)
        log = []
        motor._atacar(a, alvo, golpe(dano="fisico"), RngFixo(), 0.0, log)
        fisico = 100 - alvo.vida
        alvo.vida = 100
        motor._atacar(a, alvo, golpe(dano="magico"), RngFixo(), 0.0, log)
        magico = 100 - alvo.vida
        self.assertEqual((fisico, magico), (1, 20))


class MotorEfeitosTests(SimpleTestCase):
    def turno(self, jogador, inimigo, acao, sorte=0.99, **kw):
        return motor.resolver_turno(jogador, inimigo, acao, RngFixo(sorte), kw.pop("critico", 0.0), "dano")

    def test_o_mais_rapido_age_primeiro(self):
        jogador, inimigo = lutador("J", velocidade=5), lutador("I", velocidade=9)
        relato = self.turno(jogador, inimigo, golpe())
        self.assertTrue(relato[0].startswith("I "))

    def test_prioridade_vence_a_velocidade(self):
        jogador, inimigo = lutador("J", velocidade=5, prioridade=1), lutador("I", velocidade=99)
        relato = self.turno(jogador, inimigo, golpe())
        self.assertTrue(relato[0].startswith("J "))

    def test_quem_morre_nao_ataca_depois(self):
        jogador, inimigo = lutador("J", velocidade=20), lutador("I", vida=1, vida_max=1)
        relato = self.turno(jogador, inimigo, golpe())
        self.assertEqual(len(relato), 1)
        self.assertEqual(jogador.vida, 100)

    def test_queimando_so_pega_no_critico_e_queima_4_por_3_turnos(self):
        sem = lutador("A"), lutador("B")
        motor._atacar(sem[0], sem[1], golpe(efeito="queimando"), RngFixo(), 0.0, [])
        self.assertNotIn("queimando", sem[1].efeitos)
        alvo = lutador("B")
        motor._atacar(lutador("A"), alvo, golpe(efeito="queimando"), RngFixo(0.0), 1.0, [])
        self.assertEqual(alvo.efeitos["queimando"], {"turnos": 3, "valor": 4})
        vida = alvo.vida
        for _ in range(3):
            motor._fim_do_turno(alvo, [])
        self.assertEqual(alvo.vida, vida - 12)
        self.assertNotIn("queimando", alvo.efeitos)

    def test_radioativo_nao_precisa_de_critico(self):
        alvo = lutador("B")
        motor._atacar(lutador("A"), alvo, golpe(efeito="radioativo"), RngFixo(), 0.0, [])
        self.assertEqual(alvo.efeitos["radioativo"], {"turnos": 4, "valor": 6})

    def test_titulo_a_melhor_dobra_o_efeito(self):
        alvo = lutador("B")
        motor._atacar(lutador("A"), alvo, golpe(efeito="radioativo", potencia=2), RngFixo(), 0.0, [])
        self.assertEqual(alvo.efeitos["radioativo"]["valor"], 12)

    def test_congelado_perde_o_turno_em_50_por_cento(self):
        jogador = lutador("J", velocidade=20, efeitos={"congelado": {"turnos": 2, "valor": 0}})
        inimigo = lutador("I")
        perdeu = motor.resolver_turno(jogador, inimigo, golpe(), RngFixo(0.0), 0.0)
        self.assertIn("perdeu o turno", perdeu[0])
        jogador = lutador("J", velocidade=20, efeitos={"congelado": {"turnos": 2, "valor": 0}})
        age = motor.resolver_turno(jogador, lutador("I"), golpe(), RngFixo(0.9), 0.0)
        self.assertIn("usou Golpe", age[0])

    def test_golpe_triplo_bate_3_vezes(self):
        alvo = lutador("B")
        log = []
        motor._atacar(lutador("A"), alvo, golpe(efeito="triplo", poder=50), RngFixo(), 0.0, log)
        self.assertEqual(len([l for l in log if "dano em" in l]), 3)

    def test_cura_nunca_passa_da_vida_maxima(self):
        ator = lutador("A", vida=95)
        motor.usar_golpe(ator, lutador("B"), golpe(tipo="cura", poder=100), RngFixo(), 0.0, [])
        self.assertEqual(ator.vida, 100)

    def test_milagre_cura_metade_ou_ataca_conforme_o_modo(self):
        ator, alvo = lutador("A", vida=10), lutador("B")
        motor.usar_golpe(ator, alvo, golpe(tipo="milagre", poder=120), RngFixo(), 0.0, [], modo="cura")
        self.assertEqual(ator.vida, 60)
        motor.usar_golpe(ator, alvo, golpe(tipo="milagre", poder=120), RngFixo(), 0.0, [], modo="dano")
        self.assertLess(alvo.vida, 100)

    def test_roubo_de_vida_cura_parte_do_dano(self):
        ator, alvo = lutador("A", vida=50, roubo_vida=25), lutador("B", defesa_fisica=0)
        motor._atacar(ator, alvo, golpe(), RngFixo(), 0.0, [])
        self.assertEqual(ator.vida, 50 + round((100 - alvo.vida) * 0.25))

    def test_consumivel_de_vida_e_de_mana(self):
        ator = lutador("A", vida=10, mana=0)
        motor.usar_consumivel(ator, {"tipo": "vida", "valor": 30, "nome": "Poção"}, [])
        motor.usar_consumivel(ator, {"tipo": "mana", "valor": 50, "nome": "Poção"}, [])
        self.assertEqual((ator.vida, ator.mana), (40, 20))

    def test_chefe_as_vezes_usa_golpe_poderoso(self):
        chefe = lutador("Chefe", chefe=True)
        self.assertEqual(motor.golpe_do_inimigo(chefe, RngFixo(0.1)).poder, 140)
        self.assertEqual(motor.golpe_do_inimigo(chefe, RngFixo(0.9)).poder, 100)
        self.assertEqual(motor.golpe_do_inimigo(lutador("Comum"), RngFixo(0.1)).poder, 100)


class DungeonBase(JogoTestCase):
    def setUp(self):
        super().setUp()
        self.usuario = self.novo_jogador(prata=100)
        self.personagem = self.novo_personagem(self.usuario)

    def combate(self):
        return Combate.objects.filter(expedicao__personagem=self.personagem).latest("criado_em")

    def preparar(self, **mudancas):
        """Ajusta a luta atual para o teste ficar previsível."""
        combate = self.combate()
        for lado, campos in mudancas.items():
            combate.estado[lado].update(campos)
        combate.save()
        return combate

    def carteira(self):
        return Carteira.objects.get(usuario=self.usuario)


class ExpedicaoTests(DungeonBase):
    def test_entrar_cria_expedicao_no_andar_1_com_vida_cheia(self):
        expedicao = services.iniciar(self.personagem, random.Random(1))
        self.assertEqual((expedicao.andar_atual, expedicao.status), (1, "em_combate"))
        self.assertEqual(self.combate().inimigo.andar_id, 1)
        self.assertEqual(expedicao.vida_atual, services.montar_jogador(self.personagem).vida_max)

    def test_nao_entra_duas_vezes(self):
        services.iniciar(self.personagem)
        with self.assertRaises(RegraViolada):
            services.iniciar(self.personagem)
        self.assertEqual(Expedicao.objects.count(), 1)

    def test_nao_troca_equipamento_dentro_da_dungeon(self):
        services.iniciar(self.personagem)
        with self.assertRaises(RegraViolada):
            itens.desequipar(self.personagem, equipados(self.personagem)[0])

    def test_clique_duplo_nao_conta_dois_turnos(self):
        services.iniciar(self.personagem, random.Random(1))
        services.agir(self.personagem, 1, services.ATACAR, rng=random.Random(2))
        estado = self.combate().estado
        services.agir(self.personagem, 1, services.ATACAR, rng=random.Random(3))  # turno velho
        self.assertEqual(self.combate().estado, estado)
        self.assertEqual(estado["turno"], 2)

    def test_so_usa_habilidade_equipada_e_com_mana(self):
        services.iniciar(self.personagem)
        with self.assertRaises(RegraViolada):
            services.agir(self.personagem, 1, "habilidade-que-nao-existe")
        self.assertEqual(self.combate().estado["turno"], 1)

    def test_vida_e_mana_passam_de_uma_luta_para_a_outra(self):
        services.iniciar(self.personagem, random.Random(1))
        self.preparar(inimigo={"vida": 1})
        services.agir(self.personagem, 1, services.ATACAR, rng=random.Random(2))
        expedicao = Expedicao.objects.get()
        vida = expedicao.vida_atual
        services.avancar(self.personagem, random.Random(3))
        self.assertEqual(self.combate().estado["jogador"]["vida"], vida)

    def test_consumivel_gasta_uma_unidade_e_cura(self):
        services.iniciar(self.personagem, random.Random(1))
        pocao = Consumivel.objects.get(chave="pocao_vida")
        InventarioConsumivel.objects.create(personagem=self.personagem, consumivel=pocao, quantidade=2)
        self.preparar(jogador={"vida": 10}, inimigo={"ataque_fisico": 1, "ataque_magico": 1, "velocidade": 1})
        services.agir(self.personagem, 1, "item:pocao_vida", rng=RngFixo())
        self.assertEqual(InventarioConsumivel.objects.get(personagem=self.personagem).quantidade, 1)
        self.assertGreater(self.combate().estado["jogador"]["vida"], 10)
        with self.assertRaises(RegraViolada):
            InventarioConsumivel.objects.update(quantidade=0)
            services.agir(self.personagem, 2, "item:pocao_vida", rng=RngFixo())


class VitoriaTests(DungeonBase):
    def vencer_andar(self, rng=None):
        combate = self.combate()
        self.preparar(inimigo={"vida": 1})
        return services.agir(self.personagem, combate.estado["turno"], services.ATACAR, rng=rng or RngFixo())

    def test_vitoria_paga_prata_xp_e_consumiveis_do_andar(self):
        services.iniciar(self.personagem, random.Random(1))
        inimigo = self.combate().inimigo
        combate = self.vencer_andar()
        self.assertEqual(combate.resultado, "vitoria")
        self.assertEqual(self.carteira().prata, 100 + 20)
        self.assertEqual(self.carteira().ouro, 0)
        self.personagem.refresh_from_db()
        self.assertEqual(self.personagem.xp_atual, inimigo.xp_recompensa)
        self.assertEqual(sum(combate.recompensa["consumiveis"].values()), 1)
        self.assertEqual(Expedicao.objects.get().status, "entre_andares")

    def test_nivel_sobe_com_o_xp_e_da_3_pontos(self):
        services.iniciar(self.personagem, random.Random(1))
        Personagem.objects.filter(pk=self.personagem.pk).update(xp_atual=99)
        self.personagem.refresh_from_db()
        combate = self.vencer_andar()
        self.personagem.refresh_from_db()
        self.assertEqual((self.personagem.nivel, self.personagem.pontos_livres), (2, 3))
        self.assertEqual(combate.recompensa["niveis"], 1)

    def test_chefe_paga_ouro_e_encerra_a_expedicao(self):
        services.iniciar(self.personagem, random.Random(1))
        expedicao = Expedicao.objects.get()
        expedicao.andar_atual = 3
        expedicao.save()
        chefe = Inimigo.objects.filter(andar_id=3, chefe=True).first()
        combate = self.combate()
        combate.inimigo = chefe
        combate.estado["inimigo"] = services.montar_inimigo(chefe).para_dict()
        combate.estado["inimigo"]["vida"] = 1
        combate.save()
        services.agir(self.personagem, 1, services.ATACAR, rng=RngFixo())
        self.assertEqual(self.carteira().ouro, 5)
        self.assertEqual(Expedicao.objects.get().status, "concluida")
        with self.assertRaises(RegraViolada):
            services.avancar(self.personagem)

    def test_depois_de_vencer_pode_descer_ou_voltar(self):
        services.iniciar(self.personagem, random.Random(1))
        self.vencer_andar()
        services.avancar(self.personagem, random.Random(4))
        self.assertEqual(Expedicao.objects.get().andar_atual, 2)
        self.assertEqual(self.combate().inimigo.andar_id, 2)
        self.vencer_andar()
        services.voltar(self.personagem)
        self.assertEqual(Expedicao.objects.get().status, "saiu")
        self.assertIsNone(services.expedicao_ativa(self.personagem))
        with self.assertRaises(RegraViolada):
            services.avancar(self.personagem)

    def test_nao_da_para_voltar_no_meio_da_luta(self):
        services.iniciar(self.personagem)
        with self.assertRaises(RegraViolada):
            services.voltar(self.personagem)


class DerrotaTests(DungeonBase):
    def perder(self, rng):
        services.iniciar(self.personagem, random.Random(1))
        self.preparar(
            jogador={"vida": 1},
            inimigo={"ataque_fisico": 999, "ataque_magico": 999, "velocidade": 999, "vida": 9999, "vida_max": 9999},
        )
        return services.agir(self.personagem, 1, services.ATACAR, rng=rng)

    def test_derrota_tira_10_por_cento_da_prata_e_manda_para_a_curandeira(self):
        combate = self.perder(RngFixo())
        self.assertEqual(combate.resultado, "derrota")
        self.assertEqual(self.carteira().prata, 90)
        self.assertTrue(services.precisa_curar(self.personagem))
        with self.assertRaises(RegraViolada):
            services.iniciar(self.personagem)
        services.curar(self.personagem)
        self.assertFalse(services.precisa_curar(self.personagem))
        self.assertEqual(services.iniciar(self.personagem, random.Random(5)).status, "em_combate")

    def test_derrota_comum_nunca_tira_item(self):
        antes = self.personagem.equipamentos.count()
        self.perder(RngFixo(0.0))  # sorteio "ruim" no andar 1
        self.assertEqual(self.personagem.equipamentos.count(), antes)

    def _derrota_no_chefe(self, rng):
        services.iniciar(self.personagem, random.Random(1))
        Expedicao.objects.update(andar_atual=3)
        chefe = Inimigo.objects.filter(andar_id=3, chefe=True).first()
        combate = self.combate()
        combate.inimigo = chefe
        combate.estado["inimigo"] = services.montar_inimigo(chefe).para_dict()
        combate.save()
        self.preparar(
            jogador={"vida": 1},
            inimigo={"ataque_fisico": 999, "ataque_magico": 999, "velocidade": 999, "vida": 9999, "vida_max": 9999},
        )
        return services.agir(self.personagem, 1, services.ATACAR, rng=rng)

    def test_chefe_pode_levar_item_guardado_mas_nunca_o_equipado(self):
        extra = itens.criar_equipamento(
            self.personagem, ItemModelo.objects.filter(maos=1).exclude(chave="espada").first(),
            Raridade.objects.get(chave="comum"),
        )
        equipada = equipados(self.personagem)[0]
        combate = self._derrota_no_chefe(RngFixo(0.0))  # random()<25% → perde
        self.assertEqual(combate.recompensa["perdeu_item"], extra.nome)
        self.assertFalse(type(extra).objects.filter(pk=extra.pk).exists())
        self.assertTrue(type(equipada).objects.filter(pk=equipada.pk).exists())

    def test_chefe_sem_sorte_ruim_nao_leva_nada(self):
        itens.criar_equipamento(
            self.personagem, ItemModelo.objects.filter(maos=1).exclude(chave="espada").first(),
            Raridade.objects.get(chave="comum"),
        )
        antes = self.personagem.equipamentos.count()
        combate = self._derrota_no_chefe(RngFixo(0.9))
        self.assertIsNone(combate.recompensa["perdeu_item"])
        self.assertEqual(self.personagem.equipamentos.count(), antes)

    def test_chefe_so_com_item_equipado_nao_leva_nada(self):
        antes = self.personagem.equipamentos.count()
        combate = self._derrota_no_chefe(RngFixo(0.0))
        self.assertIsNone(combate.recompensa["perdeu_item"])
        self.assertEqual(self.personagem.equipamentos.count(), antes)


class TelasDaLutaTests(DungeonBase):
    def test_luta_pelo_navegador_devolve_o_trecho_da_arena(self):
        self.entrar(self.usuario)
        self.client.post(reverse("dungeon_iniciar", args=[self.personagem.pk]))
        resposta = self.client.post(
            reverse("luta_agir", args=[self.personagem.pk]),
            {"turno": 1, "acao": services.ATACAR},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'id="arena"')
        self.assertNotContains(resposta, "<html")
        self.assertEqual(self.combate().estado["turno"], 2)

    def test_acao_invalida_nao_quebra(self):
        self.entrar(self.usuario)
        self.client.post(reverse("dungeon_iniciar", args=[self.personagem.pk]))
        resposta = self.client.post(
            reverse("luta_agir", args=[self.personagem.pk]), {"turno": "x", "acao": "atacar"},
            headers={"HX-Request": "true"},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Ação inválida")

    def test_outro_jogador_nao_age_na_luta_alheia(self):
        self.entrar(self.usuario)
        self.client.post(reverse("dungeon_iniciar", args=[self.personagem.pk]))
        intruso = self.novo_jogador("i@example.com")
        self.entrar(intruso)
        for nome in ("luta_agir", "dungeon_iniciar", "dungeon_avancar", "dungeon_voltar"):
            resposta = self.client.post(reverse(nome, args=[self.personagem.pk]), {"turno": 1, "acao": "atacar"})
            self.assertEqual(resposta.status_code, 404, nome)
        self.assertEqual(self.combate().estado["turno"], 1)

    def test_acoes_so_aceitam_post(self):
        self.entrar(self.usuario)
        for nome in ("luta_agir", "dungeon_iniciar", "dungeon_avancar", "dungeon_voltar"):
            self.assertEqual(self.client.get(reverse(nome, args=[self.personagem.pk])).status_code, 405, nome)


class BalanceamentoBasicoTests(JogoTestCase):
    """Garante que os dados semeados não deixam o jogo impossível ou trivial demais."""

    def test_andar_1_e_vencivel_no_nivel_1_por_todas_as_classes(self):
        for classe in ("guerreiro", "mago", "berserker", "clerigo", "atirador"):
            usuario = self.novo_jogador(f"{classe}@example.com")
            personagem = self.novo_personagem(usuario, classe=classe)
            vitorias = 0
            for semente in range(12):
                jogador = services.montar_jogador(personagem)
                inimigo = services.montar_inimigo(Inimigo.objects.filter(andar_id=1).order_by("chave")[semente % 4])
                golpes, _ = services.montar_golpes(personagem)
                rng = random.Random(semente)
                for _ in range(40):
                    motor.resolver_turno(jogador, inimigo, golpes[services.ATACAR], rng)
                    if jogador.vida <= 0 or inimigo.vida <= 0:
                        break
                vitorias += inimigo.vida <= 0
            self.assertGreaterEqual(vitorias, 8, classe)

    def test_todo_andar_tem_inimigos_e_o_ultimo_tem_chefe(self):
        for andar in DungeonAndar.objects.all():
            self.assertTrue(andar.inimigos.exists(), andar)
        ultimo = DungeonAndar.objects.order_by("-numero").first()
        self.assertTrue(ultimo.inimigos.filter(chefe=True).exists())
