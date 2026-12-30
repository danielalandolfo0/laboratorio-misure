"""Proprietà delle dissimilarità gerarchiche e parità Python/JS."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from metric_learning import (distanza_gerarchica, matrice_gerarchica,
                             apprendi, filtra_misure_demo)
from matematica_base import leggi_percorso_gerarchico
from misure import calcola_gerarchica
import preprocessing as prep

CODES = ["a/b/c/d/e", "a/b/c/d/f", "a/b/c/g/e", "a/b/g/d/e", "z/b/c/d/e", "a/b/c/d/e"]

NODE = """
const fs=require('node:fs'),vm=require('node:vm');
const context={window:{}};
vm.runInNewContext(fs.readFileSync('js/metric-learning-python-fallback.js','utf8'),context);
const T=context.window.LearningTrainer;
const {codes,weights,config}=JSON.parse(fs.readFileSync(0,'utf8'));
const M=require('./js/misure.js');
const paths=codes.map(M.leggiPercorso);
console.log(JSON.stringify({paths,uniform:T.hierarchyMatrix(paths),
  weighted:T.hierarchyMatrix(paths,weights),matching:T.hierarchyMatrix(paths,null,true),
  learned:T.train(config), direct:config.blocks[0].candidateMeasures.map(m=>M.calcolaGerarchica(m,paths[0],paths[2],{pesi:weights})), rejected:[
    ()=>T.hierarchyDistance([],['b','c']),
    ()=>T.hierarchyDistance(['a'],['b'],[0]),
    ()=>M.leggiPercorso('a//b'),
    ()=>T.train({...config,blocks:[{...config.blocks[0],scaling:'minmax'}]}),
    ()=>T.train({...config,blocks:[{...config.blocks[0],candidateMeasures:['hierarchy_rada_weighted'],hierarchyWeights:null}]})
  ].map(f=>{try{f();return false;}catch(e){return true;}})}));
