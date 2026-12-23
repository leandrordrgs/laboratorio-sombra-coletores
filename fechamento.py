"""Fotos de odds e marcação da última foto antes do início (modo sombra)."""
from datetime import datetime

from config import BRT, MARCOS_ODDS

CAMPOS = ["id_jogo", "inicio_brt", "campeonato", "mercado", "linha", "casa", "odd",
          "foto_brt", "min_antes", "atualizacao_api", "ultima"]
IDX_ULTIMA = CAMPOS.index("ultima")

# Nome exato do mercado na API-Football -> nome na planilha. O que não está aqui é ignorado.
MERCADOS = {
    "match winner": "Resultado 1X2",
    "goals over/under": "Gols",
    "goals over/under first half": "Gols 1º tempo",
    "goals over/under - second half": "Gols 2º tempo",
    "corners over under": "Escanteios",
    "home corners over/under": "Escanteios mandante",
    "away corners over/under": "Escanteios visitante",
    "cards over/under": "Cartões",
}


def marco_atual(inicio, agora):
    """Marco (em minutos antes do início) em que o jogo está agora; None fora da janela."""
    faltam = (inicio - agora).total_seconds() / 60
    if faltam <= 0:
        return None
    return min((m for m in MARCOS_ODDS if faltam <= m), default=None)


def extrair_linhas(item, inicio, agora, id_jogo, campeonato):
    """Uma lista por linha: casa x mercado x linha. Ordem = CAMPOS."""
    linhas = []
    atualizacao = item.get("update", "")
    minutos = int(round((inicio - agora).total_seconds() / 60))
    for casa in item.get("bookmakers", []):
        for aposta in casa.get("bets", []):
            mercado = MERCADOS.get(aposta.get("name", "").strip().lower())
            if not mercado:
                continue
            for v in aposta.get("values", []):
                try:
                    odd = float(str(v["odd"]).replace(",", "."))
                except (KeyError, ValueError):
                    continue
                linhas.append([
                    id_jogo,
                    inicio.astimezone(BRT).strftime("%Y-%m-%d %H:%M"),
                    campeonato,
                    mercado,
                    v.get("value", ""),
                    casa.get("name", ""),
                    odd,
                    agora.astimezone(BRT).strftime("%Y-%m-%d %H:%M:%S"),
                    minutos,
                    atualizacao,
                    "",
                ])
    return linhas


def chaves(valores):
    """Chave de foto: (jogo, minuto da foto, mercado, linha, casa)."""
    out = set()
    for r in valores[1:]:
        if len(r) >= 7:
            out.add((r[0], r[7][:16], r[3], r[4], r[5]))
    return out


def chave_linha(l):
    return (l[0], l[7][:16], l[3], l[4], l[5])


def marcar_ultima(valores, ids_dia):
    """Descobre, a partir da planilha, qual foto é a última antes do início.

    Devolve [(endereço_da_célula, valor)] só para as células que mudam.
    Linha 1 é o cabeçalho, então a primeira linha de dados é a 2.
    """
    grupos = {}
    for n, linha in enumerate(valores[1:], start=2):
        r = linha + [""] * (len(CAMPOS) - len(linha))
        if r[0] not in ids_dia:
            continue
        grupos.setdefault((r[0], r[3], r[4], r[5]), []).append((n, r))

    saida = []
    for itens in grupos.values():
        validas = [(n, r) for n, r in itens if r[7][:16] < r[1]]
        ultimo = max(validas, key=lambda x: x[1][7])[0] if validas else None
        for n, r in itens:
            alvo = "sim" if n == ultimo else "não"
            if r[IDX_ULTIMA] != alvo:
                saida.append((f"K{n}", alvo))
    return saida
