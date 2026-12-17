"""Confronti del nucleo di apprendimento con il codice JS effettivo."""
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import unittest
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from metric_learning import (funzione_obiettivo, proiezione_simplesso,
                             sottogradiente, ottimizza_pesi, matrice_normalizzata,
                             matrice_categoriale, vincoli_coerenti, apprendi,
                             apprendi_json, matrice_ranghi, _obiettivo, _sottogradiente,
                             cerca_configurazione, riscala_vettori, riscala_colonna,
                             parametri_riscalamento, statistiche_riscalamento,
                             statistiche_riscalamento_json, matrice_blocco_misto,
                             filtra_misure_demo, ammissibilita_demo_json)

# Espone le funzioni private soltanto nella VM di test, senza modificare
# il codice di produzione o ricopiare le formule in JavaScript.
SCRIPT = """
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('js/metric-learning-python-fallback.js','utf8');
const anchor = 'window.LearningTrainer = Object.freeze({train,labels:LABELS,consistentConstraints,filterDemoMeasures,atcPath,lcaDepth,hierarchyDistance,hierarchyMatrix});';
if (!source.includes(anchor)) throw new Error('Export JS non trovato');
const context = {window:{}};
vm.runInNewContext(source.replace(anchor,
  'window.LearningTrainer = {projectSimplex,objective,optimizeWeights,normalizedMatrix,categoryMatrix,consistentConstraints,train,scaleVectors,mixedBlockMatrix,filterDemoMeasures,atcPath,lcaDepth,hierarchyDistance,hierarchyMatrix};'), context);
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
        # Minimo analitico: L(.525,.475) = 0.0000125. Il metodo
        # originale, con passo e budget fissati, non raggiunge quel minimo.
        # Verifichiamo il gap in valore, non una precisione sui pesi
        # che il metodo non garantisce (la parità JS è testata a parte).
        minimo_esatto=funzione_obiettivo([.525,.475],[[-1,1]])
        self.assertClose(minimo_esatto,.0000125)
        self.assertGreaterEqual(r["objective"],minimo_esatto-1e-12)
        self.assertLess(r["objective"]-minimo_esatto,4e-4)
        self.assertClose(sum(r["weights"]),1)
        self.assertTrue(all(w>=0 for w in r["weights"]))
        self.assertClose(r["objective"],funzione_obiettivo(r["weights"],[[-1,1]]))

    def test_minimi_analitici_due_blocchi(self):
        # Oracolo indipendente: w=(t,1-t), t in [0,1].
        # F è quadratica a tratti. Minimo tra estremi, punti angolosi
        # della hinge e punti stazionari interni ai tratti.
        def oracle(deltas, gamma, lam):
            punti = {0.,1.}
            for a,b in deltas:
                if a != b:
                    t = -(gamma+b)/(a-b)
                    if 0 < t < 1:
                        punti.add(t)
            punti = sorted(punti)
            candidati = punti[:]
            if lam > 0:
                for lo,hi in zip(punti,punti[1:]):
                    mid = (lo+hi)/2
                    derivata = (sum(a-b for a,b in deltas
                                    if gamma+b+(a-b)*mid > 0)/len(deltas)
                                if deltas else 0.)
                    candidati.append(max(lo,min(hi,.5-derivata/(4*lam))))
            def valore(t):
                hinge = (sum(max(0.,gamma+b+(a-b)*t) for a,b in deltas)
                         /len(deltas) if deltas else 0.)
                return hinge+2*lam*(t-.5)**2
            return min((valore(t),t) for t in candidati)

        casi = [
            ([[-1,1]],.05,.01,.0000125),
            ([[1,-1],[-1,1]],.05,.01,.05),
            ([[-.25,.25],[-.5,1]],.05,.01,.0008),
            ([[0,1],[0,1]],.05,.01,.055),
            ([[-1,1]],.05,0.,0.),
            ([[.2,-.4],[-.1,.8],[.5,-.4]],.05,.01,1/6),
        ]
        for delta,gamma,lam,atteso in casi:
            minimo,t = oracle(delta,gamma,lam)
            self.assertClose(minimo,atteso)
            r = ottimizza_pesi(delta,2,gamma,lam)
            self.assertClose(sum(r["weights"]),1.)
            self.assertTrue(all(w>=0 for w in r["weights"]))
            gap = r["objective"]-minimo
            self.assertGreaterEqual(gap,-1e-12)
            # Soglia di regressione per questi sei problemi, non
            # certificato generale di convergenza né sui pesi.
            self.assertLess(gap,4e-4)
            self.assertClose(r["objective"],
                             funzione_obiettivo(r["weights"],delta,gamma,lam))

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

    def test_matrici_e_vincoli(self):
        tipi=("manhattan","euclidean","pointwise","chebyshev","minkowski",
              "mahalanobis","canberra","braycurtis","hellinger","jensen_shannon",
              "aitchison","cosine","correlation","dtw","lcss","matching","exact",
              "hamming","jaccard","gower","ordinal_steps","levenshtein")
        rng=random.Random(44)
        blocchi=[[[0,0],[0,0]],[[1,2],[2,4],[3,6]],[[1,2],[2,1]],
                 [[1,1],[2,2],[3,3]],[[0,1],[1,0],[1,1]],
                 [[-1,2],[2,-1],[0,1]]]
        for n in (3,5,8):
            for p in (1,2,3):
                blocchi.append([[rng.randint(1,15)/4 for _ in range(p)] for _ in range(n)])
                blocchi.append([[rng.randint(-8,8)/4 for _ in range(p)] for _ in range(n)])
        casi=[("normalizedMatrix",[v,tipo]) for v in blocchi for tipo in tipi]
        casi += [("normalizedMatrix",[[["rosso"],["blu"],["rosso"]],tipo])
                 for tipo in ("matching","exact","hamming")]
        casi += [("categoryMatrix",[[["A"],["B"],["C"],["A"]],
                 [{"a":"A","b":"B","s":.25},{"a":"B","b":"C","s":.5},
                  {"a":"A","b":"C","s":.75}]])]
        risposte=[{"chosen":[1,2],"excluded":3},{"chosen":[1,3],"excluded":2}]
        casi += [("consistentConstraints",[r]) for r in ([],risposte[:1],risposte,risposte*2)]
        for _ in range(30):
            rr=[]
            for _ in range(10):
                a,b,c=rng.sample(range(1,9),3)
                rr.append({"chosen":[a,b],"excluded":c})
            casi.append(("consistentConstraints",[rr]))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps(casi),
                             text=True,capture_output=True,check=True)
        for (nome,args),atteso in zip(casi,json.loads(esito.stdout)):
            with self.subTest(nome=nome,args=args):
                if nome=="consistentConstraints":
                    self.assertEqual(vincoli_coerenti(*args),atteso)
                    continue
                r=matrice_normalizzata(*args) if nome=="normalizedMatrix" else matrice_categoriale(*args)
                if atteso is None:
                    self.assertIsNone(r)
                else:
                    self.assertIsNotNone(r)
                    self.assertEqual(len(r),len(atteso))
                    for i,(a,b) in enumerate(zip(r,atteso)):
                        self.assertVettore(a,b)
                        self.assertEqual(a[i],0)
                        for j,v in enumerate(a):
                            self.assertClose(v,r[j][i])
                            self.assertTrue(0<=v<=1)
        self.assertEqual(vincoli_coerenti(risposte)["removed"],2)
        self.assertEqual(matrice_normalizzata([[0],[0]],"braycurtis"),[[0,0],[0,0]])
        self.assertEqual(matrice_normalizzata([[1,2],[2,4],[3,6]],"aitchison"),[[0]*3 for _ in range(3)])
        self.assertEqual(matrice_normalizzata([[1,2],[2,3]],"aitchison"),[[0,1],[1,0]])
        with self.assertRaisesRegex(ValueError,"Completa tutti"):
            matrice_categoriale([["A"],["B"]],[])
        with self.assertRaisesRegex(ValueError,"duplicato"):
            matrice_categoriale([["A"],["B"]],[{"a":"A","b":"B","s":.2},{"a":"B","b":"A","s":.3}])

    def test_trainer_completo(self):
        ids=[10,2,4,1,7]
        risposte=[{"chosen":[10,2],"excluded":4},{"chosen":[1,7],"excluded":2},
                  {"chosen":[10,4],"excluded":2},{"chosen":[4,7],"excluded":1}]
        numerico={"id":"n","label":"Numerico","vectors":[[1,2],[1,3],[5,1],[8,2],[9,4]],
                  "candidateMeasures":["manhattan","euclidean","canberra","cosine"]}
        categorie={"id":"c","label":"Categorie","vectors":[["A"],["A"],["B"],["C"],["C"]],
                   "candidateMeasures":["matching","custom_category"],
                   "categorySimilarities":[{"a":"A","b":"B","s":.3},
                    {"a":"A","b":"C","s":.1},{"a":"B","b":"C","s":.7}]}
        D=[[abs(i-j)/4 for j in range(5)] for i in range(5)]
        custom={"id":"m","label":"Misto","vectors":[[0]]*5,
                "candidateMeasures":["custom_block"],"precomputedMatrix":D}
        # 3^6 = 729: esercita il ramo coordinato con più partenze.
        grandi=[{**numerico,"id":str(i),"candidateMeasures":["manhattan","euclidean","chebyshev"]}
                for i in range(6)]
        casi=[{"rowIds":ids,"blocks":b,"answers":risposte} for b in
              ([numerico],[categorie],[numerico,categorie,custom],grandi)]
        casi.append({"rowIds":ids,"blocks":[numerico],"answers":risposte,"gamma":0,"lambda":0})
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,
                             input=json.dumps([("train",[c]) for c in casi]),
                             text=True,capture_output=True,check=True)
        for caso,atteso in zip(casi,json.loads(esito.stdout)):
            with self.subTest(blocchi=len(caso["blocks"])):
                r=apprendi(caso)
                self.assertEqual(r.keys(),atteso.keys())
                for k,v in atteso.items():
                    if k=="objective":
                        self.assertClose(r[k],v)
                    elif k=="blocks":
                        for a,b in zip(r[k],v):
                            self.assertClose(a["weight"],b["weight"])
                            self.assertEqual({k:v for k,v in a.items() if k!="weight"},
                                             {k:v for k,v in b.items() if k!="weight"})
                    else:
                        self.assertEqual(r[k],v)
                self.assertClose(sum(b["weight"] for b in r["blocks"]),1)
                for riga in r["rankMatrix"]:
                    self.assertEqual(sorted(riga),list(range(1,len(ids)+1)))
        self.assertEqual(matrice_ranghi([[0,0],[0,0]],[10,2]),[[1,2],[2,1]])
        self.assertTrue(json.loads(apprendi_json(json.dumps(casi[0])))["ok"])
        self.assertFalse(json.loads(apprendi_json(json.dumps({**casi[0],"answers":[]})))["ok"])

    def test_ottimizzazione_risultati_identici(self):
        # Riferimento: ciclo precedente, senza validazioni aggiuntive per
        # loss e gradiente. Usa il prodotto scalare già accelerato, per
        # una stima prudente del guadagno del solo riuso dei margini.
        def precedente(deltas, n, gamma, lambda_):
            w = [1/n]*n
            best, minimo = w[:], _obiettivo(w,deltas,gamma,lambda_)
            for t in range(1800):
                g = _sottogradiente(w,deltas,gamma,lambda_)
                eta = .18/math.sqrt(t+1)
                w = proiezione_simplesso([v-eta*x for v,x in zip(w,g)])
                L = _obiettivo(w,deltas,gamma,lambda_)
                if L < minimo:
                    best, minimo = w[:], L
            return {"weights":best,"objective":minimo}
        rng=random.Random(72)
        casi=[([[rng.uniform(-1,1) for _ in range(n)] for _ in range(m)],n,.05,.01)
              for n in (1,2,8,12) for m in (1,20,40)]
        t0=perf_counter()
        attesi=[precedente(*c) for c in casi]
        t1=perf_counter()
        risultati=[ottimizza_pesi(*c) for c in casi]
        t2=perf_counter()
        self.assertEqual(risultati,attesi)
        print(f"Benchmark sottogradiente: riferimento {t1-t0:.3f}s, ottimizzato {t2-t1:.3f}s")
        # Tempi informativi: non imporre soglie dipendenti dall'hardware.

    def test_riuso_sottogradiente(self):
        # Ciclo di riferimento della versione perf2: nessuna cache degli
        # insiemi attivi. Confronto esatto e benchmark a parità di iterazioni.
        from metric_learning import _PASSI, _somma, _prodotto_scalare, _proietta
        def precedente(deltas, n, gamma, lambda_):
            u=1/n
            w=[u]*n
            medie=[[v/len(deltas) for v in d] for d in deltas]
            def margini(w):
                return [gamma+_prodotto_scalare(w,d) for d in deltas]
            def valore(w,h):
                return _somma(max(0.0,v) for v in h)/len(deltas)+lambda_*_somma((v-u)**2 for v in w)
            h=margini(w)
            best, minimo=w[:],valore(w,h)
            for passo in _PASSI:
                g=[0.0]*n
                for v,d in zip(h,medie):
                    if v>0:
                        for r in range(n):
                            g[r]+=d[r]
                for r in range(n):
                    g[r]+=2*lambda_*(w[r]-u)
                w=_proietta([v-passo*x for v,x in zip(w,g)])
                h=margini(w)
                L=valore(w,h)
                if L<minimo:
                    best,minimo=w[:],L
            return {"weights":best,"objective":minimo}
        rng=random.Random(29)
        casi=[([[rng.uniform(-1,1) for _ in range(n)] for _ in range(m)],n,g,l)
              for n in (2,6,12) for m in (5,20,40)
              for g,l in ((.05,.01),(0,0))]
        casi.extend([([[0.0]*6]*20,6,0,0), ([[.1]*6]*20,6,.05,.01),
                     ([[-.1]*6]*20,6,.05,.01)])
        t0=perf_counter()
        attesi=[precedente(*c) for c in casi]
        t1=perf_counter()
        risultati=[ottimizza_pesi(*c) for c in casi]
        t2=perf_counter()
        self.assertEqual(risultati,attesi)
        print(f"Benchmark cache hinge: riferimento {t1-t0:.3f}s, ottimizzato {t2-t1:.3f}s")

    def test_riuso_problemi_identici(self):
        # Due misure coincidono sulle coppie osservate ma non sulle altre.
        A=[[0,.1,.4,.7],[.1,0,.8,.2],[.4,.8,0,.3],[.7,.2,.3,0]]
        B=[r[:] for r in A]
        B[0][3]=B[3][0]=.9
        C=[[0,.9,.4,.7],[.9,0,.8,.2],[.4,.8,0,.3],[.7,.2,.3,0]]
        gruppo=[{"measure":k,"matrix":D} for k,D in zip(("A","B","C"),(A,B,C))]
        vincoli=[{"left":"1:2","right":"1:3"},{"left":"1:2","right":"2:3"}]
        indici={i+1:i for i in range(4)}
        from unittest.mock import patch
        for n in (1,2,6):
            with self.subTest(n=n):
                profilo={}
                with patch("metric_learning.ottimizza_pesi",wraps=ottimizza_pesi) as opt:
                    risultato, totale=cerca_configurazione([gruppo]*n,vincoli,indici,profilo=profilo)
                self.assertEqual(totale,3**n)
                self.assertEqual(opt.call_count,profilo["ottimizzazioni_eseguite"])
                self.assertGreater(profilo["ottimizzazioni_riutilizzate"],0)
                self.assertLess(opt.call_count,profilo["configurazioni_valutate"])
                # A e B hanno stessi delta: il tie-break deve conservare A.
                # A prevale anche su C, che rende entrambi i vincoli peggiori.
                self.assertEqual(risultato["choice"],(0,)*n)
                atteso=ottimizza_pesi([[A[0][1]-A[0][2]]*n,
                                       [A[0][1]-A[1][2]]*n],n)
                self.assertEqual(risultato["weights"],atteso["weights"])
                self.assertEqual(risultato["objective"],atteso["objective"])
                if n<=2:
                    self.assertEqual(profilo["configurazioni_valutate"],3**n)
                    self.assertEqual(opt.call_count,2**n)

    def test_profilo(self):
        cfg={"rowIds":[1,2,3],"blocks":[{"id":"a","label":"A","vectors":[[0],[1],[4]],
             "candidateMeasures":["manhattan"]}],"answers":[{"chosen":[1,2],"excluded":3}]}
        r=json.loads(apprendi_json(json.dumps(cfg)))
        self.assertTrue(r["ok"])
        self.assertEqual(r["risultato"],apprendi(cfg))
        profilo=r["profilo"]
        self.assertEqual(profilo["matrici_candidate"],1)
        self.assertEqual(profilo["istanze"],3)
        for k,v in profilo.items():
            if k.endswith("_ms"):
                self.assertTrue(math.isfinite(v) and v>=0)

    def test_riscalamento_demo(self):
        valori=[1,2,3,4]
        self.assertEqual(parametri_riscalamento(valori,"minmax"),(1,3))
        self.assertEqual(parametri_riscalamento(valori,"robust"),(2.5,1.5))
        self.assertVettore(riscala_colonna(valori,"minmax"),[0,1/3,2/3,1])
        self.assertVettore(riscala_colonna(valori,"robust"),[-1,-1/3,1/3,1])
        self.assertVettore(riscala_colonna(valori,"zscore"),[(v-2.5)/math.sqrt(1.25) for v in valori])
        self.assertVettore(riscala_colonna(valori,"maxabs"),[.25,.5,.75,1])
        rng=random.Random(44)
        vettori=[[[0,0],[0,0]],[[2,-3],[2,-3]],[[1,4,0],[2,5,0],[8,6,0]],
                  [[rng.uniform(-20,20) for _ in range(3)] for _ in range(8)]]
        metodi=("none","minmax","zscore","robust","maxabs")
        casi=[(v,m) for v in vettori for m in metodi]
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,
             input=json.dumps([("scaleVectors",[v,m]) for v,m in casi]),
             text=True,capture_output=True,check=True)
        for (v,m),atteso in zip(casi,json.loads(esito.stdout)):
            for a,b in zip(riscala_vettori(v,m),atteso):
                self.assertVettore(a,b)
        cfg={"rowIds":[1,2,3,4],"blocks":[{"id":"a","label":"A","vectors":[[1,2],[3,4],[4,2],[8,9]],
             "candidateMeasures":["manhattan","euclidean"],"scaling":"robust"}],
             "answers":[{"chosen":[1,2],"excluded":3},{"chosen":[2,3],"excluded":4}]}
        b=cfg["blocks"][0]
        pre={k:v for k,v in b.items() if k!="scaling"}
        pre["vectors"]=riscala_vettori(b["vectors"],b["scaling"])
        self.assertEqual(apprendi(cfg),apprendi({**cfg,"blocks":[pre]}))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps([("train",[cfg])]),
             text=True,capture_output=True,check=True)
        js=json.loads(esito.stdout)[0]
        py=apprendi(cfg)
        self.assertEqual(py["rankMatrix"],js["rankMatrix"])
        self.assertEqual(py["blocks"][0]["measure"],js["blocks"][0]["measure"])
        for v,m in (([],"none"),([1,math.nan],"zscore"),([1],"unknown")):
            with self.assertRaises(ValueError):riscala_colonna(v,m)
        with self.assertRaises(ValueError):riscala_vettori([[1],[1,2]],"none")

    def test_statistiche_riscalamento(self):
        s=statistiche_riscalamento([1,2,3,4])
        self.assertEqual(s["media"],2.5)
        self.assertClose(s["sigma"],math.sqrt(1.25))
        self.assertEqual((s["mediana"],s["iqr"],s["minimo"],s["massimo"],s["massimoAssoluto"]),(2.5,1.5,1,4,4))
        r=json.loads(statistiche_riscalamento_json(json.dumps({"a":[1,2,3,4],"b":[-2,-2]})))
        self.assertTrue(r["ok"])
        self.assertEqual(r["risultato"]["a"],s)
        self.assertEqual(r["risultato"]["b"]["sigma"],0)
        self.assertEqual(r["risultato"]["b"]["iqr"],0)
        self.assertFalse(json.loads(statistiche_riscalamento_json('{"a":[]}'))["ok"])

    def test_blocchi_misti_prodotti(self):
        vettori=[["A",10],["B",20],["A",30]]
        componenti=[{"type":"categorical","categorySimilarities":[{"a":"A","b":"B","s":.75}]},
                    {"type":"numeric","scaling":"minmax"}]
        atteso=[[0,.375,.5],[.375,0,.375],[.5,.375,0]]
        self.assertEqual(matrice_blocco_misto(vettori,componenti),atteso)
        # Nessuna rinormalizzazione del blocco finale: il massimo vale .5.
        for metodo in ("none","minmax","zscore","robust","maxabs"):
            componenti[1]["scaling"]=metodo
            for r,a in zip(matrice_blocco_misto(vettori,componenti),atteso):
                self.assertVettore(r,a)
        componenti[1]["scaling"]="minmax"
        cfg={"rowIds":[1,2,3],"blocks":[{"id":"m","label":"Misto",
             "vectors":vettori,"components":componenti,"candidateMeasures":["custom_block"]}],
             "answers":[{"chosen":[1,2],"excluded":3}]}
        legacy={**cfg,"blocks":[{"id":"m","label":"Misto","vectors":[[0]]*3,
                    "candidateMeasures":["custom_block"],"precomputedMatrix":atteso}]}
        self.assertEqual(apprendi(cfg),apprendi(legacy))
        casi=[("mixedBlockMatrix",[vettori,componenti]),("train",[cfg])]
        for metodo in ("minmax","zscore","robust","none","maxabs"):
            for assenza in ("yes","no","unsure"):
                c={"rowIds":[1,2,3],"blocks":[{"id":"n","label":"Prezzo",
                   "vectors":[[10],[20],[30]],"scaling":metodo,
                   "productAbsence":assenza,"candidateMeasures":["manhattan","euclidean"]}],
                   "answers":[{"chosen":[1,2],"excluded":3}]}
                py=apprendi(c)
                scaled=riscala_vettori(c["blocks"][0]["vectors"],metodo)
                measures=["manhattan","euclidean"]
                if assenza!="no" and all(v[0]>=0 for v in scaled):measures+=["canberra","braycurtis"]
                old={"id":"n","label":"Prezzo","vectors":scaled,"candidateMeasures":measures}
                self.assertEqual(py,apprendi({**c,"blocks":[old]}))
                casi.append(("train",[c]))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps(casi),
             text=True,capture_output=True,check=True)
        ris=json.loads(esito.stdout)
        self.assertEqual(ris[0],atteso)
        for (_,args),js in zip(casi[1:],ris[1:]):
            py=apprendi(args[0])
            self.assertEqual(py["rankMatrix"],js["rankMatrix"])
            self.assertEqual(py["configurations"],js["configurations"])
            self.assertEqual(py["blocks"][0]["measure"],js["blocks"][0]["measure"])
            self.assertClose(py["objective"],js["objective"])
        with self.assertRaises(ValueError):matrice_blocco_misto(vettori,componenti[:1])

    def test_ammissibilita_demo(self):
        misure=["manhattan","euclidean","chebyshev","minkowski","mahalanobis",
                "canberra","braycurtis","hellinger","jensen_shannon","aitchison","cosine","correlation"]
        casi=[([[1,2],[2,1],[4,3]],2,misure,False),
              ([[1,2],[2,4],[3,6]],2,misure,False),
              ([[1,2],[2,1]],2,misure,False),
              ([[0,0],[1,2],[3,4]],2,misure,False),
              ([[-1,2],[3,4],[4,5]],2,misure,False),
              ([[1],[2],[3]],1,misure,False),
              ([],2,misure,False),
              ([],2,["hamming","jaccard"],True)]
        risultati=[filtra_misure_demo(v,m,d,b) for v,d,m,b in casi]
        self.assertEqual(risultati[0],misure)
        self.assertNotIn("mahalanobis",risultati[1])
        self.assertNotIn("mahalanobis",risultati[2])
        for m in ("aitchison","cosine","correlation"):self.assertNotIn(m,risultati[3])
        self.assertIn("hellinger",risultati[3])
        for m in ("canberra","braycurtis","hellinger","jensen_shannon","aitchison"):self.assertNotIn(m,risultati[4])
        self.assertNotIn("chebyshev",risultati[5])
        self.assertNotIn("correlation",risultati[5])
        self.assertEqual(risultati[7],["hamming","jaccard"])
        richieste=[{"vectors":v,"dimension":d,"candidateMeasures":m,"binary":b} for v,d,m,b in casi]
        self.assertEqual(json.loads(ammissibilita_demo_json(json.dumps(richieste)))["risultato"],risultati)
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,
             input=json.dumps([("filterDemoMeasures",[r]) for r in richieste]),
             text=True,capture_output=True,check=True)
        self.assertEqual(json.loads(esito.stdout),risultati)

    def test_primitive_condivise(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calcolatore
        import metric_learning as demo
        self.assertIs(csv.quantile,base.quantile_lineare)
        self.assertIs(demo.quantile_lineare,base.quantile_lineare)
        self.assertIs(csv._ranghi_medi,base.ranghi_medi)
        self.assertIs(calcolatore.ranghi_medi,base.ranghi_medi)
        self.assertIs(csv.media_dev_std,base.media_dev_std)
        self.assertIs(demo.media_dev_std,base.media_dev_std)
        self.assertIsNone(base.quantile_lineare([],0.5))
        self.assertEqual(base.quantile_lineare([7],0.25),7)
        self.assertEqual(base.quantile_lineare([1,2,3,4],0.25),1.75)
        self.assertEqual(base.ranghi_medi([5,2,2,9,5]),[3.5,1.5,1.5,5,3.5])
        self.assertEqual(base.ranghi_medi([]),[])
        for valori in ([1.,2.,3.,4.],[-5.,-5.,-5.],[1e15,1.,-1e15,0.1]):
            mu=sum(valori)/len(valori)
            sigma=math.sqrt(sum((v-mu)**2 for v in valori)/len(valori))
            self.assertEqual(base.media_dev_std(valori),(mu,sigma))
            self.assertEqual((csv.statistiche(valori)["media"],csv.statistiche(valori)["deviazione"]),(mu,sigma))
            self.assertEqual(demo.parametri_riscalamento(valori,"zscore"),base.media_dev_std(valori,demo._somma))

    def test_primitive_distanze_numeriche(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calcolatore
        self.assertIs(calcolatore._norma_pesata_stabile,base.norma_pesata_logaritmica)
        for modulo in (csv,calcolatore):
            self.assertIs(modulo.contributi_canberra,base.contributi_canberra)
            self.assertIs(modulo.rapporto_bray_curtis,base.rapporto_bray_curtis)
        for x,y in (([0.,2.,4.],[0.,3.,1.]),([1e308,1e308],[0.,1e308]),
                    ([1e-300,3e-300],[2e-300,1e-300])):
            for m in ("canberra","bray_curtis"):
                a=calcolatore.calcola_altre_numeriche(m,x,y)["valore"]
                b=csv._distanza_numerica(x,y,m,{})
                self.assertEqual(a,b)
        self.assertEqual(base.contributi_canberra([0.,-2.],[0.,2.]),[0.,1.])
        self.assertIsNone(base.rapporto_bray_curtis([0.],[0.]))
        self.assertIsNone(calcolatore.calcola_altre_numeriche("bray_curtis",[0.],[0.])["valore"])
        self.assertIsNone(csv._distanza_numerica([0.],[0.],"bray_curtis",{}))
        self.assertEqual(csv._distanza_numerica([0.],[0.],"bray_curtis",{"doppioZero":"zero"}),0.)
        for scarti in ([3.,4.],[1e150,1e-150],[1e-200,2e-200],[0.,0.]):
            for q in (1.,2.,3.,10.):
                pesi=[2.,3.]
                a=base.norma_pesata_logaritmica(scarti,q,pesi)
                self.assertEqual(a,csv._norma_minkowski_stabile(scarti,q,pesi))
                self.assertEqual(a,calcolatore.calcola_minkowski("weighted_minkowski",scarti,[0.,0.],{"q":q,"pesi":pesi})["valore"])
        self.assertTrue(math.isinf(base.norma_pesata_logaritmica([1e308],1.,[10.])))
        with self.assertRaises(ValueError):csv._norma_minkowski_stabile([1e308],1.,[10.])

    def test_primitive_stringhe(self):
        import itertools
        import matematica_base as base
        import preprocessing as csv
        import misure as calc
        for modulo in (csv,calc):
            for nome in ("discordanza_simboli","levenshtein","damerau_levenshtein"):
                self.assertIs(getattr(modulo,nome),getattr(base,nome))
        self.assertEqual(base.damerau_levenshtein("CA","ABC"),2)
        self.assertEqual(base.levenshtein("CA","ABC"),3)
        self.assertEqual(base.levenshtein("",""),0)
        self.assertEqual(base.damerau_levenshtein("",""),0)
        self.assertEqual(base.levenshtein(["a","b"],["a","c"],matrice=True),
                         [[0,1,2],[1,0,1],[2,1,1]])
        parole=[""]+["".join(v) for n in range(1,4) for v in itertools.product("ab",repeat=n)]
        parole+=["CA","ABC","è","é","🙂a","a🙂"]
        for a,b in itertools.product(parole,repeat=2):
            l=base.levenshtein(a,b)
            d=base.damerau_levenshtein(a,b)
            self.assertEqual(l,calc.matrice_levenshtein(a,b)[-1][-1])
            self.assertEqual(d,calc.matrice_damerau_levenshtein(a,b)["valore"])
            self.assertEqual(csv._levenshtein_normalizzata(a,b),l/max(len(a),len(b)) if a or b else 0)
            self.assertEqual(csv._damerau_levenshtein_normalizzata(a,b),d/max(len(a),len(b)) if a or b else 0)
            if len(a)==len(b):
                h=sum(base.discordanza_simboli(a,b))
                self.assertEqual(calc.calcola_stringa("string_hamming",a,b)["valore"],h)
                self.assertEqual(csv._hamming_normalizzata(a,b),h/len(a) if a else 0)
        with self.assertRaises(ValueError):calc.calcola_stringa("levenshtein_normalized","","")
        with self.assertRaises(ValueError):calc.calcola_stringa("string_hamming_normalized","","")
        self.assertEqual(csv._levenshtein_normalizzata("",""),0)

    def test_kendall_condiviso(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calc
        self.assertEqual(base.kendall_conteggi([1,1,2],[1,2,2]),(1,0,1,1))
        self.assertEqual(base.kendall_da_conteggi(1,0,1,1),.5)
        for x,y in (([1,1,2],[1,2,2]),([1,2,3],[3,2,1]),([1,1],[2,3])):
            self.assertEqual(csv._kendall_tau_b(x,y),calc.calcola_correlazione("kendall_tau_b",x,y)["valore"])
        self.assertEqual(base.kendall_conteggi([0.,1e-200],[0.,1e-200]),(1,0,0,0))
        # Un prodotto di scarti può arrotondarsi a zero: l'ordine no.
        for scala in (1e-200, 1e-300, 5e-324, 1e308):
            x = [0.,scala]
            for y,atteso in ((x,1.),(x[::-1],-1.)):
                self.assertEqual(csv._kendall_tau_b(x,y),atteso)
                self.assertEqual(calc.calcola_correlazione("kendall_tau_b",x,y)["valore"],atteso)
                self.assertEqual(csv._distanza_specializzata(
                    x,y,"Dissimilarità di Kendall τ-b"),(1-atteso)/2)
        self.assertEqual(csv._kendall_tau_b([-1e308,1e308],[-1e308,1e308]),1.)
        self.assertIsNone(csv._kendall_tau_b([0.,0.],[0.,1e-300]))
        self.assertAlmostEqual(csv._kendall_tau_b([0.,0.,1e-300],[0.,1e-300,1e-300]),.5)

    def test_correlazioni_condivise(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calc
        import metric_learning as demo
        self.assertIs(calc.coefficiente_pearson, base.coefficiente_pearson)
        self.assertIs(calc._coseno_stabile, base.coseno_stabile)
        self.assertIs(csv._correlazione_pearson, base.coefficiente_pearson)
        self.assertIs(csv.coseno_stabile, base.coseno_stabile)
        for x,y in (([1.,2.,3.],[2.,4.,6.]), ([1.,2.,3.],[6.,4.,2.]),
                    ([1.,1.,2.],[2.,1.,3.]), ([2.,2.,2.],[1.,2.,3.])):
            r = base.coefficiente_pearson(x,y)
            for s in (csv._correlazione_pearson(x,y), demo._correlazione(x,y)):
                if r is None:
                    self.assertIsNone(s)
                else:
                    self.assertAlmostEqual(r,s,places=14)
        self.assertAlmostEqual(base.coseno_stabile([1e-200,0.],[1e-200,0.]),1.)
        self.assertAlmostEqual(csv.coseno_stabile([1e-200,0.],[1e-200,0.]),1.)
        self.assertAlmostEqual(demo._correlazione([0.,1e-8],[0.,1e-8]),1.)
        self.assertAlmostEqual(base.coefficiente_pearson([0.,1e-8],[0.,1e-8]),1.)
        self.assertIsNone(base.coseno_stabile([0.,0.],[1.,2.]))
        rx,ry = base.ranghi_medi([1,1,3]),base.ranghi_medi([2,1,3])
        self.assertAlmostEqual(csv._correlazione_pearson(rx,ry),math.sqrt(3)/2)
        self.assertAlmostEqual(base.coefficiente_pearson(rx,ry),math.sqrt(3)/2)

    def test_correlazioni_csv_scale_estreme(self):
        import preprocessing as csv
        for scala in (5e-324,1e-200,1.,1e200,1e308):
            x = [scala,0.]
            self.assertEqual(csv._distanza_specializzata(
                x,x,"Dissimilarità coseno"),0.)
            self.assertEqual(csv._distanza_specializzata(
                x,[-scala,0.],"Dissimilarità coseno"),2.)
            self.assertEqual(csv._distanza_specializzata(
                x,[0.,scala],"Dissimilarità coseno"),1.)
            self.assertAlmostEqual(csv._correlazione_pearson(x,x),1.)
            self.assertAlmostEqual(csv._correlazione_pearson(x,x[::-1]),-1.)
            self.assertAlmostEqual(csv._distanza_specializzata(
                x,x[::-1],"Dissimilarità di Pearson"),2.)
        x = [-1e308,1e308]
        self.assertAlmostEqual(csv._correlazione_pearson(x,x),1.)
        self.assertAlmostEqual(csv._correlazione_pearson(x,x[::-1]),-1.)
        x = [1e308,math.nextafter(1e308,math.inf)]
        self.assertAlmostEqual(csv._correlazione_pearson(x,[0.,1.]),1.)
        self.assertIsNone(csv._correlazione_pearson([1e308]*3,[1.,2.,3.]))
        self.assertIsNone(csv._distanza_specializzata(
            [0.,0.],[1.,2.],"Dissimilarità coseno"))
        # Diagnostica: dati già tipizzati, senza attribuire al test la
        # stabilità del calcolo separato delle statistiche descrittive.
        colonne = {
            "a":{"statistiche":{"deviazione":1.,"iqr":1.},
                 "valoriNumerici":[-1e308,-5e307,5e307,1e308]},
            "b":{"statistiche":{"deviazione":1.,"iqr":1.},
                 "valoriNumerici":[-2.,-1.,1.,2.]},
        }
        # Il calcolo della correlazione è condiviso anche nella diagnostica;
        # il test del flusso completo resta nella suite CSV.
        self.assertAlmostEqual(csv._correlazione_pearson(
            colonne["a"]["valoriNumerici"],colonne["b"]["valoriNumerici"]),1.)

    def test_distribuzioni_condivise(self):
        import matematica_base as base
        import preprocessing as csv
        import metric_learning as demo
        for p,q in (([1.,0.],[0.,1.]), ([.2,.3,.5],[.4,.1,.5]),
                    ([0.,.5,.5],[0.,.5,.5])):
            h_csv = base.hellinger_csv(p,q)
            h_demo = base.hellinger_demo(p,q,demo._somma)
            self.assertAlmostEqual(h_csv,h_demo,places=14)
            js_csv = base.jensen_shannon_intercalata(p,q)
            js_demo = base.jensen_shannon_separata(p,q,demo._somma)
            self.assertAlmostEqual(js_csv,js_demo,places=14)
            self.assertEqual(csv._distanza_distribuzioni(p,q,"hellinger","probabilita"),h_csv)
            self.assertEqual(csv._distanza_distribuzioni(p,q,"jensen_shannon","probabilita"),
                             math.sqrt(max(0.,min(1.,js_csv/math.log(2.)))))
        self.assertEqual(base.termine_kl(0.,0.),0.)
        self.assertEqual(base.hellinger_csv([1.,0.],[0.,1.]),1.)
        self.assertAlmostEqual(base.jensen_shannon_intercalata([1.,0.],[0.,1.]),math.log(2.))
        self.assertAlmostEqual(sum(base.clr([1.,2.,4.])),0.)
        self.assertEqual(demo._clr([1.,2.,4.]),base.clr([1.,2.,4.],demo._somma))
        with self.assertRaises(ValueError):
            csv._distanza_distribuzioni([0.,0.],[1.,0.],"hellinger","masse")

    def test_sequenze_condivise(self):
        import matematica_base as base
        import preprocessing as csv
        import metric_learning as demo
        from itertools import product
        serie = [list(v) for n in range(1,4) for v in product((0.,1.),repeat=n)]
        for a in serie:
            for b in serie:
                n,m = len(a),len(b)
                D = [[0]*(m+1) for _ in range(n+1)]
                for i in range(1,n+1):
                    for j in range(1,m+1):
                        D[i][j] = (D[i-1][j-1]+1 if abs(a[i-1]-b[j-1])<=.5
                                   else max(D[i-1][j],D[i][j-1]))
                self.assertEqual(base.lunghezza_lcss(a,b,.5),D[n][m])
                self.assertEqual(demo.distanza_lcss(a,b),1-D[n][m]/min(n,m))
                self.assertEqual(csv._distanza_lcss(a,b,list(range(n)),list(range(m)),.5,10),
                                 demo.distanza_lcss(a,b))
        self.assertEqual(base.lunghezza_lcss([1.],[1.],0.,[0.],[2.],1.),0)
        self.assertEqual(base.lunghezza_lcss([1.],[1.],0.,[0.],[2.],2.),1)
        self.assertIs(demo.distanza_dtw,base.dtw_costo_totale)
        # Una cella: costo medio diviso per 1; costo totale demo diviso per 2.
        self.assertEqual(csv._distanza_dtw([0.],[2.]),2.)
        self.assertEqual(demo.distanza_dtw([0.],[2.]),1.)
        self.assertEqual(csv._distanza_dtw([0.],[2.],{"costoLocale":"quadratico"}),4.)
        self.assertEqual(csv._distanza_dtw([0.,0.],[0.,0.],{"finestra":0}),0.)

    def test_algebra_lineare_condivisa(self):
        import matematica_base as base
        import preprocessing as csv
        import metric_learning as demo
        righe = [[0.,0.],[2.,0.],[0.,2.],[2.,2.]]
        self.assertEqual(base.dispersione_centrata(righe),[[4.,0.],[0.,4.]])
        self.assertEqual(base.dispersione_centrata(righe,4),[[1.,0.],[0.,1.]])
        self.assertEqual(csv._covarianza(righe),[[4/3,0.],[0.,4/3]])
        self.assertEqual(demo.inversa_covarianza(righe),[[1.,0.],[0.,1.]])
        self.assertTrue(demo.rango_dispersione_pieno(righe))
        self.assertFalse(demo.rango_dispersione_pieno([[0.,0.],[1.,1.],[2.,2.]]))
        A = [[0.,2.],[1.,3.]]
        B = base.gauss_jordan(A,1e-12)
        self.assertEqual(B,[[-1.5,1.],[.5,0.]])
        self.assertEqual(csv._inversa_gauss_jordan(A),B)
        self.assertIsNone(base.gauss_jordan([[1.,2.],[2.,4.]],1e-12))
        self.assertIsNone(base.gauss_jordan([[1e-10]],1e-10))
        self.assertEqual(csv._inversa_gauss_jordan([[1e-11]]),[[1/1e-11]])
        self.assertIsNone(csv._inversa_gauss_jordan([]))

    def test_cholesky_condiviso(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calc
        S = [[4.,2.],[2.,5.]]
        L = [[2.,0.],[1.,2.]]
        self.assertEqual(calc.cholesky(S,2),L)
        self.assertEqual(csv._cholesky(S),L)
        for sequenziale in (True,False):
            self.assertEqual(base.fattore_cholesky(S,1e-10,sequenziale=sequenziale),L)
            self.assertEqual(base.risolvi_triangolare_inferiore(
                L,[4.,8.],sequenziale=sequenziale),[2.,3.])
            self.assertIsNone(base.fattore_cholesky([[1.,1.],[1.,1.]],1e-10,
                                                    sequenziale=sequenziale))
        with self.assertRaises(ValueError):
            calc.cholesky([[1.,2.],[0.,1.]],2)
        with self.assertRaises(ValueError):
            calc.cholesky([[1e-14]],1)
        self.assertEqual(csv._cholesky([[1e-14]]),[[1e-7]])
        # Le sottrazioni successive non sono equivalenti alla somma in floating point.
        self.assertEqual(base.residuo_prodotti(1e16,[1e16,1.],[1.,1.],2,
                                               sequenziale=True),-1.)
        self.assertEqual(base.residuo_prodotti(1e16,[1e16,1.],[1.,1.],2),0.)

    def test_binari_condivisi(self):
        import matematica_base as base
        import preprocessing as csv
        import misure as calc
        from itertools import product
        vettori = list(product((0,1), repeat=3))
        for x in vettori:
            for y in vettori:
                c = base.conteggi_coppie_binarie(zip(x,y))
                self.assertEqual(calc.conteggi_binari(x,y),c)
                self.assertEqual(sum(c.values()),3)
                for tipo in ("hamming","rogers_tanimoto","jaccard","dice",
                             "ochiai","sokal_sneath_sym","sokal_sneath_asym","russell_rao"):
                    v = base.dissimilarita_binaria_da_conteggi(tipo,c)
                    self.assertEqual(calc.calcola_binaria(tipo,x,y)["valore"],v)
                    if tipo in ("hamming","rogers_tanimoto","jaccard","dice"):
                        self.assertEqual(csv._distanza_vettori_binari(
                            x,y,tipo,consenti_indefiniti=True),v)
        self.assertIsNone(csv._distanza_vettori_binari([None,1],[0,None],"hamming"))
        self.assertEqual(csv._distanza_vettori_binari([None,1,0],[1,0,0],"hamming"),.5)
        self.assertEqual(csv._distanza_vettori_binari([0,None],[0,1],"jaccard"),0.)
        with self.assertRaises(ValueError):
            csv._distanza_vettori_binari([0,None],[0,1],"dice")
        self.assertIsNone(calc.calcola_binaria("dice",[0],[0])["valore"])

    def test_ranghi_ordine_totale(self):
        D = [[0.,0.,0.75e-12,1.5e-12],
             [0.,0.,0.75e-12,0.75e-12],
             [0.75e-12,0.75e-12,0.,0.],
             [1.5e-12,0.75e-12,0.,0.]]
        ids = [40,30,20,10]
        atteso = [[1,2,3,4],[2,1,4,3],[4,3,1,2],[4,3,2,1]]
        self.assertEqual(matrice_ranghi(D,ids),atteso)
        for i,riga in enumerate(atteso):
            self.assertEqual(riga[i],1)
            self.assertEqual(sorted(riga),[1,2,3,4])
        # Permutare le righe e le colonne non altera il rango associato agli ID.
        perm = [3,0,2,1]
        self.assertEqual(matrice_ranghi([[D[i][j] for j in perm] for i in perm],
                                        [ids[i] for i in perm]),
                         [[atteso[i][j] for j in perm] for i in perm])
        # Verifica indipendente del fallback, senza costruire una loss.
        script = """
