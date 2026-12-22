"""Motor de combate em Python puro: não conhece Django nem banco, então é fácil de testar."""

from dataclasses import asdict, dataclass, field

# nome: (turnos, dano por turno)
DANO_CONTINUO = {"queimando": (3, 4), "sangramento": (3, 4), "radioativo": (4, 6)}
SO_NO_CRITICO = {"queimando", "congelado", "sangramento"}
CHANCE_PERDER_TURNO = 0.5
ATRIBUTOS_LUTA = ("ataque_fisico", "ataque_magico", "defesa_fisica", "defesa_magica")


@dataclass
class Golpe:
    chave: str
    nome: str
    tipo: str = "ataque"  # ataque, ataque_fisico, cura, buff, debuff, milagre
    poder: int = 100
    custo_mana: int = 0
    efeito: str = ""
    dano: str = "fisico"  # tipo de dano da arma que concede o golpe
    bonus: int = 0  # vantagem de classe, em %
    potencia: int = 1  # 2 quando o item tem o título "A Melhor"


@dataclass
class Lutador:
    nome: str
    vida: int
    vida_max: int
    mana: int
    mana_max: int
    ataque_fisico: int
    ataque_magico: int
    defesa_fisica: int
    defesa_magica: int
    velocidade: int
    prioridade: int = 0
    roubo_vida: int = 0  # % do dano que vira vida
    chefe: bool = False
    efeitos: dict = field(default_factory=dict)  # nome -> {"turnos": n, "valor": v}
    mods: dict = field(default_factory=dict)  # atributo -> bônus até o fim da luta

    def attr(self, nome):
        return max(0, getattr(self, nome) + self.mods.get(nome, 0))

    def curar(self, quanto):
        real = max(0, min(quanto, self.vida_max - self.vida))
        self.vida += real
        return real

    def para_dict(self):
        return asdict(self)


def calcular_dano(ataque, defesa, poder, bonus, rng, chance_critico):
    valor = ataque * (poder / 100) * (1 + bonus / 100) - defesa * 0.5
    valor *= rng.uniform(0.9, 1.1)
    critico = rng.random() < chance_critico
    if critico:
        valor *= 1.5
    return max(1, round(valor)), critico


def _atacar(ator, alvo, golpe, rng, chance, log):
    tipo = "fisico" if golpe.tipo == "ataque_fisico" else golpe.dano
    ataque = ator.attr(f"ataque_{tipo}")
    defesa = alvo.attr("defesa_fisica" if tipo == "fisico" else "defesa_magica")
    if golpe.efeito == "quadrado":
        ataque += ator.attr("ataque_fisico") * golpe.potencia
    for _ in range(3 if golpe.efeito == "triplo" else 1):
        if alvo.vida <= 0:
            break
        valor, critico = calcular_dano(
            ataque, defesa, golpe.poder, golpe.bonus, rng, chance
        )
        if "grudento" in alvo.efeitos:
            valor = max(1, round(valor * (1 - alvo.efeitos["grudento"]["valor"] / 100)))
        causado = min(valor, alvo.vida)
        alvo.vida -= causado
        aviso = " Acerto crítico!" if critico else ""
        log.append(f"{ator.nome} usou {golpe.nome}: {causado} de dano em {alvo.nome}.{aviso}")
        if ator.roubo_vida:
            roubado = ator.curar(round(causado * ator.roubo_vida / 100))
            if roubado:
                log.append(f"{ator.nome} roubou {roubado} de vida.")
        _aplicar_efeito(alvo, golpe, critico, log)


def _aplicar_efeito(alvo, golpe, critico, log):
    efeito = golpe.efeito
    if alvo.vida <= 0 or (efeito in SO_NO_CRITICO and not critico):
        return
    if efeito in DANO_CONTINUO:
        turnos, dano = DANO_CONTINUO[efeito]
        alvo.efeitos[efeito] = {"turnos": turnos, "valor": dano * golpe.potencia}
    elif efeito == "congelado":
        alvo.efeitos[efeito] = {"turnos": 2 * golpe.potencia, "valor": 0}
    else:
        return
    log.append(f"{alvo.nome} está {efeito}!")


