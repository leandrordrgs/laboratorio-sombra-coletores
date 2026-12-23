#!/usr/bin/env python3
"""Junta as duas partes de "Estatísticas de jogadores" numa planilha só.

Script manual, separado da rotina diária (coleta.yml não é alterado).
As duas partes são só LIDAS. A planilha nova é criada na pasta "Laboratório".

Modos:
  --modo conferir   só lê as duas partes e mostra os totais (não cria nada)
  --modo juntar     lê, confere os totais, cria a planilha nova, grava em lotes,
                    relê a planilha nova e compara linha a linha com o que foi gravado

Segredo (variável de ambiente): GOOGLE_SA_JSON (conta de serviço). Nunca é impresso.
"""
import argparse
import json
import os
import sys
import time

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

PARTES = {
    "parte_1": "1NvAAvqFIP1dVqDEPs-AQphYIcLx3SwGdIYoH7p4cBv4",
    "parte_2": "1zQ96sdMQhGBAhgmwUV7_MeCQ5igGj5ZsnHCcVXLN7Jo",
}
PASTA_LABORATORIO = "1sB6Kflxp1BYIRmBJV2WnPip4Lg6n4WIw"
NOME_NOVA = "Laboratório - Estatísticas de jogadores (completo)"
ABA = "Estatísticas de jogadores"
COLUNAS = [
    "ID do jogo", "Data", "Time", "Jogador (ID e nome)", "Minutos", "Nota", "Gols", "Assistências",
    "Chutes", "Chutes no gol", "Passes", "Passes decisivos", "Desarmes", "Faltas",
    "Cartões amarelos", "Cartões vermelhos", "Defesas", "Hora da coleta",
]
N_COLUNAS = len(COLUNAS)
LINHAS_ESPERADAS = 88875
JOGOS_ESPERADOS = 2106
LOTE = 5000
PAUSA_SEG = 1.1          # ~55 chamadas por minuto, abaixo do limite de ~60
TENTATIVAS = 4
REGISTRO_PADRAO = "registro_juncao.txt"

SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE = "https://www.googleapis.com/drive/v3/files"
ESCOPOS = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


class ErroJuncao(RuntimeError):
    pass


class Cliente:
    """Chamadas ao Google com pausa entre elas e nova tentativa em caso de limite."""

    def __init__(self, sessao):
        self._s = sessao
        self._ultima = 0.0

    def chamar(self, metodo, url, acao, **kw):
        for tentativa in range(1, TENTATIVAS + 1):
            espera = PAUSA_SEG - (time.monotonic() - self._ultima)
            if espera > 0:
                time.sleep(espera)
            r = self._s.request(metodo, url, timeout=120, **kw)
            self._ultima = time.monotonic()
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503) and tentativa < TENTATIVAS:
                time.sleep(20 * tentativa)
                continue
            raise ErroJuncao(f"Google Sheets/Drive recusou {acao} (HTTP {r.status_code}){motivo(r)}")


def motivo(r):
    """Motivo que o Google devolve no erro (código e texto curto). Nunca inclui credenciais."""
    try:
        erro = r.json().get("error", {})
        razao = (erro.get("errors") or [{}])[0].get("reason", "")
        texto = str(erro.get("message", ""))[:200]
        return f" – motivo: {razao or 'não informado'}; mensagem: {texto}"
    except Exception:
        return ""


def normalizar(linha):
    """Completa a linha até N_COLUNAS (a API omite células vazias no fim da linha)."""
    if len(linha) > N_COLUNAS:
        raise ErroJuncao(f"linha com {len(linha)} colunas; o esperado é {N_COLUNAS}")
    return list(linha) + [""] * (N_COLUNAS - len(linha))


def tem_conteudo(linha):
    return any(str(c).strip() for c in linha)


