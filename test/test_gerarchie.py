"""Proprietà delle dissimilarità gerarchiche e parità Python/JS."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from metric_learning import (percorso_atc, distanza_gerarchica, matrice_gerarchica,
                             apprendi, filtra_misure_demo)

CODES = ["B03BB01", "B03BB02", "B03BA01", "B03AA01", "C10AX09", "B03BB01"]

NODE = """
const fs=require('node:fs'),vm=require('node:vm');
const context={window:{}};
vm.runInNewContext(fs.readFileSync('js/metric-learning-python-fallback.js','utf8'),context);
const T=context.window.LearningTrainer;
const {codes,weights,config}=JSON.parse(fs.readFileSync(0,'utf8'));
const paths=codes.map(T.atcPath);
console.log(JSON.stringify({paths,uniform:T.hierarchyMatrix(paths),
  weighted:T.hierarchyMatrix(paths,weights),matching:T.hierarchyMatrix(paths,null,true),
  learned:T.train(config),rejected:[
    ()=>T.hierarchyDistance(['a'],['b','c']),
    ()=>T.hierarchyDistance(['a'],['b'],[0]),
    ()=>T.atcPath('B03BB'),
    ()=>T.train({...config,blocks:[{...config.blocks[0],scaling:'minmax'}]}),
    ()=>T.train({...config,blocks:[{...config.blocks[0],candidateMeasures:['hierarchy_rada_weighted'],hierarchyWeights:null}]})
  ].map(f=>{try{f();return false;}catch(e){return true;}})}));
"""

class TestGerarchie(unittest.TestCase):
    def setUp(self):
        self.paths = [percorso_atc(c) for c in CODES]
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
        for a,b,w in [(['a'],['b','c'],None), ([],[],None),
                      (['a'],['b'],[0]), (['a'],['b'],[-1]),
                      (['a'],['b'],[float('inf')]), (['a'],['b'],[True]),
                      (['a'],['b'],[1,2]), ([''],['a'],None)]:
            with self.assertRaises(ValueError):
                distanza_gerarchica(a,b,w)
        for c in ('B03BB','B03BB0X','B03BB01\n'):
            with self.assertRaises(ValueError):
                percorso_atc(c)

    def test_trainer_e_parita(self):
        measures = ['hierarchy_matching','hierarchy_rada','hierarchy_rada_weighted']
        block = {'id':'atc','label':'ATC','vectors':self.paths,'candidateMeasures':measures,'hierarchyWeights':self.weights,'scaling':'none'}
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

if __name__ == '__main__':
    unittest.main()
