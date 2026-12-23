#!/usr/bin/env python3
"""Confere o resultado das opções e das entradas de treino. Feito por programa, não por agente."""
import argparse
import os
from datetime import datetime, timedelta

import calculo as c
from apifootball import ApiFootball
from config import BRT, PLANILHAS
from preparar import OPCAO
from sheets import Planilhas

ENTRADA = ["Data", "ID do jogo", "Jogo", "Campeonato (ID e nome)", "Início (BRT)", "Mercado", "Opção", "Odd", "Casa",
           "Chance segundo as casas (%)", "Chance pelo histórico (%)", "Chance do agente (%)", "Motivo", "Registrada em (BRT)",
           "Resultado", "Lucro (1 unidade)", "Última odd antes do jogo (mesma casa)"]
MORTOS = {"CANC", "ABD", "AWD", "WO", "PST"}


def num(x):
    try:
        return float(str(x).replace(".", "").replace(",", ".") if "," in str(x) else x)
    except ValueError:
        return None


def pendentes(valores, i_res):
    hoje = datetime.now(BRT).strftime("%Y-%m-%d %H:%M")
    for n, l in enumerate(valores[1:], 2):
        l = l + [""] * (len(valores[0]) - len(l))
        if l[1] and not l[i_res] and l[4] < hoje:
            yield n, l


def lucro(res, odd):
    return "" if odd is None else round(odd - 1, 2) if res == "WIN" else -1 if res == "LOSS" else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-jogos", type=int, default=600)
    a = ap.parse_args()
    pl = Planilhas(os.environ["GOOGLE_SA_JSON"])
    api = ApiFootball(os.environ["API_FOOTBALL_KEY"], max_chamadas=100)
    op = pl.iniciar(PLANILHAS["opcoes"], OPCAO)
    en = pl.iniciar(PLANILHAS["entradas"], ENTRADA)
    po, pe = list(pendentes(op, 16)), list(pendentes(en, 14))
    ids = sorted({l[1] for _, l in po + pe if l[1].isdigit()})[:a.max_jogos]
    if not ids:
        print("Nada para conferir.")
        return
    ontem = (datetime.now(BRT) - timedelta(days=1)).strftime("%Y-%m-%d")
    res = {}
    for i in range(0, len(ids), 20):
        for f in api.get("/fixtures", {"ids": "-".join(ids[i:i + 20])}):
            s = f["fixture"]["status"]["short"]
            if s in ("FT", "AET", "PEN"):
                res[str(f["fixture"]["id"])] = c.resumo_jogo(f)
            elif s in MORTOS:
                res[str(f["fixture"]["id"])] = None

    def nota(l):
        r = res[l[1]]
        try:
            return "ANULADA" if r is None else c.conferir(l[5], l[6], r)
        except (ValueError, KeyError):
            return "OPÇÃO INVÁLIDA"

    at = []
    for n, l in po:
        if l[1] in res:
            x = nota(l)
            if x == "SEM DADO" and l[0] >= ontem:   # a estatística pode chegar mais tarde
                continue
            at += [(f"Q{n}", x), (f"R{n}", lucro(x, num(l[7])))]
    for i in range(0, len(at), 2000):
        pl.atualizar_celulas(PLANILHAS["opcoes"], at[i:i + 2000])
    ultimas = {}
    if any(l[1] in res for _, l in pe):
        for r in pl.ler(PLANILHAS["odds"])[1:]:
            if len(r) > 10 and r[10] == "sim":
                ultimas[(r[0], r[3], r[4], r[5])] = num(r[6])
    ae = []
    for n, l in pe:
        if l[1] in res:
            x = "INVÁLIDA (registrada depois do início)" if not l[13] or l[13] >= l[4] else nota(l)
            if x == "SEM DADO" and l[0] >= ontem:
                continue
            ae += [(f"O{n}", x), (f"P{n}", lucro(x, num(l[7])))]
            u = ultimas.get((l[1], l[5], l[6], l[8]))
            if u:
                ae.append((f"Q{n}", u))
    pl.atualizar_celulas(PLANILHAS["entradas"], ae)
    print(f"Jogos conferidos={len(res)} | opções={len(at)//2} | entradas={sum(1 for e, _ in ae if e[0] == 'O')} | chamadas={api.chamadas}")


if __name__ == "__main__":
    main()
