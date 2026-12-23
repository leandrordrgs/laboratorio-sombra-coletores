#!/usr/bin/env python3
"""Conserta a coluna Formação da planilha de escalação do laboratório.

Na primeira carga o Google leu "5-3-2" como data e gravou "5-3-2002". Só troca o final 200N por N.
"""
import os
import re

from config import PLANILHAS
from sheets import Planilhas

SID = PLANILHAS["escalacao"]


def consertar(f):
    return re.sub(r"^(\d)-(\d)-200(\d)$", r"\1-\2-\3", f)


if __name__ == "__main__":
    pl = Planilhas(os.environ["GOOGLE_SA_JSON"])
    linhas = pl.ler(SID)
    assert linhas[0][5] == "Formação"
    mudar = [(f"F{n}", consertar(l[5])) for n, l in enumerate(linhas[1:], 2)
             if len(l) > 5 and consertar(l[5]) != l[5]]
    print("linhas:", len(linhas) - 1, "| a corrigir:", len(mudar))
    for i in range(0, len(mudar), 1000):
        pl.atualizar_celulas(SID, mudar[i:i + 1000])
    depois = pl.ler(SID)
    ruins = sum(1 for l in depois[1:] if len(l) > 5 and re.search(r"-\d{4}$", l[5]))
    soma = sum(1 for l in depois[1:] if len(l) > 5 and l[5] and sum(map(int, re.findall(r"\d", l[5]))) != 10)
    iguais = all(a[:5] + a[6:] == b[:5] + b[6:] for a, b in zip(linhas, depois))
    print("restantes erradas:", ruins, "| formações que não somam 10:", soma, "| demais colunas iguais:", iguais)
    assert ruins == 0 and iguais and len(linhas) == len(depois)
