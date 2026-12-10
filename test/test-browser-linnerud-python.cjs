"use strict";
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const base="http://127.0.0.1:8765/";
const cfg={rowIds:[1,2,3],blocks:[{id:"b",label:"Blocco",vectors:[[0],[1],[4]],candidateMeasures:["manhattan"]}],answers:[{chosen:[1,2],excluded:3}]};
(async()=>{
  const browser=await chromium.launch();
  try{
    const page=await browser.newPage();
    page.setDefaultTimeout(180000);
    const errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    await page.goto(base+"apprendimento.html",{waitUntil:"domcontentloaded"});
    await page.locator("#confirm-blocks").click();
    await page.locator('#learning-scaling-body[data-motore="python"]').waitFor({state:"visible"});
    assert.match(await page.locator('.method-params[data-feature="chins"]').innerText(),/media/);
    await page.locator('#block-scaling-controls select[data-group="exercise"]').selectOption("robust");
    await page.waitForFunction(()=>document.querySelector('.method-params[data-feature="chins"]').textContent.includes("IQR"));
    await page.locator('#block-scaling-controls select[data-group="exercise"]').selectOption("zscore");
    await page.waitForFunction(()=>document.querySelector('.method-params[data-feature="chins"]').textContent.includes("media"));
    await page.locator("#confirm-scaling").click();
    // Rendi deterministiche le risposte; ogni blocco viene confermato
    // con un confronto di grandezze non composizionali né temporali.
    for(const group of await page.locator("[data-meaning-group]").evaluateAll(els=>els.map(e=>e.dataset.meaningGroup))){
      const select=async(question,value)=>{
        const radio=page.locator('input[data-group="'+group+'"][data-question="'+question+'"][value="'+value+'"]');
        if(await radio.count()){
          // L'input nativo è coperto dall'etichetta grafica: clicca il
          // label come fa l'utente, non direttamente il radio nascosto.
          await radio.locator("..").click();
          assert.equal(await radio.isChecked(),true);
        }
      };
      await select("parts","no");
      await select("temporal","no");
      await select("comparisonFocus","values");
      await select("abundance","no");
    }
    await page.locator("#confirm-meaning").click();
    await page.locator("#comparison-stage").waitFor({state:"visible"});
    assert.equal(await page.locator("#confirm-meaning").getAttribute("data-motore"),"python");
    await page.evaluate(()=>{
      const py=window.LearningPython;
      window.LearningTrainer={train(){throw Error("Fallback JS inatteso");}};
      window.LearningPython={...py,train(c){window.__linnerudTraining=JSON.parse(JSON.stringify(c));return py.train(c);}};
    });
    for(let i=0;i<10;i++){
      await page.locator("#candidate-grid .candidate-card").nth(0).click();
      await page.locator("#candidate-grid .candidate-card").nth(1).click();
      await page.locator("#next-comparison").click();
    }
    await page.locator("#stop-comparisons").click();
    await page.locator("#learning-result").waitFor({state:"visible"});
    assert.equal(await page.locator("#learning-result").getAttribute("data-motore"),"python");
    assert.equal(await page.locator("#rank-matrix-body tr").count(),20);
    const result=await page.evaluate(()=>JSON.parse(sessionStorage.getItem("laboratorio-misure:apprendimento-result:v1")));
    const raw=await page.evaluate(()=>window.__linnerudTraining);
    assert.ok(raw.blocks.every(b=>b.scaling==="zscore"));
    assert.deepEqual(raw.blocks[0].vectors[0],[5,162,60]);
    assert.equal(result.total,10);
    assert.ok(Math.abs(result.blocks.reduce((s,b)=>s+b.weight,0)-1)<1e-10);
    for(const row of result.rankMatrix) assert.deepEqual([...row].sort((a,b)=>a-b),Array.from({length:20},(_,i)=>i+1));
    await page.locator("#rank-matrix-body .rank-row-button").first().click();
    await page.locator("#nearest-result").waitFor({state:"visible"});
    assert.equal(await page.locator("#nearest-body tr").count(),20);
    await page.locator("#restart-comparisons").click();
    assert.equal(await page.locator("#comparison-stage").isVisible(),true);
    assert.deepEqual(errors,[]);
    const mathematicalError=await page.evaluate(async config=>{
      try{await window.LearningPython.train({...config,answers:[]});}catch(e){return e.message;}
    },cfg);
    assert.match(mathematicalError,/Non ci sono scelte/);
    await page.close();

    const fallback=await browser.newPage();
    await fallback.route("**/python/metric_learning.py?*",r=>r.abort());
    await fallback.goto(base+"apprendimento.html",{waitUntil:"domcontentloaded"});
    await fallback.locator("#confirm-blocks").click();
    await fallback.locator('#learning-scaling-body[data-motore="javascript"]').waitFor({state:"visible"});
    assert.match(await fallback.locator('.method-params[data-feature="chins"]').innerText(),/media/);
    const r=await fallback.evaluate(c=>window.LearningPython.train({...c,blocks:c.blocks.map(b=>({...b,scaling:"minmax"}))}),cfg);
    const admiss=await fallback.evaluate(()=>window.LearningPython.ammissibilita([{vectors:[[1],[2]],dimension:1,candidateMeasures:["manhattan","mahalanobis"]}]));
    assert.equal(admiss.motore,"javascript");
    assert.deepEqual(admiss.risultato,[["manhattan"]]);
    assert.equal(r.motore,"javascript");
    assert.equal(r.risultato.respected,1);
    await fallback.close();

    console.log("Linnerud: percorso completo in Python, riavvio, errori e fallback.");
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
