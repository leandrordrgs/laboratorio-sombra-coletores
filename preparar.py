#!/usr/bin/env python3
"""Prepara o dia: ficha de cada jogo principal e todas as opções de entrada com odd e chance.

Só treino. Não envia nada e não aposta.
  python preparar.py --dia 2026-12-26 [--seco] [--passado]
--passado: jogos já encerrados, usando só o que existia antes de cada um (para o aprendizado).
"""
import argparse
import os
from collections import defaultdict
from datetime import datetime
from statistics import median

import calculo as c
import escalacao as esc
from apifootball import ApiFootball, LimiteAtingido
from config import BRT, FINAIS, LIGAS_PRINCIPAIS, PLANILHAS
from sheets import Planilhas

FICHA = ["Data", "ID do jogo", "Início (BRT)", "Campeonato (ID e nome)", "Rodada ou fase", "Mandante", "Visitante",
         "Posição mandante", "Posição visitante", "Forma mandante (5, recente por último)", "Forma visitante (5, recente por último)",
         "Jogos na base mandante", "Jogos na base visitante",
         "Gols feitos mandante", "Gols sofridos mandante", "Gols feitos visitante", "Gols sofridos visitante",
         "Escanteios a favor mandante", "Escanteios contra mandante", "Escanteios a favor visitante", "Escanteios contra visitante",
         "Cartões mandante", "Cartões visitante", "Chutes mandante", "Chutes visitante",
         "Dias de descanso mandante", "Dias de descanso visitante", "Desfalques mandante", "Desfalques visitante",
         "Preparada em", "Origem", "Árbitro"]
OPCAO = ["Data", "ID do jogo", "Jogo", "Campeonato (ID e nome)", "Início (BRT)", "Mercado", "Opção", "Melhor odd", "Casa",
         "Odd do meio", "Número de casas", "Chance segundo as casas (%)", "Chance pelo histórico (%)", "Diferença (pontos)",
         "Foto (BRT)", "Origem", "Resultado", "Lucro (1 unidade)"]


def r1(x):
    return "" if x is None else round(x, 2)


def historico(api, time, antes, cache):
    if time not in cache:
        ult = api.get("/fixtures", {"team": time, "last": 20})
        ids = [str(f["fixture"]["id"]) for f in ult]
        cheios = api.get("/fixtures", {"ids": "-".join(ids)}) if ids else []
        cache[time] = [f for f in cheios if f["fixture"]["status"]["short"] in FINAIS
                       and f["league"]["id"] not in c.AMISTOSOS]
    jogos = [c.resumo_jogo(f) for f in cache[time] if datetime.fromisoformat(f["fixture"]["date"]) < antes]
    return sorted((j for j in jogos if j), key=lambda j: j["data"])


