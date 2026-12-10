"""Parità con il calcolatore JS, inclusi tutti i piccoli casi con pareggi."""
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from misure import calcola_correlazione, ranghi_medi, calcola_correlazione_json

TIPI = ("cosine", "pearson", "spearman", "kendall_tau_b")


class TestCorrelazioni(unittest.TestCase):
    def test_definizioni(self):
        self.assertEqual(ranghi_medi([4, 1, 4, 3]), [3.5, 1, 3.5, 2])
        for tipo in TIPI:
            self.assertTrue(math.isclose(calcola_correlazione(tipo, [1, 2, 3], [1, 2, 3])["valore"], 1))
        self.assertEqual(calcola_correlazione("cosine", [1, 0], [0, 1])["valore"], 0)
        self.assertTrue(math.isclose(calcola_correlazione("pearson", [1, 2, 3], [9, 7, 5])["valore"], -1))
        self.assertTrue(math.isclose(calcola_correlazione("spearman", [1, 1, 3], [2, 2, 9])["valore"], 1))
        r = calcola_correlazione("kendall_tau_b", [1, 1, 3], [1, 2, 2])
        self.assertEqual(r["conteggiRango"], {"C": 1, "D": 0, "Tx": 1, "Ty": 1})
        self.assertEqual(r["valore"], 0.5)
        for tipo in TIPI[1:]:
            self.assertFalse(calcola_correlazione(tipo, [1, 1, 1], [1, 2, 3])["definita"])
        self.assertFalse(calcola_correlazione("cosine", [0, 0], [1, 2])["definita"])

    def test_parita(self):
        casi = []
        for n in range(1, 4):
            vettori = list(itertools.product((-1, 0, 1), repeat=n))
            for x, y in itertools.product(vettori, repeat=2):
                casi.extend([tipo, x, y, {}] for tipo in TIPI)
        rng = random.Random(20261210)
        for n in range(4, 9):
            for _ in range(40):
                x = [rng.randint(-16, 16) / 4 for _ in range(n)]
                y = [rng.randint(-16, 16) / 4 for _ in range(n)]
                casi.extend([tipo, x, y, {}] for tipo in TIPI)
        for tipo in TIPI:
            casi.extend([[tipo, [], [], {}], [tipo, [1], [1, 2], {}],
                         [tipo, [True], [0], {}]])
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
                        calcola_correlazione(*caso)
                    self.assertEqual(str(err.exception), atteso["errore"])
                    continue
                r = calcola_correlazione(*caso)
                js = atteso["risultato"]
                self.assertEqual(r.keys(), js.keys())
                for k, v in js.items():
                    if k in ("valore", "coefficiente") and v is not None:
                        self.assertTrue(math.isclose(r[k],v,rel_tol=1e-12,abs_tol=1e-12))
                    else:
                        self.assertEqual(r[k],v)

    def test_stabilita(self):
        for s in (1e-308, 1e308):
            self.assertTrue(math.isclose(calcola_correlazione("cosine",[s,s],[s,s])["valore"],1))
            self.assertTrue(math.isclose(calcola_correlazione("pearson",[-s,s],[s,-s])["valore"],-1))
        a = 1e308
        b = math.nextafter(a, math.inf)
        self.assertTrue(math.isclose(calcola_correlazione("pearson",[a,b],[0,1])["valore"],1))
        self.assertFalse(calcola_correlazione("pearson",[0.1]*3,[1,2,3])["definita"])
        r = json.loads(calcola_correlazione_json("spearman","[1,1]","[1,2]","{}"))
        self.assertTrue(r["ok"])
        self.assertIsNone(r["risultato"]["valore"])
        self.assertEqual(r["risultato"]["ranghiX"],[1.5,1.5])


if __name__ == "__main__":
    unittest.main()