"""

class TestGerarchie(unittest.TestCase):
    def setUp(self):
        self.paths = [leggi_percorso_gerarchico(c) for c in CODES]
        self.weights = [5,4,3,2,1]

    def test_valori_e_proprieta(self):
        D = matrice_gerarchica(self.paths)
        self.assertEqual(D[0], [0, .2, .4, .6, 1, 0])
        W = matrice_gerarchica(self.paths, self.weights)
        for actual, expected in zip(W[0], [0, 1/15, 3/15, 6/15, 1, 0]):
            self.assertAlmostEqual(actual, expected)
        for M in (D, W, matrice_gerarchica(self.paths, matching=True)):
            for i,j,k in itertools.product(range(len(M)), repeat=3):
                self.assertEqual(M[i][j], M[j][i])
                self.assertLessEqual(M[i][j], max(M[i][k],M[k][j]))
                self.assertEqual(M[i][j] == 0, self.paths[i] == self.paths[j])
                self.assertTrue(0 <= M[i][j] <= 1)
        self.assertEqual(matrice_gerarchica(self.paths[:2])[0][1], .2)
        self.assertEqual(matrice_gerarchica(self.paths,[2]*5), D)
        self.assertEqual(matrice_gerarchica(self.paths,[1e308]*5), D)

    def test_validazione(self):
        for a,b,w in [([],['b','c'],None), ([],[],None),
                      (['a'],['b'],[0]), (['a'],['b'],[-1]),
                      (['a'],['b'],[float('inf')]), (['a'],['b'],[True]),
                      (['a'],['b'],[1,2]), ([''],['a'],None)]:
            with self.assertRaises(ValueError):
                distanza_gerarchica(a,b,w)
        for c in ('a//b','/a','a/',''):
            with self.assertRaises(ValueError):
                leggi_percorso_gerarchico(c)

    def test_wu_palmer_calcolatore(self):
        paths = [leggi_percorso_gerarchico(c) for c in
                 ("C", "C/02", "C/02/AA", "C/02/AB", "C/03", "D/02", "C/02")]
        misura = "hierarchy_wu_palmer"
        D = [[calcola_gerarchica(misura, a, b)["valore"] for b in paths] for a in paths]
        for i,j,atteso in ((1,6,0), (1,2,1/5), (2,3,1/3), (1,4,1/2), (1,5,1)):
            self.assertAlmostEqual(D[i][j], atteso)
        for i,j,k in itertools.product(range(len(D)), repeat=3):
            self.assertAlmostEqual(D[i][j], D[j][i])
            self.assertLessEqual(D[i][j], D[i][k]+D[k][j]+1e-14)
            self.assertEqual(D[i][j] == 0, paths[i] == paths[j])
            self.assertTrue(0 <= D[i][j] <= 1)
        self.assertGreater(D[2][3], max(D[2][1], D[1][3]))
        risultato = calcola_gerarchica(misura, paths[2], paths[1])
        self.assertEqual(risultato["profonditaComune"], 2)
        self.assertEqual(risultato["valore"], risultato["distanza"])
        with self.assertRaises(ValueError):
            calcola_gerarchica(misura, [], ["C"])
        js = json.loads(subprocess.check_output(
            ["node", "-e", """const M=require('./js/misure.js');
            const paths=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
            console.log(JSON.stringify(paths.map(a=>paths.map(b=>
              M.calcolaGerarchica('hierarchy_wu_palmer',a,b).valore))));"""],
            cwd=ROOT, input=json.dumps(paths), text=True))
        self.assertEqual(js, D)

    def test_profondita_variabile(self):
        paths = [leggi_percorso_gerarchico(c) for c in
                 ("C/02", "C/02/AA", "C/03/BB", "C/02")]
        D = matrice_gerarchica(paths)
        self.assertAlmostEqual(D[0][1], 1/6)
        self.assertAlmostEqual(D[0][2], 3/6)
        self.assertAlmostEqual(D[1][2], 4/6)
        self.assertEqual(D[0][3], 0)
        self.assertEqual(matrice_gerarchica(paths, matching=True)[0][1], 1)
        W = matrice_gerarchica(paths, [1,2,3])
        self.assertAlmostEqual(W[0][1], 3/12)
        for M in (D, W, matrice_gerarchica(paths, matching=True)):
            for i,j,k in itertools.product(range(len(M)), repeat=3):
                self.assertAlmostEqual(M[i][j], M[j][i])
                self.assertLessEqual(M[i][j], M[i][k]+M[k][j]+1e-14)
                self.assertEqual(M[i][j] == 0, paths[i] == paths[j])
        self.assertAlmostEqual(distanza_gerarchica(paths[0], paths[1]), 1/6)
        self.assertAlmostEqual(calcola_gerarchica("hierarchy_rada", paths[0], paths[1])["valore"], 1/6)
        self.assertAlmostEqual(calcola_gerarchica("hierarchy_rada", paths[1], paths[0])["valore"], 1/6)
        self.assertEqual(calcola_gerarchica("hierarchy_matching", paths[0], paths[1])["valore"], 1)
        measures = ["hierarchy_matching","hierarchy_rada","hierarchy_rada_weighted"]
        self.assertEqual(filtra_misure_demo(paths,measures,3),measures)
        config = {"rowIds":list(range(4)),"blocks":[{"id":"g","label":"Gerarchia",
                  "vectors":paths,"candidateMeasures":measures,"hierarchyWeights":[1,2,3],
                  "scaling":"none"}],"answers":[{"chosen":[0,3],"excluded":1}]}
        result = apprendi(config)
        js = json.loads(subprocess.check_output(["node","-e",NODE],cwd=ROOT,
             input=json.dumps({"codes":["C/02","C/02/AA","C/03/BB","C/02"],
                               "weights":[1,2,3],"config":config}),text=True))
        self.assertEqual(js["learned"]["rankMatrix"],result["rankMatrix"])
        self.assertEqual(js["rejected"],[True]*5)
        for key,expected in (("uniform",D),("weighted",W),
                             ("matching",matrice_gerarchica(paths,matching=True))):
            for row,actual in zip(expected,js[key]):
                for a,b in zip(row,actual):
                    self.assertAlmostEqual(a,b)

    def test_trainer_e_parita(self):
        measures = ['hierarchy_matching','hierarchy_rada','hierarchy_rada_weighted']
        block = {'id':'hierarchy','label':'Gerarchia','vectors':self.paths,'candidateMeasures':measures,'hierarchyWeights':self.weights,'scaling':'none'}
        config = {'rowIds': list(range(len(self.paths))), 'blocks':[block],
                  'answers':[{'chosen':[0,1],'excluded':2},{'chosen':[0,2],'excluded':4}]}
        self.assertEqual(filtra_misure_demo(self.paths,measures,5),measures)
        result=apprendi(config)
        self.assertEqual(result['configurations'],3)
        for invalid in ({**block,'scaling':'minmax'},{**block,'candidateMeasures':['hierarchy_rada_weighted'],'hierarchyWeights':None}):
            with self.assertRaises(ValueError):
                apprendi({**config,'blocks':[invalid]})
        js=json.loads(subprocess.check_output(['node','-e',NODE],cwd=ROOT,
                       input=json.dumps({'codes':CODES,'weights':self.weights,'config':config}),text=True))
        self.assertEqual(js['paths'],self.paths)
        for key,M in [('uniform',matrice_gerarchica(self.paths)),('weighted',matrice_gerarchica(self.paths,self.weights)),('matching',matrice_gerarchica(self.paths,matching=True))]:
            for a,b in zip(js[key],M):
                for x,y in zip(a,b):
                    self.assertAlmostEqual(x,y)
        self.assertEqual(js['learned']['rankMatrix'],result['rankMatrix'])
        self.assertEqual(js['learned']['blocks'][0]['measure'],result['blocks'][0]['measure'])
        self.assertEqual(js['rejected'],[True]*5)
        for misura, actual in zip(measures, js["direct"]):
            expected = calcola_gerarchica(misura, self.paths[0], self.paths[2], {"pesi": self.weights})
            self.assertAlmostEqual(actual["valore"], expected["valore"])
            self.assertEqual(actual["profonditaComune"], 3)
        with self.assertRaises(ValueError):
            calcola_gerarchica("hierarchy_rada_weighted", self.paths[0], self.paths[1])

    def test_csv_cella_e_gruppo(self):
        dati = prep.prepara_tabella(prep.leggi_csv("cammino\nA/B/C\nA/B/D\nA/E/C", ","))
        cfg = {"riga":"oggetto", "colonne":{"cammino":{"ruolo":"gerarchia","usa":True}},
               "configurazioniGerarchie":{"cammino":{"separatore":"/","misura":"hierarchy_rada"}}}
        piano = prep.crea_piano_confronto(dati, cfg)
        self.assertTrue(piano["completo"], piano)
        self.assertEqual(piano["percorsi"][0]["normalizzazione"]["limiteTeorico"], 1)
        self.assertAlmostEqual(prep.calcola_matrice(dati, cfg)["matrice"][0][1], 1/3)
        self.assertAlmostEqual(prep.calcola_matrice(dati, cfg)["matrice"][0][2], 2/3)
        # Anche quando i due ultimi simboli sono uguali, dopo la biforcazione
        # non si contano livelli condivisi.
        cfg["configurazioniGerarchie"]["cammino"]["misura"] = "hierarchy_rada_weighted"
        cfg["configurazioniGerarchie"]["cammino"]["pesi"] = "3;2;1"
        self.assertAlmostEqual(prep.calcola_matrice(dati, cfg)["matrice"][0][2], 3/6)
        cfg["configurazioniGerarchie"]["cammino"]["pesi"] = "1;0;1"
        self.assertFalse(prep.crea_piano_confronto(dati, cfg)["completo"])
        cfg["configurazioniGerarchie"]["cammino"]["pesi"] = "1;2;3"
        troncato = prep.prepara_tabella(prep.leggi_csv("cammino\nA/B/C\nA/B\nA/B/D", ","))
        self.assertTrue(prep.crea_piano_confronto(troncato, cfg)["completo"])
        self.assertAlmostEqual(prep.calcola_matrice(troncato, cfg)["matrice"][0][1], 3/12)
        errato = prep.prepara_tabella(prep.leggi_csv("cammino\nA/B/C\nA//D\nA/B/D", ","))
        self.assertFalse(prep.crea_piano_confronto(errato, cfg)["completo"])

        dati = prep.prepara_tabella(prep.leggi_csv("foglia,radice,ramo\nC,A,B\nD,A,B\nC,A,E"))
        cfg = {"riga":"oggetto",
               "colonne":{n:{"ruolo":"categoria","usa":True} for n in ("radice","ramo","foglia")},
               "gruppi":[{"id":"g","nome":"Gerarchia","tipo":"gerarchia"}],
               "assegnazioni":{n:"g" for n in ("radice","ramo","foglia")},
               "configurazioniGerarchieGruppi":{"g":{"ordine":"radice;ramo;foglia","misura":"hierarchy_rada"}}}
        piano = prep.crea_piano_confronto(dati,cfg)
        self.assertTrue(piano["completo"],piano)
        self.assertEqual(piano["percorsi"][0]["colonne"],["radice","ramo","foglia"])
        self.assertAlmostEqual(prep.calcola_matrice(dati,cfg)["matrice"][0][2],2/3)
        cfg["configurazioniGerarchieGruppi"]["g"]["ordine"] = "foglia;radice;radice"
        self.assertFalse(prep.crea_piano_confronto(dati,cfg)["completo"])

    def test_csv_mancanti_e_misto(self):
        dati = prep.prepara_tabella(prep.leggi_csv("cammino,categoria\nA/B/C,x\nNA,x\nA/B/D,y"))
        cfg = {"riga":"oggetto", "colonne":{"cammino":{"ruolo":"gerarchia","usa":True},
               "categoria":{"ruolo":"categoria","usa":True}},
               "configurazioniGerarchie":{"cammino":{"separatore":"/","misura":"hierarchy_rada"}},
               "significatoMancanti":"sconosciuto",
               "mancantiSpecializzatiPerColonna":{"cammino":"escludi_percorso"}}
        piano = prep.crea_piano_confronto(dati,cfg)
        self.assertTrue(piano["completo"],piano)
        D = prep.calcola_matrice(dati,cfg)["matrice"]
        self.assertAlmostEqual(D[0][1],0)
        self.assertAlmostEqual(D[1][2],1)
        self.assertAlmostEqual(D[0][2],(1+1/3)/2)
        cfg["mancantiSpecializzatiPerColonna"]["cammino"] = "stringa_vuota"
        self.assertFalse(prep.crea_piano_confronto(dati,cfg)["completo"])

if __name__ == '__main__':
    unittest.main()
