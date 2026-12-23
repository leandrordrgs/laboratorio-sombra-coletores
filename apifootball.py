"""Cliente mínimo da API-Football.

A chave entra só pelo cabeçalho da requisição, vinda da variável de ambiente
API_FOOTBALL_KEY. Ela nunca é impressa e não aparece em mensagens de erro.
"""
import time

import requests

from config import API_BASE, PISO_COTA, TETO_LAB


class ErroAPI(RuntimeError):
    pass


class LimiteAtingido(RuntimeError):
    pass


class ApiFootball:
    def __init__(self, chave, max_chamadas=TETO_LAB):
        self._sessao = requests.Session()
        self._sessao.headers["x-apisports-key"] = chave
        self.max_chamadas = min(max_chamadas, TETO_LAB)
        self.chamadas = 0
        self.restante_conta = None  # cota restante do dia da conta (cabeçalho da API)

    def get(self, caminho, params=None):
        if self.chamadas >= self.max_chamadas:
            raise LimiteAtingido(f"limite de {self.max_chamadas} chamadas desta rodada atingido")
        for tentativa in range(4):
            try:
                r = self._sessao.get(API_BASE + caminho, params=params, timeout=60)
            except requests.RequestException:
                r = None
            self.chamadas += 1
            if r is not None and r.status_code != 429 and r.status_code < 500:
                break
            time.sleep(15 * (tentativa + 1))
        if r is None:
            raise ErroAPI(f"sem resposta da API em {caminho}")
        cabecalho = r.headers.get("x-ratelimit-requests-remaining")
        if cabecalho is not None and cabecalho.isdigit():
            self.restante_conta = int(cabecalho)
        if r.status_code != 200:
            raise ErroAPI(f"HTTP {r.status_code} em {caminho}")
        dados = r.json()
        if dados.get("errors"):
            raise ErroAPI(f"erro da API em {caminho}: {dados['errors']}")
        return dados.get("response", [])

    def cota_ok(self):
        return self.restante_conta is None or self.restante_conta >= PISO_COTA
