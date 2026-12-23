"""Testes das regras puras (sem rede e sem planilha)."""
import os
import sys
import unittest
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import BRT  # noqa: E402
import escalacao as esc  # noqa: E402
import fechamento as odd  # noqa: E402

INICIO = datetime(2026, 12, 22, 21, 0, tzinfo=BRT)
AGORA = datetime(2026, 12, 22, 20, 0, tzinfo=BRT)


class TestEscalacao(unittest.TestCase):
    def test_linhas_escalacao(self):
        info = {"id": "1", "data": "2026-12-22", "hora": "21:00", "liga_id": 71,
                "liga": "Serie A"}
        resp = [{"team": {"name": "Time A"}, "coach": {"name": "Técnico"}, "formation": "4-3-3",
                 "startXI": [{"player": {"name": "Jogador 1"}}, {"player": {"name": "Jogador 2"}}],
                 "substitutes": [{"player": {"name": "Reserva"}}]}]
        linhas = esc.linhas_escalacao(info, resp, "agora")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0][0], "1")
        self.assertEqual(linhas[0][3], "Time A")
        self.assertEqual(linhas[0][6], "Jogador 1 | Jogador 2")
        self.assertEqual(linhas[0][7], "Reserva")

    def test_linhas_jogadores_com_campos_vazios(self):
        info = {"id": "1", "data": "2026-12-22"}
        resp = [{"team": {"name": "Time A"}, "players": [
            {"player": {"id": 9, "name": "Atacante"},
             "statistics": [{"games": {"minutes": 90, "rating": "7.5"}, "goals": {"total": 1},
                             "shots": {}, "cards": {"yellow": 1}}]}]}]
        linhas = esc.linhas_jogadores(info, resp, "agora")
        self.assertEqual(linhas[0][3], "9 - Atacante")
        self.assertEqual(linhas[0][4], 90)
        self.assertEqual(linhas[0][6], 1)
        self.assertEqual(linhas[0][8], "")          # chutes ausentes viram vazio, não erro
        self.assertEqual(linhas[0][14], 1)

    def test_chaves_ignoram_cabecalho(self):
        valores = [esc.ESC_COLS, ["1", "x", "y", "Time A"]]
        self.assertEqual(esc.chaves(valores), {("1", "Time A")})


class TestOdds(unittest.TestCase):
    def _item(self):
        return {"update": "2026-12-22T20:00:00+00:00", "bookmakers": [
            {"name": "Casa X", "bets": [
                {"name": "Match Winner", "values": [{"value": "Home", "odd": "2.10"}]},
                {"name": "Goals Over/Under", "values": [{"value": "Over 2.5", "odd": "1.90"},
                                                       {"value": "Under 2.5", "odd": "x"}]},
                {"name": "Algo que não interessa", "values": [{"value": "a", "odd": "1.5"}]},
            ]}]}

    def test_extrair_linhas_filtra_mercados_e_odd_invalida(self):
        linhas = odd.extrair_linhas(self._item(), INICIO, AGORA, "1", "Liga")
        mercados = [l[3] for l in linhas]
        self.assertEqual(mercados, ["Resultado", "Gols"])
        self.assertEqual(linhas[1][6], 1.9)         # número, não texto
        self.assertEqual(linhas[0][8], 60)          # 60 min antes do início
        self.assertEqual(len(linhas[0]), len(odd.CAMPOS))

    def test_marcar_ultima_escolhe_a_foto_mais_recente_antes_do_inicio(self):
        cab = list(odd.CAMPOS)
        def linha(foto, ult=""):
            return ["1", "2026-12-22 21:00", "Liga", "Gols", "Over 2.5", "Casa X", "1,9",
                    foto, "60", "upd", ult]
        valores = [cab, linha("2026-12-22 20:00:00"), linha("2026-12-22 20:50:00"),
                   linha("2026-12-22 21:05:00")]  # depois do início não conta
        atualizacoes = odd.marcar_ultima(valores, {"1"})
        self.assertIn(("K3", "sim"), atualizacoes)
        self.assertIn(("K2", "não"), atualizacoes)
        self.assertIn(("K4", "não"), atualizacoes)

    def test_marcar_ultima_nao_repete_celula_ja_certa(self):
        cab = list(odd.CAMPOS)
        valores = [cab, ["1", "2026-12-22 21:00", "Liga", "Gols", "Over 2.5", "Casa X", "1,9",
                         "2026-12-22 20:50:00", "10", "upd", "sim"]]
        self.assertEqual(odd.marcar_ultima(valores, {"1"}), [])

    def test_chaves_de_foto(self):
        cab = list(odd.CAMPOS)
        l = ["1", "2026-12-22 21:00", "Liga", "Gols", "Over 2.5", "Casa X", "1,9",
             "2026-12-22 20:50:00", "10", "upd", ""]
        self.assertEqual(odd.chaves([cab, l]), {("1", "2026-12-22 20:50", "Gols", "Over 2.5", "Casa X")})


class TestMarcos(unittest.TestCase):
    def test_marcos_de_odds(self):
        from datetime import datetime, timedelta
        from config import BRT
        from fechamento import marco_atual
        ini = datetime(2026, 12, 26, 12, 0, tzinfo=BRT)
        for faltam, marco in [(181, None), (180, 180), (121, 180), (120, 120), (59, 60), (12, 30), (10, 10), (1, 10), (0, None)]:
            self.assertEqual(marco_atual(ini, ini - timedelta(minutes=faltam)), marco)


class TestCalculo(unittest.TestCase):
    R = {"g": (2, 1), "ht": (1, 0), "esc": (6, 3), "cart": (2, 3)}

    def test_conferir(self):
        import calculo as c
        casos = {("Resultado", "Casa"): "WIN", ("Resultado", "Empate"): "LOSS", ("Dupla chance", "Empate ou fora"): "LOSS",
                 ("Dupla chance", "Casa ou fora"): "WIN", ("Ambas marcam", "Sim"): "WIN", ("Ambas marcam", "Não"): "LOSS",
                 ("Gols", "Mais de 2.5"): "WIN", ("Gols", "Menos de 3.5"): "WIN", ("Gols 1º tempo", "Mais de 1.5"): "LOSS",
                 ("Gols 2º tempo", "Mais de 1.5"): "WIN", ("Gols mandante", "Mais de 1.5"): "WIN",
                 ("Gols visitante", "Menos de 0.5"): "LOSS", ("Escanteios", "Mais de 8.5"): "WIN",
                 ("Escanteios visitante", "Mais de 3.5"): "LOSS", ("Cartões", "Menos de 4.5"): "LOSS"}
        for (m, o), esperado in casos.items():
            self.assertEqual(c.conferir(m, o, self.R), esperado, (m, o))
        self.assertEqual(c.conferir("Escanteios", "Mais de 8.5", {**self.R, "esc": None}), "SEM DADO")

    def test_chances_somam_um(self):
        import calculo as c
        e = {"g": (1.6, 1.1), "ht": (0.7, 0.5), "esc": (5.5, 4.5), "cart": (2.0, 2.2)}
        self.assertAlmostEqual(sum(c.chance("Resultado", o, e) for o in ("Casa", "Empate", "Fora")), 1, places=4)
        for m in ("Gols", "Gols 1º tempo", "Gols 2º tempo", "Escanteios", "Cartões"):
            self.assertAlmostEqual(c.chance(m, "Mais de 2.5", e) + c.chance(m, "Menos de 2.5", e), 1)


if __name__ == "__main__":
    unittest.main()
