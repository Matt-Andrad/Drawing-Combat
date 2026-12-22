# Drawing & Combat — Fase 1

RPG de desenhos com visual de caderno de criança. Esta fase tem: cadastro com código por e-mail,
criação de personagem com arma inicial, dungeon de 3 andares, roleta de armas e tela de desenho da arma.
A Fase 2 (mercado, arena PvP, denúncias e moderação) ainda não foi feita.

## Rodar no seu computador

Precisa de Python 3.10 ou mais novo (o Render usa o 3.13).

```bash
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # no Windows: copy .env.example .env
python manage.py migrate
python manage.py popular_jogo      # cria raças, classes, armas, inimigos e regras
python manage.py runserver
```

Abra http://127.0.0.1:8000. Com `DEBUG=1` e sem mais nada configurado:

- o banco é um arquivo SQLite (`db.sqlite3`);
- os desenhos ficam na pasta `media/`;
- o código de 6 números do cadastro aparece **no terminal** em vez de ir por e-mail.

### Comandos úteis

| Comando | Para que serve |
| --- | --- |
| `python manage.py popular_jogo` | Cria os dados do jogo. Pode rodar de novo sem duplicar. |
| `python manage.py popular_jogo --atualizar` | Também sobrescreve valores que você mudou no código (atributos, inimigos, preços...). |
| `python manage.py dar_moedas email@exemplo.com --prata 100 --ouro 30` | Dá moedas para testar a roleta e o mercado. |
| `python manage.py createsuperuser` | Cria um administrador para o painel `/admin/`. |
| `python manage.py test` | Roda os 83 testes automáticos. |
| `python ferramentas/simular_balanceamento.py` | Simula lutas de cada classe e nível (leva alguns minutos). |
| `python ferramentas/preparar_desenhos.py` | Recorta e alinha os desenhos de personagens e monstros. |

## Variáveis de ambiente

| Variável | Para que serve |
| --- | --- |
| `DEBUG` | `1` só no seu computador. Em produção use `0`. |
| `SECRET_KEY` | Obrigatória em produção. O Render gera uma sozinho. |
| `ALLOWED_HOSTS` | Endereços aceitos, separados por vírgula. No Render o endereço do serviço entra automaticamente. |
| `DATABASE_URL` | PostgreSQL (Supabase, *Session pooler*). Vazio = SQLite. |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET` | Onde guardar os desenhos. Vazio = pasta `media/`. O bucket precisa ser **público**. |
| `BREVO_API_KEY`, `EMAIL_REMETENTE` | Envio do código por e-mail. O remetente precisa estar verificado no Brevo. |

A chave `SUPABASE_SERVICE_KEY` é secreta: fica só no servidor, nunca no navegador nem no Git.

## Publicar no Render (plano gratuito)

1. Suba o projeto para um repositório no GitHub.
2. No Render, crie um *Blueprint* apontando para o repositório (ele lê o `render.yaml`).
3. Preencha as variáveis marcadas como `sync: false`: `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `BREVO_API_KEY` e `EMAIL_REMETENTE`.
4. No Supabase, crie um bucket público chamado `artes`.
5. O `build.sh` instala, junta os arquivos estáticos, aplica as migrações e roda o `popular_jogo`.

Dois limites do plano gratuito que o projeto já leva em conta:

- **O Render bloqueia envio de e-mail por SMTP** (portas 25, 465 e 587). Por isso o código vai pela API HTTP do Brevo (300 e-mails por dia; o plano grátis acrescenta "Sent with Brevo").
- **O disco do Render apaga tudo a cada reinício**, então os desenhos vão para o Supabase Storage. O serviço também "dorme" sem visitas e a primeira página demora um pouco.

## Como o código está organizado

```
config/      configurações, rotas e wsgi
contas/      usuário (login por e-mail), código de verificação, carteira de moedas
personagens/ raças, classes, atributos, sprites, criação e pontos de nível
itens/       armas, raridades, títulos, habilidades, mochila, roleta e desenho
combate/     dungeon, expedições e o motor de luta (motor.py, Python puro)
templates/   páginas HTML (HTMX nas lutas)
static/      CSS do caderno, JS do desenho (Fabric.js), fontes e imagens
ferramentas/ scripts de apoio (não fazem parte do site)
```

Regras importantes:

- **As regras do jogo vivem no banco** (atributos, classes, armas, inimigos, prêmios). Elas entram pelo `popular_jogo`; para mudar um valor, edite o comando ou o painel `/admin/`.
- **Tudo que vale dinheiro é calculado no servidor**: sorteio da roleta, dano, prêmios e moedas. O navegador só pede a ação.
- **O motor de luta** (`combate/motor.py`) não conhece Django, então dá para testá-lo sozinho.
- Cada tela de personagem confere se ele é da conta logada; o de outra pessoa dá erro 404.

## O que é provisório

- Os desenhos de **Orc** e dos monstros **Troll, Ogro, Lich e Mago Negro** são rascunhos feitos no código. Troque os arquivos em `static/img/sprites/` e `static/img/monstros/` por desenhos seus.
- Vários números foram escolhidos por mim e estão marcados para revisão na documentação (prêmios em ouro, custo do giro, bônus de cada arma, atributos dos inimigos, XP por inimigo).
