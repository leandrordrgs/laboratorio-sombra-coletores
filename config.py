"""Constantes do Laboratório Sombra (coleta). Nada aqui é segredo."""
from zoneinfo import ZoneInfo
from datetime import timedelta

BRT = ZoneInfo("America/Sao_Paulo")

API_BASE = "https://v3.football.api-sports.io"

# Teto do laboratório e piso da cota da conta (API-Football, plano de 75 mil/dia)
TETO_LAB = 20000
PISO_COTA = 30000

# Janelas de coleta
JANELA_ESCALACAO = timedelta(minutes=80)   # escalação: a partir de 80 min antes do início
JANELA_ODDS = timedelta(hours=6)           # odds: acompanha desde 6h antes do início
PASSO_ODDS = timedelta(minutes=10)         # pergunta à API a cada 10 min, mas só grava quando a odd foi atualizada lá
CICLO_SEG = 300                            # consulta da lista do dia a cada 5 min
MAX_TENTATIVAS_ESTATISTICAS = 6            # depois de terminar, tenta até 6 vezes (≈30 min)

# Campeonatos principais (IDs conferidos na API em 23/12/2026). Sem base, feminino, amistosos e ligas pequenas.
LIGAS_PRINCIPAIS = {
    1, 4, 5, 9, 15, 32, 34, 960,             # seleções e Mundial de Clubes
    2, 3, 848, 531,                          # UEFA
    13, 11,                                  # Libertadores e Sul-Americana
    71, 73,                                  # Brasil
    39, 45, 48, 528,                         # Inglaterra
    140, 143, 556,                           # Espanha
    135, 137, 547,                           # Itália
    78, 81, 529,                             # Alemanha
    61, 66, 526,                             # França
    94, 96, 88,                              # Portugal e Holanda
}

FINAIS = {"FT", "AET", "PEN"}
ENCERRADOS = FINAIS | {"PST", "CANC", "ABD", "AWD", "WO"}

# Planilhas do Laboratório (só estas, todas criadas para o laboratório)
PLANILHAS = {
    "escalacao": "1-ObgVlRNGKhssW5pdPkRvPrM1B8PaLtMHTJPCC-EikE",
    "estatisticas": "15iptzI_nOVr45T6kC5IZp_5ROnBvYkMK7262oNluPVs",  # planilha completa
    "fichas": "1jYwTa8KcppKPM--EDej1i6lfqdArHUf4tpGeWeXONMw",
    "opcoes": "119QPs7j7436wbdbVpgUcl8PAk-nX76QVmrCOnSKC-Ns",
    "entradas": "1MxnnfMg1vA2dCd5ySxREE7YiHpehGj38FW_f7KhHNAg",
    "odds": "1YghQ0WNPGQqccRJtC_35xEPlJQoExdFHPSedmKsjW4g",
    "forma_tabela": "1RqU-BuwrRIzZUKieAw5vVFsuqjp2G4y_a9ZMxAjgUOU",
}

FONTE_ESCALACAO = "API-Football /fixtures/lineups e /fixtures/players"
