# laboratorio-sombra-coletores

Coletores do Laboratório Sombra (modo sombra). Sem Telegram, sem o V1, sem o Render.

## O que a rotina faz
- Lê a lista de jogos do dia na API-Football.
- Escalação: a partir de 80 min antes de cada jogo, consulta a cada 5 min até a escalação aparecer.
- Estatísticas de jogadores: depois do apito final, até 6 tentativas.
- Só campeonatos principais (lista em `config.py`).
- Odds: olha a cada 10 min, desde 6h antes do início, e só grava quando a API trouxe odd nova. A API atualiza poucas vezes por dia.
- Marca, no fim, a última foto de odds antes do início de cada jogo.
- Grava em lote nas planilhas do laboratório (ver `sheets.py` e `config.py`).
- Para sozinha quando todos os jogos do dia terminaram, ou se a cota da conta cair abaixo de 30.000, ou se o teto de 20.000 chamadas for atingido.

## Arquivos
- `preparar.py`: fichas dos jogos principais do dia e todas as opções de entrada, com odd e chance (só treino).
- `fechar.py`: confere o resultado das opções e das entradas de treino.
- `calculo.py`: contas (médias, chances, conferência), sem rede.
- `run.py`: laço principal (entrada da rotina).
- `apifootball.py`: cliente da API-Football. A chave vem só da variável `API_FOOTBALL_KEY`.
- `sheets.py`: gravação no Google Sheets com a conta de serviço (`GOOGLE_SA_JSON`).
- `escalacao.py`: escalação e estatísticas de jogadores.
- `fechamento.py`: fotos de odds e marcação da última foto.
- `config.py`: constantes, janelas, teto, cota e IDs das planilhas.
- `.github/workflows/coleta.yml`: agendamento e execução no GitHub Actions.
- `tests/test_regras.py`: testes das regras (sem rede e sem planilha).

## Segredos (Settings > Secrets and variables > Actions)
- `API_FOOTBALL_KEY`: chave da API-Football.
- `GOOGLE_SA_JSON`: conteúdo inteiro do JSON da conta de serviço. A conta só precisa de acesso à pasta "Laboratório".

Se algum segredo faltar, o workflow para na primeira etapa com uma mensagem clara. Nenhuma chave é impressa.

## Planilhas usadas
- Escalação: `1-ObgVlRNGKhssW5pdPkRvPrM1B8PaLtMHTJPCC-EikE`
- Estatísticas de jogadores (completo): `15iptzI_nOVr45T6kC5IZp_5ROnBvYkMK7262oNluPVs`
- Odds de fechamento: `1YghQ0WNPGQqccRJtC_35xEPlJQoExdFHPSedmKsjW4g`

Forma e tabela não é escrita por esta rotina.

## Horário
- Um disparo por hora, das 04h37 às 23h37 (Brasília), como reserva: o GitHub pode pular horários. Só uma rodada trabalha por vez, de até 5h35.
- Se não há jogo na janela da rodada, ela encerra logo.
- Cada rodada também completa o dia anterior (jogos que acabaram tarde).
- O GitHub desliga agendamentos de repositório público após 60 dias sem alteração no código.

## Como testar sem gravar nada
```
API_FOOTBALL_KEY=... python run.py --dia 2026-12-22 --seco --ciclos 1 --max-chamadas 10 --ids 1622890
```
Sem `--seco`, a rotina grava no Sheets e exige `GOOGLE_SA_JSON`.

## Segurança
- Nenhuma chave no repositório, nem em log, nem em arquivo commitado (`.gitignore` bloqueia `.env`, chaves e CSVs).
- Limite de chamadas por rodada: 20.000 (teto do laboratório). O contador é por execução. Se a rotina rodar duas vezes no mesmo dia, cada execução tem seu próprio teto.
