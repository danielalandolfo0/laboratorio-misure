"""Parità delle distanze tra stringhe, incluse tutte le celle delle matrici."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from misure import calcola_stringa, calcola_stringa_json

TIPI = ("string_hamming", "string_hamming_normalized", "levenshtein",
        "levenshtein_normalized", "damerau_levenshtein")


class TestStringhe(unittest.TestCase):
    def test_definizioni(self):
        for tipo, x, y, valore in [
            ("string_hamming", "ABC", "ADC", 1),
            ("string_hamming_normalized", "ABC", "ADC", 1/3),
            ("levenshtein", "kitten", "sitting", 3),
            ("levenshtein_normalized", "kitten", "sitting", 3/7),
            ("damerau_levenshtein", "CA", "ABC", 2),
            ("damerau_levenshtein", "CA", "AC", 1),
            ("string_hamming", "", "", 0),
            ("levenshtein", "", "abc", 3),
            ("damerau_levenshtein", "", "", 0),
            ("string_hamming", "😀a", "😀A", 1),
        ]:
            with self.subTest(tipo=tipo, x=x, y=y):
                self.assertEqual(calcola_stringa(tipo,x,y)["valore"],valore)
        r = calcola_stringa("levenshtein","ab","ac")
        self.assertEqual(r["matrice"],[[0,1,2],[1,0,1],[2,1,1]])
        # La normalizzazione Unicode non deve essere implicita.
        self.assertEqual(calcola_stringa("levenshtein","é","e\u0301")["valore"],2)
        r = json.loads(calcola_stringa_json("string_hamming",'["😀"," "]','["😀","A"]',"{}"))
        self.assertTrue(r["ok"])
        self.assertEqual(r["risultato"]["simboliX"],["😀"," "])

    def test_parita(self):
        parole = ["".join(s) for n in range(4)
                  for s in itertools.product("ABC",repeat=n)]
        casi = [[tipo,x,y] for x,y in itertools.product(parole,repeat=2)
                for tipo in TIPI]
        extra = [
            ("kitten","sitting"), ("CA","ABC"), ("abab","baba"),
            ("A a","a A"), ("😀a","😀A"), ("é","e\u0301"),
            ("👩‍🔬","👩‍💻"), ("< &","< a"), ("\tA"," A"),
            (["parola","due"],["parola","tre"]), ("","🧪"),
        ]
        casi.extend([tipo,x,y] for x,y in extra for tipo in TIPI)
        script = """
const M = require('./js/misure.js');
const casi = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(casi.map(args => {
  try { return {risultato:M.calcolaStringa(...args)}; }
  catch(e) { return {errore:e.message}; }
})));
"""
        esito = subprocess.run(["node","-e",script],cwd=ROOT,input=json.dumps(casi),
                               text=True,capture_output=True,check=True)
        attesi = json.loads(esito.stdout)
        self.assertEqual(len(attesi),len(casi))
        for caso, atteso in zip(casi,attesi):
            with self.subTest(caso=caso):
                if "errore" in atteso:
                    with self.assertRaises(ValueError) as err:
                        calcola_stringa(*caso)
                    self.assertEqual(str(err.exception),atteso["errore"])
                else:
                    self.assertEqual(calcola_stringa(*caso),atteso["risultato"])


if __name__ == "__main__":
    unittest.main()
