"""Gravação no Google Sheets com a conta de serviço (segredo GOOGLE_SA_JSON).

Tudo em lote: uma escrita por planilha por ciclo. A conta de serviço só deve ter
acesso à pasta "Laboratório".
"""
import json
import time

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

BASE = "https://sheets.googleapis.com/v4/spreadsheets"
ESCOPOS = ["https://www.googleapis.com/auth/spreadsheets"]


class ErroPlanilha(RuntimeError):
    pass


class Planilhas:
    def __init__(self, sa_json_texto):
        try:
            info = json.loads(sa_json_texto)
            creds = service_account.Credentials.from_service_account_info(info, scopes=ESCOPOS)
        except Exception:
            # Não mostra o conteúdo do segredo, só o fato de que está inválido
            raise ErroPlanilha("segredo GOOGLE_SA_JSON inválido: não é um JSON de conta de serviço")
        self._sessao = AuthorizedSession(creds)

    def _pedir(self, metodo, url, repetir=(429, 500, 502, 503), **kw):
        for tentativa in range(5):
            r = self._sessao.request(metodo, url, timeout=180, **kw)
            if r.status_code not in repetir:
                break
            time.sleep(20 * (tentativa + 1))
        return r

    def _checar(self, r, acao):
        if r.status_code != 200:
            raise ErroPlanilha(f"Google Sheets recusou {acao} (HTTP {r.status_code})")
        return r.json()

    def ler(self, sheet_id):
        """Todas as linhas da primeira aba (lista de listas; cabeçalho incluso)."""
        r = self._pedir("GET", f"{BASE}/{sheet_id}/values/A:Z")
        return self._checar(r, "a leitura").get("values", [])

    def anexar(self, sheet_id, linhas):
        if not linhas:
            return 0
        r = self._pedir(
            "POST", f"{BASE}/{sheet_id}/values/A:Z:append", repetir=(429,),
            params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
            json={"values": linhas},
        )
        self._checar(r, "a gravação")
        return len(linhas)

    def iniciar(self, sheet_id, colunas):
        """Lê a planilha; se estiver vazia, grava o cabeçalho antes."""
        valores = self.ler(sheet_id)
        if not valores:
            self.anexar(sheet_id, [colunas])
            valores = [colunas]
        return valores

    def atualizar_celulas(self, sheet_id, atualizacoes):
        """atualizacoes: lista de (endereço, valor). Uma única escrita em lote."""
        if not atualizacoes:
            return 0
        dados = [{"range": endereco, "values": [[valor]]} for endereco, valor in atualizacoes]
        r = self._pedir(
            "POST", f"{BASE}/{sheet_id}/values:batchUpdate",
            json={"valueInputOption": "RAW", "data": dados},
        )
        self._checar(r, "a atualização em lote")
        return len(atualizacoes)