def forma(jogos, time):
    out = ""
    for j in jogos[-5:]:
        f, s = j["g"] if j["casa"] == time else j["g"][::-1]
        out += "V" if f > s else "E" if f == s else "D"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dia", default=datetime.now(BRT).strftime("%Y-%m-%d"))
    ap.add_argument("--seco", action="store_true")
    ap.add_argument("--passado", action="store_true")
    a = ap.parse_args()
    api = ApiFootball(os.environ["API_FOOTBALL_KEY"], max_chamadas=2000)
    pl = None if a.seco else Planilhas(os.environ["GOOGLE_SA_JSON"])
    ja_f = ja_o = set()
    if pl:
        ja_f = {l[1] for l in pl.iniciar(PLANILHAS["fichas"], FICHA)[1:] if len(l) > 1}
        ja_o = {l[1] for l in pl.iniciar(PLANILHAS["opcoes"], OPCAO)[1:] if len(l) > 1}

    alvo = FINAIS if a.passado else {"NS"}
    jogos = [f for f in api.get("/fixtures", {"date": a.dia, "timezone": "America/Sao_Paulo"})
             if f["league"]["id"] in LIGAS_PRINCIPAIS and f["fixture"]["status"]["short"] in alvo]
    origem = "passado" if a.passado else "do dia"
    cache, tabelas, fichas, linhas = {}, {}, [], []
    try:
        for f in jogos:
            j = esc.info_jogo(f)
            if j["id"] in ja_f and j["id"] in ja_o:
                continue
            tc, tf = f["teams"]["home"]["id"], f["teams"]["away"]["id"]
            ini, liga = j["inicio"], f["league"]
            hc, hf = historico(api, tc, ini, cache), historico(api, tf, ini, cache)
            mc, mf = c.medias(hc, tc), c.medias(hf, tf)
            base = [r for r in map(c.resumo_jogo, {x["fixture"]["id"]: x for h in cache.values() for x in h
                                                   if datetime.fromisoformat(x["fixture"]["date"]) < ini}.values()) if r]
            esp = {k: c.esperado(mc, mf, k, c.fator_mando(base, k)) for k in ("g", "ht", "esc", "cart")}
            agora = esc.agora_txt()
            nome_liga = f"{liga['id']} - {liga['name']}"
            if j["id"] not in ja_f:
                pos, falta = {}, defaultdict(int)
                if not a.passado:   # tabela e desfalques de hoje não valem para jogo antigo
                    if liga["id"] not in tabelas:
                        st = api.get("/standings", {"league": liga["id"], "season": liga["season"]})
                        tabelas[liga["id"]] = {t["team"]["id"]: t["rank"] for g in (st[0]["league"]["standings"] if st else []) for t in g}
                    pos = tabelas[liga["id"]]
                    vistos = set()
                    for x in api.get("/injuries", {"fixture": j["id"]}):
                        if x["player"]["id"] not in vistos:
                            vistos.add(x["player"]["id"])
                            falta[x["team"]["id"]] += 1
                def v(m, k, i):
                    return r1(m[k][i]) if m[k] else ""
                def desc(h):
                    return (ini.date() - datetime.fromisoformat(h[-1]["data"]).astimezone(BRT).date()).days if h else ""
                fichas.append([j["data"], j["id"], f"{j['data']} {j['hora']}", nome_liga, liga.get("round") or "", j["casa"], j["fora"],
                               pos.get(tc, ""), pos.get(tf, ""), forma(hc, tc), forma(hf, tf), mc["n"], mf["n"],
                               v(mc, "g", 0), v(mc, "g", 1), v(mf, "g", 0), v(mf, "g", 1),
                               v(mc, "esc", 0), v(mc, "esc", 1), v(mf, "esc", 0), v(mf, "esc", 1),
                               v(mc, "cart", 0), v(mf, "cart", 0), v(mc, "chutes", 0), v(mf, "chutes", 0),
                               desc(hc), desc(hf), "" if a.passado else falta[tc], "" if a.passado else falta[tf], agora, origem,
                               f["fixture"].get("referee") or ""])
            if j["id"] not in ja_o:
                resp = api.get("/odds", {"fixture": j["id"]})
                if not resp:
                    print(f"{j['casa']} x {j['fora']}: ainda sem odds")
                    continue
                foto = datetime.fromisoformat(resp[0]["update"]).astimezone(BRT) if resp[0].get("update") else None
                if a.passado and (not foto or foto >= ini):
                    continue
                for (m, o), d in sorted(c.opcoes(resp[0]).items()):
                    casa, melhor = max(d["odds"].items(), key=lambda x: x[1])
                    meio = median(d["odds"].values())
                    if not 1.2 <= meio <= 6 or (len(d["odds"]) < 2 and m != "Cartões"):
                        continue
                    ph = c.chance(m, o, esp)
                    linhas.append([j["data"], j["id"], f"{j['casa']} x {j['fora']}", nome_liga, f"{j['data']} {j['hora']}", m, o,
                                   melhor, casa, round(meio, 2), len(d["odds"]),
                                   "" if d["justa"] is None else round(100 * d["justa"], 1),
                                   "" if ph is None else round(100 * ph, 1),
                                   "" if ph is None or d["justa"] is None else round(100 * (ph - d["justa"]), 1),
                                   foto.strftime("%Y-%m-%d %H:%M") if foto else agora[:16], origem, "", ""])
    except LimiteAtingido as e:
        print("Parando:", e)
    if pl:
        pl.anexar(PLANILHAS["fichas"], fichas)
        pl.anexar(PLANILHAS["opcoes"], linhas)
    print(f"{a.dia}: jogos principais={len(jogos)} | fichas novas={len(fichas)} | opções novas={len(linhas)} | chamadas={api.chamadas}")
    return fichas, linhas


if __name__ == "__main__":
    main()
