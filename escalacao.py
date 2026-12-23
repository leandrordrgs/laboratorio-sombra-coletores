"""Escalação e estatísticas de jogadores (modo sombra)."""
from datetime import datetime

from config import BRT, FONTE_ESCALACAO

ESC_COLS = ["ID do jogo", "Data e hora início (BRT)", "Campeonato (ID e nome)", "Time", "Técnico",
            "Formação", "Titulares", "Reservas", "Hora da coleta", "Fonte"]
EST_COLS = ["ID do jogo", "Data", "Time", "Jogador (ID e nome)", "Minutos", "Nota", "Gols", "Assistências",
            "Chutes", "Chutes no gol", "Passes", "Passes decisivos", "Desarmes", "Faltas",
            "Cartões amarelos", "Cartões vermelhos", "Defesas", "Hora da coleta"]


def agora_txt():
    return datetime.now(BRT).strftime("%Y-%m-%d %H:%M:%S")


def info_jogo(fx):
    """Dados do jogo a partir de um item de /fixtures."""
    inicio = datetime.fromisoformat(fx["fixture"]["date"]).astimezone(BRT)
    return {
        "id": str(fx["fixture"]["id"]),
        "inicio": inicio,
        "data": inicio.strftime("%Y-%m-%d"),
        "hora": inicio.strftime("%H:%M"),
        "status": fx["fixture"]["status"]["short"],
        "liga_id": fx["league"]["id"],
        "liga": fx["league"]["name"],
        "casa": fx["teams"]["home"]["name"],
        "fora": fx["teams"]["away"]["name"],
    }


def linhas_escalacao(info, resp, coleta):
    linhas = []
    for bloco in resp:
        tec = (bloco.get("coach") or {}).get("name") or ""
        tit = " | ".join(p["player"]["name"] for p in bloco.get("startXI", []) if p.get("player"))
        res = " | ".join(p["player"]["name"] for p in bloco.get("substitutes", []) if p.get("player"))
        linhas.append([info["id"], f"{info['data']} {info['hora']}",
                       f"{info['liga_id']} - {info['liga']}", bloco["team"]["name"], tec,
                       bloco.get("formation") or "", tit, res, coleta, FONTE_ESCALACAO])
    return linhas


def _n(v):
    return "" if v is None else v


def linhas_jogadores(info, resp, coleta):
    linhas = []
    for bloco in resp:
        for p in bloco.get("players", []):
            jog = p["player"]
            st = (p.get("statistics") or [{}])[0]
            g = st.get("games") or {}
            gl = st.get("goals") or {}
            sh = st.get("shots") or {}
            pa = st.get("passes") or {}
            tk = st.get("tackles") or {}
            fl = st.get("fouls") or {}
            cd = st.get("cards") or {}
            linhas.append([info["id"], info["data"], bloco["team"]["name"], f"{jog['id']} - {jog['name']}",
                           _n(g.get("minutes")), _n(g.get("rating")), _n(gl.get("total")),
                           _n(gl.get("assists")), _n(sh.get("total")), _n(sh.get("on")),
                           _n(pa.get("total")), _n(pa.get("key")), _n(tk.get("total")),
                           _n(fl.get("committed")), _n(cd.get("yellow")), _n(cd.get("red")),
                           _n(gl.get("saves")), coleta])
    return linhas


def chaves(valores):
    """Chave de escalação: (ID do jogo, Time). Serve para não duplicar."""
    return {(r[0], r[3]) for r in valores[1:] if len(r) > 3}


def chaves_estatisticas(valores):
    """Chave de estatística: (ID do jogo, Jogador)."""
    return {(r[0], r[3]) for r in valores[1:] if len(r) > 3}
