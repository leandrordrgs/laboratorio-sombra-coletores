"""Constantes do Laboratório Sombra (coleta). Nada aqui é segredo."""
from zoneinfo import ZoneInfo
from datetime import timedelta

BRT = ZoneInfo("America/Sao_Paulo")

API_BASE = "https://v3.football.api-sports.io"

# Teto do laboratório e piso da cota da conta (API-Football, plano de 75 mil/dia)
TETO_LAB = 20000
PISO_COTA = 30000

# Janelas de coleta
JANELA_ESCALACAO = timedelta(minutes=60)   # escalação: a partir de 60 min antes do início
JANELA_ODDS = timedelta(minutes=120)       # odds: a partir de 120 min antes do início
FIM_ODDS = timedelta(minutes=10)           # última foto de odds: 10 min antes do início
PASSO_ODDS = timedelta(minutes=10)         # uma foto de odds a cada 10 min
CICLO_SEG = 300                            # consulta da lista do dia a cada 5 min
MAX_TENTATIVAS_ESTATISTICAS = 6            # depois de terminar, tenta até 6 vezes (≈30 min)

FINAIS = {"FT", "AET", "PEN"}
ENCERRADOS = FINAIS | {"PST", "CANC", "ABD", "AWD", "WO"}

# Planilhas do Laboratório (só estas, todas criadas para o laboratório)
PLANILHAS = {
    "escalacao": "1-ObgVlRNGKhssW5pdPkRvPrM1B8PaLtMHTJPCC-EikE",
    "estatisticas_1": "1NvAAvqFIP1dVqDEPs-AQphYIcLx3SwGdIYoH7p4cBv4",
    "estatisticas_2": "1zQ96sdMQhGBAhgmwUV7_MeCQ5igGj5ZsnHCcVXLN7Jo",
    "odds": "1YghQ0WNPGQqccRJtC_35xEPlJQoExdFHPSedmKsjW4g",
    "forma_tabela": "1RqU-BuwrRIzZUKieAw5vVFsuqjp2G4y_a9ZMxAjgUOU",
}

FONTE_ESCALACAO = "API-Football /fixtures/lineups e /fixtures/players"
