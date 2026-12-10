"use strict";
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const base="http://127.0.0.1:8765/";
const cfg={rowIds:[1,2,3],blocks:[{id:"b",label:"Blocco",vectors:[[0],[1],[4]],candidateMeasures:["manhattan"]}],answers:[{chosen:[1,2],excluded:3}]};
(async()=>{
  const browser=await chromium.launch();
  try{
    for(const html of ["apprendimento.html","papila.html","categorie.html"]){
      const page=await browser.newPage();
      page.setDefaultTimeout(180000);
      await page.goto(base+html,{waitUntil:"domcontentloaded"});
      const esito=await page.evaluate(async config=>{
        const atteso=window.LearningTrainer.train(config);
        window.LearningTrainer={train(){throw Error("Fallback JS inatteso");}};
        const r=await window.LearningPython.train(config);
        let errore;
        try{await window.LearningPython.train({...config,answers:[]});}catch(e){errore=e.message;}
        return {r,atteso,errore};
      },cfg);
      assert.equal(esito.r.motore,"python");
      assert.deepEqual(esito.r.risultato.rankMatrix,esito.atteso.rankMatrix);
      assert.deepEqual(esito.r.risultato.blocks,esito.atteso.blocks);
      assert.equal(esito.r.risultato.respected,esito.atteso.respected);
      assert.match(esito.errore,/Non ci sono scelte/);
      await page.close();
    }
    const page=await browser.newPage();
    await page.route("**/python/metric_learning.py?*",r=>r.abort());
    await page.goto(base+"categorie.html",{waitUntil:"domcontentloaded"});
    const r=await page.evaluate(c=>window.LearningPython.train(c),cfg);
    assert.equal(r.motore,"javascript");
    assert.equal(r.risultato.respected,1);
    await page.close();
    console.log("Bridge di apprendimento Python verificato nelle tre pagine; fallback e errori verificati.");
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