const fs=require('fs'), vm=require('vm');
const src=fs.readFileSync('js/metric-learning-python-fallback.js','utf8');
const sandbox={window:{}};
vm.runInNewContext(src.replace('  window.LearningTrainer = Object.freeze(',
  '  window.rankRows = rankRows;\\n  window.LearningTrainer = Object.freeze('),sandbox);
const [D,ids]=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(sandbox.window.rankRows(ids,(i,j)=>D[i][j])));
"""
        esito=subprocess.run(["node","-e",script],input=json.dumps([D,ids]),
                             text=True,capture_output=True,check=True)
        self.assertEqual(json.loads(esito.stdout),atteso)

    def test_ammissibilita_correlazioni_scale(self):
        import metric_learning as demo
        from itertools import product
        casi = []
        for scala in (5e-324,1e-200,1e-8,1.,1e200,1e308):
            vettori = [[scala,0.],[0.,scala],[-scala,0.]]
            misure = ["cosine","correlation"]
            self.assertEqual(demo.filtra_misure_demo(vettori,misure,2),misure)
            for m in misure:
                D = demo.matrice_normalizzata(vettori,m)
                self.assertIsNotNone(D)
                atteso = ([[0.,.5,1.],[.5,0.,.5],[1.,.5,0.]] if m=="cosine"
                          else [[0.,1.,1.],[1.,0.,0.],[1.,0.,0.]])
                for a,b in zip(D,atteso):
                    self.assertVettore(a,b)
                casi.append(("normalizedMatrix",[vettori,m]))
        self.assertAlmostEqual(demo._correlazione([1e16,1e16+2],[0.,1.]),1.)
        self.assertAlmostEqual(demo._correlazione([-1e308,1e308],[0.,1.]),1.)
        self.assertIsNone(demo._correlazione([1e308]*3,[1.,2.,3.]))
        self.assertIsNone(demo.matrice_normalizzata([[0.,0.],[1.,2.]],"cosine"))
        self.assertIsNone(demo.matrice_normalizzata([[1.,1.],[1.,2.]],"correlation"))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps(casi),
                             text=True,capture_output=True,check=True)
        for (_,args), js in zip(casi,json.loads(esito.stdout)):
            D=demo.matrice_normalizzata(*args)
            self.assertIsNotNone(js)
            for a,b in zip(D,js):
                self.assertVettore(a,b)

    def test_mahalanobis_indipendente_dalle_unita(self):
        import metric_learning as demo
        base = [[-1.,-1.],[-1.,1.],[1.,-1.],[1.,1.]]
        atteso = demo.matrice_normalizzata(base,"mahalanobis")
        self.assertAlmostEqual(atteso[0][1],1/math.sqrt(2))
        self.assertEqual(atteso[0][3],1.)
        casi = []
        for sx,sy in ((1.,1.),(1e-200,1e-200),(1e200,1e-200),
                      (5e-324,1e308),(1e308,1e308)):
            v = [[sx*x,sy*y] for x,y in base]
            self.assertTrue(demo.rango_dispersione_pieno(v))
            self.assertIn("mahalanobis",demo.filtra_misure_demo(v,["mahalanobis"],2))
            D = demo.matrice_normalizzata(v,"mahalanobis")
            self.assertIsNotNone(D)
            for a,b in zip(D,atteso):
                self.assertVettore(a,b)
            casi.append(("normalizedMatrix",[v,"mahalanobis"]))
        for v in ([[0.,0.],[1.,1.],[2.,2.]],
                  [[0.,1.],[1.,1.],[2.,1.]],
                  [[0.,0.],[1.,1.],[2.,2.+1e-12]],
                  [[0.,0.],[1.,1.]]):
            self.assertFalse(demo.rango_dispersione_pieno(v))
            self.assertIsNone(demo.matrice_normalizzata(v,"mahalanobis"))
            casi.append(("normalizedMatrix",[v,"mahalanobis"]))
        esito=subprocess.run(["node","-e",SCRIPT],cwd=ROOT,input=json.dumps(casi),
                             text=True,capture_output=True,check=True)
        for (_,args), js in zip(casi,json.loads(esito.stdout)):
            D=demo.matrice_normalizzata(*args)
            if D is None:
                self.assertIsNone(js)
            else:
                self.assertIsNotNone(js)
                for a,b in zip(D,js):
                    self.assertVettore(a,b)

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
