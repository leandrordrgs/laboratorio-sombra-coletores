"""Contas do laboratório: médias dos times, chances e conferência de entradas. Sem rede."""
import math
import re
from statistics import mean, median

# Mercado na API -> nome na planilha
OU = {
    "goals over/under": "Gols", "goals over/under first half": "Gols 1º tempo",
    "goals over/under - second half": "Gols 2º tempo", "total - home": "Gols mandante",
    "total - away": "Gols visitante", "corners over under": "Escanteios",
    "home corners over/under": "Escanteios mandante", "away corners over/under": "Escanteios visitante",
    "cards over/under": "Cartões",
}
FECHADOS = {
    "match winner": ("Resultado", {"Home": "Casa", "Draw": "Empate", "Away": "Fora"}),
    "both teams score": ("Ambas marcam", {"Yes": "Sim", "No": "Não"}),
}
DUPLA = ("Dupla chance", {"Home/Draw": "Casa ou empate", "Home/Away": "Casa ou fora", "Draw/Away": "Empate ou fora"})
AMISTOSOS = {10, 667}


def ler_opcao(mercado_api, valor):
    """(mercado, opção) padronizados, ou None. Só linhas com meio (x.5), que não devolvem aposta."""
    m, v = mercado_api.strip().lower(), str(valor).strip()
    if m in OU:
        r = re.fullmatch(r"(Over|Under) (\d+\.5)", v)
        return (OU[m], f"{'Mais' if r[1] == 'Over' else 'Menos'} de {r[2]}") if r else None
    if m in FECHADOS and v in FECHADOS[m][1]:
        return FECHADOS[m][0], FECHADOS[m][1][v]
    if m == "double chance" and v in DUPLA[1]:
        return DUPLA[0], DUPLA[1][v]
    return None


def resumo_jogo(f):
    """Números de um jogo encerrado (tempo normal). Escanteios e cartões só sem prorrogação."""
    ft, ht = f["score"]["fulltime"], f["score"]["halftime"]
    if ft["home"] is None:
        return None
    d = {"data": f["fixture"]["date"], "casa": f["teams"]["home"]["id"], "fora": f["teams"]["away"]["id"],
         "g": (ft["home"], ft["away"]), "ht": (ht["home"], ht["away"]) if ht["home"] is not None else None,
         "esc": None, "cart": None, "chutes": None}
    st = {s["team"]["id"]: {t["type"]: t["value"] for t in s["statistics"]} for s in f.get("statistics") or []}
    a, b = st.get(d["casa"]), st.get(d["fora"])
    if a and b and f["fixture"]["status"]["short"] == "FT":
        if a.get("Corner Kicks") is not None or b.get("Corner Kicks") is not None:
            d["esc"] = (a.get("Corner Kicks") or 0, b.get("Corner Kicks") or 0)
        if a.get("Yellow Cards") is not None or b.get("Yellow Cards") is not None:
            d["cart"] = tuple((x.get("Yellow Cards") or 0) + (x.get("Red Cards") or 0) for x in (a, b))
        if a.get("Total Shots") is not None and b.get("Total Shots") is not None:
            d["chutes"] = (a["Total Shots"], b["Total Shots"])
    return d


def medias(jogos, time):
    """Médias feitas e sofridas por um time. jogos: lista de resumo_jogo."""
    out = {"n": len(jogos)}
    for k in ("g", "ht", "esc", "cart", "chutes"):
        pares = [(j[k] if j["casa"] == time else j[k][::-1]) for j in jogos if j[k]]
        out[k] = (mean(p[0] for p in pares), mean(p[1] for p in pares), len(pares)) if pares else None
    return out


def fator_mando(jogos, k):
    """Quanto o mandante faz acima da média e o visitante abaixo, medido nos próprios jogos da base."""
    pares = [j[k] for j in jogos if j[k]]
    c, f = sum(p[0] for p in pares), sum(p[1] for p in pares)
    if len(pares) < 30 or not c or not f:
        return 1.0, 1.0
    return 2 * c / (c + f), 2 * f / (c + f)


def esperado(mc, mf, k, mando=(1.0, 1.0)):
    """Quanto se espera de cada lado: média entre o que um faz e o que o outro sofre, vezes o mando de campo."""
    if not mc[k] or not mf[k] or min(mc[k][2], mf[k][2]) < 5:
        return None
    return (mc[k][0] + mf[k][1]) / 2 * mando[0], (mf[k][0] + mc[k][1]) / 2 * mando[1]


