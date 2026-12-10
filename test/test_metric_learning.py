"""Confronti del nucleo di apprendimento con il codice JS effettivo."""
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from metric_learning import (funzione_obiettivo, proiezione_simplesso,
                             sottogradiente, ottimizza_pesi)

# Espone le funzioni private soltanto nella VM di test, senza modificare
# il codice di produzione o ricopiare le formule in JavaScript.
SCRIPT = """
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('js/metric-learning.js','utf8');
const anchor = 'window.LearningTrainer = Object.freeze({train,labels:LABELS,consistentConstraints});';
if (!source.includes(anchor)) throw new Error('Export JS non trovato');
const context = {window:{}};
vm.runInNewContext(source.replace(anchor,
  'window.LearningTrainer = {projectSimplex,objective,optimizeWeights};'), context);
const T=context.window.LearningTrainer;
const casi=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(casi.map(([nome,args])=>T[nome](...args))));
"""


class TestApprendimento(unittest.TestCase):
    def assertClose(self, a, b):
        self.assertTrue(math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10),
                        f"{a} != {b}")

    def assertVettore(self, a, b):
        self.assertEqual(len(a),len(b))
        for x,y in zip(a,b):
            self.assertClose(x,y)

    def test_definizioni(self):
        self.assertVettore(proiezione_simplesso([-1,2,2]),[0,.5,.5])
        self.assertVettore(proiezione_simplesso([0,0,0]),[1/3]*3)
        self.assertVettore(proiezione_simplesso([.1,.2,.7]),[.1,.2,.7])
        self.assertClose(funzione_obiettivo([.75,.25],[[-1,1],[.2,.6]]),.17625)
        # Seconda hinge attiva, prima inattiva.
        self.assertVettore(sottogradiente([.75,.25],[[-1,1],[.2,.6]]),[.105,.295])
        # Alla soglia gamma + w·delta = 0 si usa il sottogradiente zero.
        self.assertVettore(sottogradiente([.5,.5],[[0,0]],0,0),[0,0])
        self.assertEqual(ottimizza_pesi([],1)["weights"],[1])
        self.assertVettore(ottimizza_pesi([],3)["weights"],[1/3]*3)
        # In questo caso il minimo esatto è al margine w_1=.525.
        r=ottimizza_pesi([[-1,1]],2)
        self.assertLess(abs(r["weights"][0]-.525),.01)
        self.assertClose(r["objective"],funzione_obiettivo(r["weights"],[[-1,1]]))

    def test_parita(self):
        rng=random.Random(20261210)
        casi=[]
        for n in range(1,9):
            for _ in range(20):
                v=[rng.randint(-80,80)/16 for _ in range(n)]
                casi.append(("projectSimplex",[v]))
            for k in (0,1,2,5,20):
                deltas=[[rng.randint(-16,16)/16 for _ in range(n)] for _ in range(k)]
                w=proiezione_simplesso([rng.random() for _ in range(n)])
                for gamma,lambda_ in ((.05,.01),(0,0),(.125,.1)):
                    casi.append(("objective",[w,deltas,gamma,lambda_]))
                    casi.append(("optimizeWeights",[deltas,n,gamma,lambda_]))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps(casi),
                             text=True,capture_output=True,check=True)
        attesi=json.loads(esito.stdout)
        self.assertEqual(len(casi),len(attesi))
        for (nome,args),atteso in zip(casi,attesi):
            with self.subTest(nome=nome,args=args):
                if nome=="projectSimplex":
                    r=proiezione_simplesso(*args)
                    self.assertVettore(r,atteso)
                    self.assertClose(sum(r),1)
                    self.assertTrue(all(w>=0 for w in r))
                    self.assertVettore(proiezione_simplesso(r),r)
                elif nome=="objective":
                    self.assertClose(funzione_obiettivo(*args),atteso)
                else:
                    r=ottimizza_pesi(*args)
                    self.assertVettore(r["weights"],atteso["weights"])
                    self.assertClose(r["objective"],atteso["objective"])
                    self.assertClose(sum(r["weights"]),1)
                    self.assertTrue(all(w>=0 for w in r["weights"]))
                    deltas,n,gamma,lambda_=args
                    iniziale=funzione_obiettivo([1/n]*n,deltas,gamma,lambda_)
                    self.assertLessEqual(r["objective"],iniziale+1e-12)

    def test_input_invalidi(self):
        for args in (([],0), ([[1,2]],1), ([[math.nan]],1),
                     ([[1]],1,-1,.01), ([[1]],1,.05,-1)):
            with self.assertRaises(ValueError):
                ottimizza_pesi(*args)
        for v in ([],[math.inf],[math.nan]):
            with self.assertRaises(ValueError):
                proiezione_simplesso(v)


if __name__=="__main__":
    unittest.main()
