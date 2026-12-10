"""Test di regressione Python/JavaScript sulle misure binarie.

Eseguibile con python3 test/test_misure_binarie.py dalla radice.
Non richiede pacchetti esterni: Node serve come oracolo di regressione.
"""
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from misure import calcola_binaria, conteggi_binari


class TestMisureBinarie(unittest.TestCase):
    def test_definizioni(self):
        x, y = [1, 1, 0, 0], [1, 0, 1, 0]
        self.assertEqual(conteggi_binari(x, y),
                         {"n11": 1, "n10": 1, "n01": 1, "n00": 1})
        attesi = {
            "hamming": 1/2, "rogers_tanimoto": 2/3,
            "sokal_sneath_sym": 1/3, "jaccard": 2/3,
            "sokal_sneath_asym": 4/5, "dice": 1/2,
            "ochiai": 1/2, "russell_rao": 3/4,
        }
        for tipo, atteso in attesi.items():
            self.assertAlmostEqual(calcola_binaria(tipo, x, y)["valore"], atteso)
        self.assertAlmostEqual(
            calcola_binaria("weighted_binary", x, y,
                            {"lambda": 2, "mu": 1, "nu": 3})["valore"], 1/3)

    def test_parita_con_javascript(self):
        tipi = ("hamming", "rogers_tanimoto", "sokal_sneath_sym", "jaccard",
                "sokal_sneath_asym", "dice", "ochiai", "russell_rao")
        pesi = [(2, 1, 3), (0, 0, 0), (0, 1, 0), (0.25, 1.5, 2.75)]
        casi = []
        for n in range(1, 5):
            vettori = list(itertools.product((0, 1), repeat=n))
            for x, y in itertools.product(vettori, repeat=2):
                casi.extend([tipo, x, y, {}] for tipo in tipi)
                casi.extend(
                    ["weighted_binary", x, y, dict(zip(("lambda", "mu", "nu"), w))]
                    for w in pesi
                )
        casi.extend([
            ["hamming", [], [], {}],
            ["hamming", [0], [0, 1], {}],
            ["jaccard", [0, 2], [1, 0], {}],
            ["jaccard", [True], [0], {}],
            ["jaccard", ["1"], [0], {}],
            ["weighted_binary", [1], [1], {"lambda": -1, "mu": 1, "nu": 1}],
            ["weighted_binary", [1], [1], {}],
            ["sconosciuta", [0], [1], {}],
        ])
        programma = """
const fs = require('node:fs');
const M = require('./js/misure.js');
const casi = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(casi.map(args => {
  try { return {risultato: M.calcolaBinaria(...args)}; }
  catch(e) { return {errore: e.message}; }
})));
"""
        esito = subprocess.run(
            ["node", "-e", programma], cwd=ROOT, input=json.dumps(casi),
            text=True, capture_output=True, check=True,
        )
        attesi = json.loads(esito.stdout)
        self.assertEqual(len(casi), len(attesi))
        for caso, atteso in zip(casi, attesi):
            with self.subTest(caso=caso):
                if "errore" in atteso:
                    with self.assertRaises(ValueError) as errore:
                        calcola_binaria(*caso)
                    self.assertEqual(str(errore.exception), atteso["errore"])
                    continue
                ottenuto = calcola_binaria(*caso)
                riferimento = atteso["risultato"]
                self.assertEqual(ottenuto.keys(), riferimento.keys())
                for k, v in riferimento.items():
                    if k in ("valore", "distanza") and v is not None:
                        self.assertTrue(math.isclose(ottenuto[k], v,
                                        rel_tol=1e-12, abs_tol=1e-12))
                    else:
                        self.assertEqual(ottenuto[k], v)


if __name__ == "__main__":
    unittest.main()