def ler_parte(cli, sheet_id, nome):
    """Lê a aba inteira em blocos. Devolve (cabeçalho, linhas de dados com conteúdo)."""
    meta = cli.chamar("GET", f"{SHEETS}/{sheet_id}",
                      f"a leitura de metadados de {nome}",
                      params={"fields": "sheets.properties.title"})
    aba = meta["sheets"][0]["properties"]["title"]
    cabecalho, dados = None, []
    inicio = 1
    while True:
        fim = inicio + LOTE - 1
        bloco = cli.chamar("GET", f"{SHEETS}/{sheet_id}/values/'{aba}'!A{inicio}:{chr(64 + N_COLUNAS)}{fim}",
                           f"a leitura de {nome}", params={"valueRenderOption": "FORMATTED_VALUE"})
        linhas = bloco.get("values", [])
        for lin in linhas:
            if cabecalho is None:
                cabecalho = normalizar(lin)
                continue
            if tem_conteudo(lin):
                dados.append(normalizar(lin))
        if len(linhas) < LOTE:
            break
        inicio = fim + 1
    if cabecalho is None:
        raise ErroJuncao(f"{nome} está vazia")
    return cabecalho, dados


def totais(dados):
    return len(dados), len({linha[0] for linha in dados})


def conferir_totais(linhas, jogos):
    if linhas != LINHAS_ESPERADAS or jogos != JOGOS_ESPERADOS:
        raise ErroJuncao(
            f"totais não batem: linhas={linhas} (esperado {LINHAS_ESPERADAS}), "
            f"jogos={jogos} (esperado {JOGOS_ESPERADOS}). Nada foi criado.")


def carregar(cli):
    cabecalhos, dados_por_parte, resumo = {}, {}, {}
    for nome, sheet_id in PARTES.items():
        cab, dados = ler_parte(cli, sheet_id, nome)
        cabecalhos[nome] = cab
        dados_por_parte[nome] = dados
        resumo[nome] = totais(dados)
    for nome, cab in cabecalhos.items():
        if cab != COLUNAS:
            raise ErroJuncao(f"cabeçalho de {nome} diferente do esperado; nada foi criado")
    todos = [linha for nome in PARTES for linha in dados_por_parte[nome]]
    linhas, jogos = totais(todos)
    return todos, resumo, linhas, jogos