def usar_golpe(ator, alvo, golpe, rng, chance, log, modo="dano"):
    ator.mana -= golpe.custo_mana
    p = golpe.potencia
    if golpe.tipo in ("ataque", "ataque_fisico"):
        _atacar(ator, alvo, golpe, rng, chance, log)
    elif golpe.tipo == "milagre":
        if modo == "cura":
            curado = ator.curar(ator.vida_max * min(100, 50 * p) // 100)
            log.append(f"Milagre! {ator.nome} recuperou {curado} de vida.")
        else:
            forte = Golpe(**{**asdict(golpe), "tipo": "ataque", "efeito": ""})
            _atacar(ator, alvo, forte, rng, chance, log)
    elif golpe.tipo == "cura":
        curado = ator.curar(round((15 + ator.attr("ataque_magico")) * golpe.poder / 100))
        log.append(f"{ator.nome} usou {golpe.nome} e recuperou {curado} de vida.")
    elif golpe.tipo == "buff":
        if golpe.efeito == "grudento":
            ator.efeitos["grudento"] = {"turnos": 3, "valor": 25 * p}
            log.append(f"{ator.nome} ficou grudento e vai tomar menos dano.")
        elif golpe.efeito == "possessao":
            ator.mods["defesa_fisica"] = max(ator.mods.get("defesa_fisica", 0), 4 * p)
            ator.mods["defesa_magica"] = max(ator.mods.get("defesa_magica", 0), 4 * p)
            log.append(f"{ator.nome} foi possuído: defesas +{4 * p}.")
        elif golpe.efeito == "ark_killer":
            ator.mods["ataque_fisico"] = ator.mods.get("ataque_fisico", 0) + p
            log.append(f"{ator.nome} usou {golpe.nome}: ataque físico +{p}.")
    elif golpe.tipo == "debuff":
        for nome in ATRIBUTOS_LUTA:
            alvo.mods[nome] = alvo.mods.get(nome, 0) - p
        log.append(f"{ator.nome} usou {golpe.nome}: ataque e defesa de {alvo.nome} -{p}.")


def usar_consumivel(ator, item, log):
    if item["tipo"] == "vida":
        log.append(f"{ator.nome} bebeu {item['nome']}: +{ator.curar(item['valor'])} de vida.")
    elif item["tipo"] == "mana":
        real = min(item["valor"], ator.mana_max - ator.mana)
        ator.mana += real
        log.append(f"{ator.nome} bebeu {item['nome']}: +{real} de mana.")
    else:
        for nome in ("ataque_fisico", "ataque_magico"):
            ator.mods[nome] = ator.mods.get(nome, 0) + item["valor"]
        log.append(f"{ator.nome} usou {item['nome']}: ataques +{item['valor']}.")


def golpe_do_inimigo(inimigo, rng):
    dano = "fisico" if inimigo.ataque_fisico >= inimigo.ataque_magico else "magico"
    if inimigo.chefe and rng.random() < 0.25:
        return Golpe("poderoso", "Golpe Poderoso", poder=140, dano=dano)
    return Golpe("investida", "Investida", dano=dano)


def _fim_do_turno(lutador, log):
    for nome in list(lutador.efeitos):
        efeito = lutador.efeitos[nome]
        if nome in DANO_CONTINUO and lutador.vida > 0:
            causado = min(efeito["valor"], lutador.vida)
            lutador.vida -= causado
            log.append(f"{lutador.nome} sofreu {causado} de dano ({nome}).")
        efeito["turnos"] -= 1
        if efeito["turnos"] <= 0:
            del lutador.efeitos[nome]


def resolver_turno(jogador, inimigo, acao, rng, chance_critico=0.15, modo="dano"):
    """Executa um turno. `acao` é um Golpe ou um consumível (dict). Devolve o relato."""
    log = []
    primeiro_jogador = (jogador.prioridade, jogador.velocidade) >= (
        inimigo.prioridade,
        inimigo.velocidade,
    )
    ordem = [jogador, inimigo] if primeiro_jogador else [inimigo, jogador]
    for ator in ordem:
        if jogador.vida <= 0 or inimigo.vida <= 0:
            break
        if "congelado" in ator.efeitos and rng.random() < CHANCE_PERDER_TURNO:
            log.append(f"{ator.nome} está congelado e perdeu o turno.")
            continue
        if ator is inimigo:
            usar_golpe(inimigo, jogador, golpe_do_inimigo(inimigo, rng), rng, chance_critico, log)
        elif isinstance(acao, Golpe):
            usar_golpe(jogador, inimigo, acao, rng, chance_critico, log, modo)
        else:
            usar_consumivel(jogador, acao, log)
    if jogador.vida > 0 and inimigo.vida > 0:
        for lutador in ordem:
            _fim_do_turno(lutador, log)
    return log
