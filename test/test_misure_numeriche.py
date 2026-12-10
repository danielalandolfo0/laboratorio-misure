"""Regressione delle sei misure della famiglia di Minkowski.

Confronto con il calcolatore JS e con il motore CSV Python, più casi
di stabilità numerica che il calcolatore JS non gestiva correttamente.
"""
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from misure import calcola_minkowski
from preprocessing import _distanza_numerica


class TestMinkowski(unittest.TestCase):
    def test_definizioni(self):
        x, y = [1, 4], [3, 1]
        casi = [
            ("manhattan", {}, 5, [2, 3]),
            ("euclidean", {}, math.sqrt(13), [4, 9]),
            ("chebyshev", {}, 3, [2, 3]),
            ("minkowski", {"q": 3}, 35 ** (1/3), [8, 27]),
            ("weighted_minkowski", {"q": 2, "pesi": [2, 1]}, math.sqrt(17), [8, 9]),
            ("standardized_euclidean", {"scale": [2, 3]}, math.sqrt(2), [1, 1]),
        ]
        for tipo, parametri, valore, contributi in casi:
            r = calcola_minkowski(tipo, x, y, parametri)
            self.assertTrue(math.isclose(r["valore"], valore, rel_tol=1e-12))
            self.assertEqual(r["scarti"], [2, 3])
            self.assertEqual(r["contributi"], contributi)

    def test_parita(self):
        rng = random.Random(20261210)
        casi = []
        for n in range(1, 6):
            for i in range(40):
                x = [rng.randint(-100, 100) / 4 for _ in range(n)]
                y = x[:] if i == 0 else [rng.randint(-100, 100) / 4 for _ in range(n)]
                q = rng.choice([1, 1.5, 2, 3, 4.5, 10])
                pesi = [rng.randint(1, 20) / 4 for _ in range(n)]
                scale = [rng.randint(1, 20) / 4 for _ in range(n)]
                casi.extend([
                    ["manhattan", x, y, {}],
                    ["euclidean", x, y, {}],
                    ["chebyshev", x, y, {}],
                    ["minkowski", x, y, {"q": q}],
                    ["weighted_minkowski", x, y, {"q": q, "pesi": pesi}],
                    ["standardized_euclidean", x, y, {"scale": scale}],
                ])
        casi.extend([
            ["euclidean", [], [], {}],
            ["euclidean", [1], [1, 2], {}],
            ["euclidean", [True], [0], {}],
            ["minkowski", [1], [2], {"q": 0.5}],
            ["minkowski", [1], [2], {}],
            ["weighted_minkowski", [1], [2], {"q": 2, "pesi": [0]}],
            ["weighted_minkowski", [1], [2], {"q": 2, "pesi": [1, 2]}],
            ["weighted_minkowski", [1], [2], {"q": 0.5, "pesi": [1]}],
            ["standardized_euclidean", [1], [2], {"scale": [-1]}],
            ["standardized_euclidean", [1], [2], {}],
        ])
        programma = """
const M = require('./js/misure.js');
const casi = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(casi.map(args => {
  try { return {risultato:M.calcolaNumerica(...args)}; }
  catch(e) { return {errore:e.message}; }
})));
"""
        esito = subprocess.run(["node", "-e", programma], cwd=ROOT,
                               input=json.dumps(casi), text=True,
                               capture_output=True, check=True)
        attesi = json.loads(esito.stdout)
        self.assertEqual(len(casi), len(attesi))
        for caso, atteso in zip(casi, attesi):
            with self.subTest(caso=caso):
                if "errore" in atteso:
                    with self.assertRaises(ValueError) as err:
                        calcola_minkowski(*caso)
                    self.assertEqual(str(err.exception), atteso["errore"])
                    continue
                r = calcola_minkowski(*caso)
                js = atteso["risultato"]
                self.assertEqual(r.keys(), js.keys())
                self.assertEqual(r["definita"], js["definita"])
                for campo in ("valore", "distanza"):
                    self.assertTrue(math.isclose(r[campo], js[campo], rel_tol=1e-12, abs_tol=1e-12))
                for campo in ("scarti", "contributi"):
                    self.assertEqual(len(r[campo]), len(js[campo]))
                    for a, b in zip(r[campo], js[campo]):
                        self.assertTrue(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12))
                tipo, x, y, parametri = caso
                csv = _distanza_numerica(x, y, tipo, parametri)
                self.assertTrue(math.isclose(r["valore"], csv, rel_tol=1e-12, abs_tol=1e-12))

    def test_stabilita(self):
        for d in (1e-200, 1e154):
            x, y = [0.0, 0.0], [d, d]
            valore = calcola_minkowski("euclidean", x, y)["valore"]
            self.assertTrue(math.isclose(valore, math.sqrt(2)*d, rel_tol=1e-12))
            valore = calcola_minkowski("minkowski", x, y, {"q": 3})["valore"]
            self.assertTrue(math.isclose(valore, 2**(1/3)*d, rel_tol=1e-12))
            valore = calcola_minkowski("weighted_minkowski", x, y,
                                      {"q": 3, "pesi": [2, 3]})["valore"]
            self.assertTrue(math.isclose(valore, 5**(1/3)*d, rel_tol=1e-12))


if __name__ == "__main__":
    unittest.main()
