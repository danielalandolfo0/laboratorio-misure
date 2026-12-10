"""Regressione delle altre quattro misure numeriche rispetto al JS."""
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from misure import calcola_altre_numeriche, cholesky
from preprocessing import _distanza_numerica


class TestAltreMisure(unittest.TestCase):
    def test_definizioni(self):
        x, y = [1, 4], [3, 1]
        casi = [
            ("mahalanobis", {"matrice": [[2, 0], [0, 1]]}, math.sqrt(11)),
            ("canberra", {}, 1.1),
            ("bray_curtis", {}, 5/9),
            ("chi_square", {}, math.sqrt(2.8)),
            ("mahalanobis", {"matrice": [[2, 1], [1, 2]]}, math.sqrt(38/3)),
        ]
        for tipo, parametri, atteso in casi:
            self.assertTrue(math.isclose(calcola_altre_numeriche(
                tipo, x, y, parametri)["valore"], atteso, rel_tol=1e-12))
        self.assertFalse(calcola_altre_numeriche("bray_curtis", [0], [0])["definita"])

    def test_parita(self):
        rng = random.Random(20261210)
        casi = []
        for n in range(1, 6):
            for i in range(50):
                x = [rng.randint(-80, 80)/4 for _ in range(n)]
                y = x[:] if i == 0 else [rng.randint(-80, 80)/4 for _ in range(n)]
                # S = AA^T + I è definita positiva.
                A = [[rng.randint(-4, 4) for _ in range(n)] for _ in range(n)]
                S = [[sum(a*b for a,b in zip(A[j], A[k])) + (j == k)
                      for k in range(n)] for j in range(n)]
                xx, yy = [abs(v) for v in x], [abs(v) for v in y]
                if i == 1:
                    xx, yy = [0]*n, [0]*n
                casi.extend([
                    ["mahalanobis", x, y, {"matrice": S}],
                    ["canberra", x, y, {}],
                    ["bray_curtis", xx, yy, {}],
                    ["chi_square", xx, yy, {}],
                ])
        casi.extend([
            ["mahalanobis", [1, 4], [3, 1], {"matrice": [[1, 2], [0, 1]]}],
            ["mahalanobis", [1, 4], [3, 1], {"matrice": [[1, 1], [1, 1]]}],
            ["mahalanobis", [1, 4], [3, 1], {"matrice": [[1]]}],
            ["mahalanobis", [1], [2], {}],
            ["bray_curtis", [-1], [1], {}],
            ["chi_square", [-1], [1], {}],
            ["canberra", [], [], {}],
            ["canberra", [1], [1, 2], {}],
            ["canberra", [True], [0], {}],
        ])
        script = """
const M = require('./js/misure.js');
const casi = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(casi.map(args => {
  try { return {risultato:M.calcolaNumerica(...args)}; }
  catch(e) { return {errore:e.message}; }
})));
"""
        esito = subprocess.run(["node", "-e", script], cwd=ROOT, input=json.dumps(casi),
                               text=True, capture_output=True, check=True)
        attesi = json.loads(esito.stdout)
        self.assertEqual(len(attesi), len(casi))
        for caso, atteso in zip(casi, attesi):
            with self.subTest(caso=caso):
                if "errore" in atteso:
                    with self.assertRaises(ValueError) as err:
                        calcola_altre_numeriche(*caso)
                    self.assertEqual(str(err.exception), atteso["errore"])
                    continue
                r = calcola_altre_numeriche(*caso)
                js = atteso["risultato"]
                self.assertEqual(r.keys(), js.keys())
                for k, v in js.items():
                    if k in ("scarti", "contributi"):
                        self.assertEqual(len(r[k]), len(v))
                        for a,b in zip(r[k],v):
                            self.assertTrue(math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12))
                    elif k in ("valore","distanza") and v is not None:
                        self.assertTrue(math.isclose(r[k],v,rel_tol=1e-12,abs_tol=1e-12))
                    else:
                        self.assertEqual(r[k],v)
                tipo,x,y,parametri = caso
                L = cholesky(parametri["matrice"],len(x)) if tipo=="mahalanobis" else None
                csv = _distanza_numerica(x,y,tipo,parametri,L)
                if csv is None:
                    self.assertIsNone(r["valore"])
                else:
                    self.assertTrue(math.isclose(r["valore"],csv,rel_tol=1e-12,abs_tol=1e-12))

    def test_stabilita(self):
        self.assertEqual(calcola_altre_numeriche("canberra",[1e308],[-1e308])["valore"],1)
        self.assertEqual(calcola_altre_numeriche("bray_curtis",[1e308,1e308],[0,0])["valore"],1)
        self.assertTrue(math.isclose(calcola_altre_numeriche(
            "chi_square",[1e308,1e308],[0,0])["valore"], math.sqrt(2)*1e154,rel_tol=1e-12))


if __name__ == "__main__":
    unittest.main()