def pois(k, lam):
    return math.exp(-lam) * lam ** k / math.factorial(k)


def acima(linha, lam):
    return 1 - sum(pois(k, lam) for k in range(int(linha) + 1))


def chance(mercado, opcao, esp):
    """Chance calculada só com o histórico dos times (conta simples, serve de ponto de partida)."""
    g = esp.get("g")
    if mercado in ("Resultado", "Dupla chance", "Ambas marcam"):
        if not g:
            return None
        if mercado == "Ambas marcam":
            s = (1 - math.exp(-g[0])) * (1 - math.exp(-g[1]))
            return s if opcao == "Sim" else 1 - s
        p = [0, 0, 0]
        for i in range(13):
            for j in range(13):
                p[0 if i > j else 1 if i == j else 2] += pois(i, g[0]) * pois(j, g[1])
        return {"Casa": p[0], "Empate": p[1], "Fora": p[2], "Casa ou empate": p[0] + p[1],
                "Casa ou fora": p[0] + p[2], "Empate ou fora": p[1] + p[2]}[opcao]
    base = {"Gols": "g", "Gols mandante": "g", "Gols visitante": "g", "Gols 1º tempo": "ht", "Gols 2º tempo": "g",
            "Escanteios": "esc", "Escanteios mandante": "esc", "Escanteios visitante": "esc", "Cartões": "cart"}[mercado]
    e = esp.get(base)
    if not e:
        return None
    lam = e[0] if mercado.endswith("mandante") else e[1] if mercado.endswith("visitante") else sum(e)
    if mercado == "Gols 2º tempo":
        if not esp.get("ht"):
            return None
        lam = max(0.05, lam - sum(esp["ht"]))
    p = acima(float(opcao.split()[-1]), max(lam, 0.01))
    return p if opcao.startswith("Mais") else 1 - p


def opcoes(item):
    """{(mercado, opção): {odds:{casa:odd}, justa: chance da casa já sem a margem}}"""
    odds, justas = {}, {}
    for b in item.get("bookmakers", []):
        livro = {}
        for aposta in b.get("bets", []):
            for v in aposta.get("values", []):
                op = ler_opcao(aposta.get("name", ""), v.get("value"))
                try:
                    o = float(v["odd"])
                except (KeyError, TypeError, ValueError):
                    continue
                if op and o > 1:
                    livro[op] = o
                    odds.setdefault(op, {})[b["name"]] = o
        grupos = {}
        for m, o in livro:
            if m != "Dupla chance":
                grupos.setdefault((m, o.split()[-1] if o[:4] in ("Mais", "Meno") else ""), []).append((m, o))
        for (m, _), ops in grupos.items():
            if len(ops) == (3 if m == "Resultado" else 2):
                soma = sum(1 / livro[x] for x in ops)
                for x in ops:
                    justas.setdefault(x, []).append(1 / livro[x] / soma)
    just = {k: median(v) for k, v in justas.items()}
    for o, (x, y) in {"Casa ou empate": ("Casa", "Empate"), "Casa ou fora": ("Casa", "Fora"),
                      "Empate ou fora": ("Empate", "Fora")}.items():
        if ("Resultado", x) in just and ("Resultado", y) in just:
            just[("Dupla chance", o)] = just[("Resultado", x)] + just[("Resultado", y)]
    return {k: {"odds": v, "justa": just.get(k)} for k, v in odds.items()}


def conferir(mercado, opcao, r):
    """WIN, LOSS ou SEM DADO, a partir do resumo_jogo."""
    h, a = r["g"]
    if mercado in ("Resultado", "Dupla chance"):
        lado = "casa" if h > a else "fora" if a > h else "empate"
        return "WIN" if lado in opcao.lower().split(" ou ") else "LOSS"
    if mercado == "Ambas marcam":
        return "WIN" if (h > 0 and a > 0) == (opcao == "Sim") else "LOSS"
    if mercado in ("Gols 1º tempo", "Gols 2º tempo"):
        if not r["ht"]:
            return "SEM DADO"
        par = r["ht"] if "1º" in mercado else (h - r["ht"][0], a - r["ht"][1])
    else:
        par = r["esc"] if mercado.startswith("Escanteios") else r["cart"] if mercado == "Cartões" else r["g"]
    if not par:
        return "SEM DADO"
    total = par[0] if mercado.endswith("mandante") else par[1] if mercado.endswith("visitante") else sum(par)
    return "WIN" if (total > float(opcao.split()[-1])) == opcao.startswith("Mais") else "LOSS"
