#!/usr/bin/env python3
"""Coleta do Laboratório Sombra (modo sombra).

Lê a API-Football e grava nas planilhas próprias do laboratório. Não toca no V1,
no Render, no Telegram nem na planilha Historico_Sinais_Robo.

Uso:
  python run.py                                   # jogos de hoje (Brasília)
  python run.py --dia 2026-12-22                  # um dia específico
  python run.py --dia 2026-12-22 --seco --ciclos 1 --max-chamadas 10
        # teste: não grava nada no Sheets; mostra o que seria gravado

Segredos (variáveis de ambiente): API_FOOTBALL_KEY e, fora do modo --seco, GOOGLE_SA_JSON.
"""
import argparse
import os
import sys
import time
from datetime import datetime, timedelta

from config import (BRT, CICLO_SEG, ENCERRADOS, FINAIS, JANELA_ESCALACAO,
                    JANELA_ODDS, LIGAS_PRINCIPAIS, MAX_TENTATIVAS_ESTATISTICAS, PASSO_ODDS,
                    PLANILHAS)
from apifootball import ApiFootball, ErroAPI, LimiteAtingido
from sheets import ErroPlanilha, Planilhas
import escalacao as esc
import fechamento as odd


def checar_segredos(seco):
    if not os.environ.get("API_FOOTBALL_KEY"):
        sys.exit("ERRO: segredo API_FOOTBALL_KEY não encontrado. Cadastre em "
                 "Settings > Secrets and variables > Actions.")
    if not seco and not os.environ.get("GOOGLE_SA_JSON"):
        sys.exit("ERRO: segredo GOOGLE_SA_JSON não encontrado. Cadastre em "
                 "Settings > Secrets and variables > Actions.")