def juntar(cli, todos, registro, destino=None):
    if destino:
        # Planilha vazia criada por uma pessoa (dona) dentro da pasta; a conta de serviço só escreve nela.
        vazia = cli.chamar("GET", f"{SHEETS}/{destino}/values/A1:{chr(64 + N_COLUNAS)}1",
                           "a checagem de planilha vazia")
        if vazia.get("values"):
            raise ErroJuncao("a planilha de destino não está vazia; nada foi gravado")
        novo_id = destino
    else:
        # Sem destino: a conta de serviço não tem cota e não consegue criar arquivo no Drive comum.
        q = (f"name = '{NOME_NOVA}' and '{PASTA_LABORATORIO}' in parents "
             "and mimeType = 'application/vnd.google-apps.spreadsheet' and trashed = false")
        existentes = cli.chamar("GET", DRIVE, "a busca de planilha existente",
                                params={"q": q, "fields": "files(id,name)"}).get("files", [])
        if existentes:
            raise ErroJuncao("já existe planilha com esse nome na pasta; nada foi criado de novo. "
                             f"ID existente: {existentes[0]['id']}")
        nova = cli.chamar("POST", f"{DRIVE}?fields=id", "a criação da planilha",
                          json={"name": NOME_NOVA,
                                "mimeType": "application/vnd.google-apps.spreadsheet",
                                "parents": [PASTA_LABORATORIO]})
        novo_id = nova["id"]

    meta = cli.chamar("GET", f"{SHEETS}/{novo_id}", "a leitura da planilha nova",
                      params={"fields": "sheets.properties"})
    aba_id = meta["sheets"][0]["properties"]["sheetId"]
    total_com_cabecalho = len(todos) + 1
    cli.chamar("POST", f"{SHEETS}/{novo_id}:batchUpdate", "o ajuste de tamanho e nome da aba",
               json={"requests": [{"updateSheetProperties": {
                   "properties": {"sheetId": aba_id, "title": ABA,
                                  "gridProperties": {"rowCount": total_com_cabecalho,
                                                     "columnCount": N_COLUNAS}},
                   "fields": "title,gridProperties.rowCount,gridProperties.columnCount"}}]})

    tudo = [COLUNAS] + todos
    gravadas = 0
    for ini in range(0, len(tudo), LOTE):
        bloco = tudo[ini:ini + LOTE]
        a1 = ini + 1
        z1 = ini + len(bloco)
        cli.chamar("POST", f"{SHEETS}/{novo_id}/values:batchUpdate", f"a gravação do lote {a1}-{z1}",
                   json={"valueInputOption": "RAW",
                         "data": [{"range": f"'{ABA}'!A{a1}:{chr(64 + N_COLUNAS)}{z1}",
                                   "values": bloco}]})
        gravadas += len(bloco)

    # Relê a planilha nova e compara com o que foi enviado
    _, relidas = ler_parte(cli, novo_id, "planilha nova")
    if [normalizar(l) for l in relidas] != todos:
        raise ErroJuncao("a releitura da planilha nova não bate com o gravado; não declarar sucesso")
    linhas, jogos = totais(relidas)
    conferir_totais(linhas, jogos)

    url = f"https://docs.google.com/spreadsheets/d/{novo_id}/edit"
    with open(registro, "w", encoding="utf-8") as f:
        f.write("Juntar estatísticas de jogadores\n")
        f.write(f"Data da execução (UTC): {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())}\n")
        f.write(f"Linhas de dados gravadas: {gravadas - 1}\n")
        f.write(f"Linhas de dados relidas e conferidas: {linhas}\n")
        f.write(f"Jogos distintos: {jogos}\n")
        f.write(f"Planilha nova: {url}\n")
        f.write("Partes de origem: lidas, não alteradas.\n")
    return novo_id, url, linhas, jogos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["conferir", "juntar"], default="conferir")
    ap.add_argument("--registro", default=REGISTRO_PADRAO)
    ap.add_argument("--destino", default="",
                    help="ID de planilha vazia já criada na pasta Laboratório (usar quando a conta "
                         "de serviço não consegue criar arquivo)")
    a = ap.parse_args()

    segredo = os.environ.get("GOOGLE_SA_JSON")
    if not segredo:
        sys.exit("ERRO: segredo GOOGLE_SA_JSON não encontrado. Cadastre em "
                 "Settings > Secrets and variables > Actions.")
    try:
        info = json.loads(segredo)
        creds = service_account.Credentials.from_service_account_info(info, scopes=ESCOPOS)
    except Exception:
        sys.exit("ERRO: segredo GOOGLE_SA_JSON inválido (não é JSON de conta de serviço).")
    cli = Cliente(AuthorizedSession(creds))

    try:
        todos, resumo, linhas, jogos = carregar(cli)
        for nome, (l, j) in resumo.items():
            print(f"{nome}: linhas={l} jogos={j}")
        print(f"Total das duas partes: linhas={linhas} jogos={jogos}")
        conferir_totais(linhas, jogos)
        print("Totais conferem com o esperado (88.875 linhas e 2.106 jogos).")

        if a.modo == "conferir":
            print("Modo conferir: nada foi criado nem gravado.")
            return

        novo_id, url, linhas_f, jogos_f = juntar(cli, todos, a.registro, a.destino or None)
        print(f"Planilha nova criada e conferida: linhas={linhas_f} jogos={jogos_f}")
        print(f"Link: {url}")
        print(f"Registro gravado em: {a.registro}")
    except ErroJuncao as e:
        sys.exit(f"ERRO: {e}")


if __name__ == "__main__":
    main()
