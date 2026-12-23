# laboratorio-sombra-coletores

Coletores do Laboratório Sombra (modo sombra). Sem Telegram, sem o V1, sem o Render.

## O que a rotina faz
- Lê a lista de jogos do dia na API-Football.
- Escalação: a partir de 60 min antes de cada jogo, consulta a cada 5 min até a escalação aparecer.
- Estatísticas de jogadores: depois do apito final, até 6 tentativas.
- Odds: de 120 min a 10 min antes do início, uma foto a cada 10 min.
- Marca, no fim, a última foto de odds antes do início de cada jogo.
- Grava em lote nas planilhas do laboratório (ver `sheets.py` e `config.py`).
- Para sozinha quando todos os jogos do dia terminaram, ou se a cota da conta cair abaixo de 30.000, ou se o teto de 20.000 chamadas for atingido.

## Arquivos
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
- Estatísticas de jogadores (1 de 2): `1NvAAvqFIP1dVqDEPs-AQphYIcLx3SwGdIYoH7p4cBv4`
- Odds de fechamento: `1YghQ0WNPGQqccRJtC_35xEPlJQoExdFHPSedmKsjW4g`

Ainda sem coletor: Estatísticas de jogadores (2 de 2) e Forma e tabela. Não são escritas.

## Estimativa de minutos do GitHub Actions (plano gratuito: 2.000 min/mês)
- Cada rodada: cerca de 1 min de preparação (checkout, Python, dependências).
- Tempo de laço: começa às 04:00 (Brasília) e vai até o fim do último jogo do dia. O teto do job é 300 min, ou seja, para às 09:00 (Brasília).
- Pior caso e caso típico: cerca de 300 min por dia, cerca de 9.000 min por mês. **Isso passa do plano gratuito, que acaba por volta do sétimo dia.**
- Além disso, o teto de 300 min encerra a rodada às 09:00, antes da maioria dos jogos. **O desenho atual não cobre o dia inteiro.**
- Decisão pendente do dono: ver o relatório do Claude sobre alternativas (por exemplo, rodadas curtas espalhadas ao longo do dia, que cabem em cerca de 1.100 min por mês, com menos precisão nas odds).

## Como testar sem gravar nada
```
API_FOOTBALL_KEY=... python run.py --dia 2026-12-22 --seco --ciclos 1 --max-chamadas 10 --ids 1622890
```
Sem `--seco`, a rotina grava no Sheets e exige `GOOGLE_SA_JSON`.

## Segurança
- Nenhuma chave no repositório, nem em log, nem em arquivo commitado (`.gitignore` bloqueia `.env`, chaves e CSVs).
- Limite de chamadas por rodada: 20.000 (teto do laboratório). O contador é por execução. Se a rotina rodar duas vezes no mesmo dia, cada execução tem seu próprio teto.