def rodar(dia, api, pl, ids_filtro, max_ciclos, ids_dia, totais, fim=None):
    """Laço principal: consulta a lista do dia a cada ciclo e faz o que estiver na janela.

    ids_dia e totais são preenchidos em place, para sobreviver a uma interrupção.
    """
    ch_esc = ch_est = ch_odd = set()
    versao_odd = {}   # jogo -> última atualização da API já gravada
    if pl:
        ch_esc = set(esc.chaves(pl.iniciar(PLANILHAS["escalacao"], esc.ESC_COLS)))
        ch_est = set(esc.chaves_estatisticas(pl.iniciar(PLANILHAS["estatisticas"], esc.EST_COLS)))
        gravadas = pl.iniciar(PLANILHAS["odds"], odd.CAMPOS)
        ch_odd = set(odd.chaves(gravadas))
        versao_odd = odd.versoes(gravadas)

    esc_ok, esc_tentou_fim = set(), set()
    est_ok, est_tent = set(), {}
    odd_vista = {}
    ciclo = 0

    while True:
        ciclo += 1
        agora = datetime.now(BRT)
        jogos = [esc.info_jogo(f) for f in api.get("/fixtures", {"date": dia, "timezone": "America/Sao_Paulo"})]
        if ids_filtro:
            jogos = [j for j in jogos if j["id"] in ids_filtro]
        else:
            jogos = [j for j in jogos if j["liga_id"] in LIGAS_PRINCIPAIS]
        ids_dia |= {j["id"] for j in jogos}
        if not jogos:
            print(f"Nenhum jogo de campeonato principal em {dia}. Nada a fazer.")
            break

        lote_esc, lote_est, lote_odd = [], [], []
        coleta = esc.agora_txt()
        for j in jogos:
            fid, ini, st = j["id"], j["inicio"], j["status"]

            # 1) Escalação: a partir de 60 min antes; para jogo já encerrado, tenta uma vez
            if (fid not in esc_ok and fid not in esc_tentou_fim
                    and (st in FINAIS or st not in ENCERRADOS) and agora >= ini - JANELA_ESCALACAO):
                if st in FINAIS:
                    esc_tentou_fim.add(fid)
                resp = api.get("/fixtures/lineups", {"fixture": fid})
                novas = [l for l in esc.linhas_escalacao(j, resp, coleta) if (l[0], l[3]) not in ch_esc]
                if resp:
                    esc_ok.add(fid)
                for l in novas:
                    ch_esc.add((l[0], l[3]))
                lote_esc += novas

            # 2) Estatísticas de jogadores: depois do apito final, com algumas tentativas
            if (st in FINAIS and fid not in est_ok
                    and est_tent.get(fid, 0) < MAX_TENTATIVAS_ESTATISTICAS):
                est_tent[fid] = est_tent.get(fid, 0) + 1
                resp = api.get("/fixtures/players", {"fixture": fid})
                novas = [l for l in esc.linhas_jogadores(j, resp, coleta) if (l[0], l[3]) not in ch_est]
                if resp:
                    est_ok.add(fid)
                for l in novas:
                    ch_est.add((l[0], l[3]))
                lote_est += novas

            # 3) Odds: pergunta a cada 10 min e só grava quando a API trouxe odd nova
            if st == "NS" and ini - JANELA_ODDS <= agora < ini:
                if fid not in odd_vista or agora - odd_vista[fid] >= PASSO_ODDS:
                    odd_vista[fid] = agora
                    resp = api.get("/odds", {"fixture": fid})
                    if resp and resp[0].get("update") != versao_odd.get(fid):
                        versao_odd[fid] = resp[0].get("update")
                        linhas = odd.extrair_linhas(resp[0], ini, agora, fid, j["liga"])
                        novas = [l for l in linhas if odd.chave_linha(l) not in ch_odd]
                        for l in novas:
                            ch_odd.add(odd.chave_linha(l))
                        lote_odd += novas

        print(f"[ciclo {ciclo}] {agora:%H:%M} | jogos={len(jogos)} | chamadas={api.chamadas} "
              f"| novas: escalação={len(lote_esc)} estatísticas={len(lote_est)} odds={len(lote_odd)}")

        if pl:
            pl.anexar(PLANILHAS["escalacao"], lote_esc)
            pl.anexar(PLANILHAS["estatisticas"], lote_est)
            pl.anexar(PLANILHAS["odds"], lote_odd)
        totais["escalacao"] = totais.get("escalacao", 0) + len(lote_esc)
        totais["estatisticas"] = totais.get("estatisticas", 0) + len(lote_est)
        totais["odds"] = totais.get("odds", 0) + len(lote_odd)

        abertos = [j for j in jogos if j["status"] not in ENCERRADOS]
        pendentes_est = [j for j in jogos if j["status"] in FINAIS and j["id"] not in est_ok
                         and est_tent.get(j["id"], 0) < MAX_TENTATIVAS_ESTATISTICAS]
        if not abertos and not pendentes_est:
            print("Todos os jogos do dia terminaram.")
            break
        if fim and not pendentes_est and all(
                j["status"] in ("NS", "TBD") and j["inicio"] - JANELA_ODDS > fim for j in abertos):
            print("Nada na janela desta rodada. A próxima rodada continua.")
            break
        if fim and datetime.now(BRT) + timedelta(seconds=CICLO_SEG) >= fim:
            print("Fim do tempo desta rodada. A próxima rodada continua.")
            break
        if max_ciclos and ciclo >= max_ciclos:
            print("Limite de ciclos desta execução atingido.")
            break
        if not api.cota_ok():
            print(f"Cota da conta abaixo de {api.restante_conta}. Parando.")
            break
        time.sleep(CICLO_SEG)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dia", default=datetime.now(BRT).strftime("%Y-%m-%d"))
    ap.add_argument("--seco", action="store_true", help="não grava no Google Sheets")
    ap.add_argument("--ciclos", type=int, default=0, help="para depois de N ciclos (0 = sem limite)")
    ap.add_argument("--max-chamadas", type=int, default=20000)
    ap.add_argument("--ids", help="filtra por IDs de jogos, separados por vírgula")
    ap.add_argument("--max-minutos", type=int, default=0, help="encerra a rodada depois de N minutos")
    a = ap.parse_args()
    fim = datetime.now(BRT) + timedelta(minutes=a.max_minutos) if a.max_minutos else None

    checar_segredos(a.seco)
    api = ApiFootball(os.environ["API_FOOTBALL_KEY"], max_chamadas=a.max_chamadas)
    pl = None
    if not a.seco:
        try:
            pl = Planilhas(os.environ["GOOGLE_SA_JSON"])
        except ErroPlanilha as e:
            sys.exit(f"ERRO: {e}")
    ids = set(a.ids.split(",")) if a.ids else None

    ids_dia, totais = set(), {}
    erro = None
    try:
        rodar(a.dia, api, pl, ids, a.ciclos, ids_dia, totais, fim)
    except LimiteAtingido as e:
        print(f"Parando: {e}.")
    except (ErroAPI, ErroPlanilha) as e:
        erro = str(e)
    finally:
        if pl and ids_dia:
            try:
                valores = pl.ler(PLANILHAS["odds"])
                atualizacoes = odd.marcar_ultima(valores, ids_dia)
                pl.atualizar_celulas(PLANILHAS["odds"], atualizacoes)
                print(f"Marcação da última foto: {len(atualizacoes)} células atualizadas.")
            except ErroPlanilha as e:
                erro = erro or str(e)

    rotulo = "gravadas" if pl else "que seriam gravadas (modo seco, nada foi enviado)"
    print(f"Resumo: chamadas usadas={api.chamadas} | cota restante da conta={api.restante_conta} | "
          f"linhas {rotulo}={totais}")
    if erro:
        sys.exit(f"ERRO: {erro}")


if __name__ == "__main__":
    main()
