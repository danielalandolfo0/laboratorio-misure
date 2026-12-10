"use strict";
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const base="http://127.0.0.1:8765/";
(async()=>{
  const browser=await chromium.launch();
  try{
    for(const misto of [false,true]){
      const page=await browser.newPage();
      page.setDefaultTimeout(180000);
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      // Triplette riproducibili, senza cambiare l'algoritmo del sito.
      await page.addInitScript(()=>{let seed=123456;Math.random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};});
      await page.goto(base+"categorie.html",{waitUntil:"domcontentloaded"});
      assert.equal(await page.locator("#dataset-preview tbody tr").count(),8);
      if(misto) await page.locator('.group-assignment[data-feature="price"]').selectOption("color");
      await page.locator("#confirm-blocks").click();
      assert.equal(await page.locator("#scaling-body tr").count(),misto?2:3);
      assert.equal(await page.locator("#dataset-intro").isVisible(),false);
      await page.locator('#scaling-body select').selectOption("minmax");
      await page.locator("#confirm-scaling").click();
      // Colore: sei similarità personalizzate (quattro categorie).
      await page.locator('[data-choice="custom"]').click();
      for(let i=0;i<6;i++){
        assert.match(await page.locator("#local-progress").innerText(),new RegExp("Confronto "+(i+1)+" di 6"));
        await page.locator("#similarity").fill(String((i+1)/10));
        await page.locator("#local-confirm").click();
      }
      // Nel blocco misto il prezzo segue immediatamente il colore.
      if(misto) await page.locator('[data-choice="yes"]').click();
      await page.locator('[data-choice="matching"]').click();
      if(!misto) await page.locator('[data-choice="yes"]').click();
      await page.locator("#comparison-stage").waitFor({state:"visible"});
      // Intercetta il contratto di calcolo e proibisce il fallback.
      await page.evaluate(()=>{
        const py=window.LearningPython;
        window.__referenceTrainer=window.LearningTrainer;
        window.LearningTrainer={train(){throw Error("Fallback JS inatteso");}};
        window.LearningPython={...py,async train(c){
          window.__config=JSON.parse(JSON.stringify(c));
          const r=await py.train(c);
          window.__result=r;
          return r;
        }};
      });
      await page.locator("#skip-comparison").click();
      for(let i=0;i<10;i++){
        const cards=page.locator("#product-candidates .candidate-card");
        assert.equal(await cards.count(),3);
        await cards.nth(0).click();
        await cards.nth(1).click();
        await page.locator("#next-comparison").click();
      }
      await page.locator('#result-summary[data-motore="python"]').waitFor({state:"visible"});
      const {config,py,js}=await page.evaluate(()=>({config:window.__config,py:window.__result.risultato,js:window.__referenceTrainer.train(window.__config)}));
      assert.equal(py.total,10);
      assert.equal(py.blocks.length,misto?2:3);
      assert.ok(Math.abs(py.blocks.reduce((s,b)=>s+b.weight,0)-1)<1e-10);
      assert.ok(config.blocks.some(b=>b.candidateMeasures.includes(misto?"custom_block":"custom_category")));
      assert.ok(config.blocks.every(b=>!("precomputedMatrix" in b)));
      if(misto){
        const block=config.blocks.find(b=>b.components);
        assert.deepEqual(block.vectors[0],["Rosso",120]);
        assert.equal(block.components[1].scaling,"minmax");
        assert.equal(block.components[0].categorySimilarities.length,6);
      }else{
        const block=config.blocks.find(b=>b.id==="price");
        assert.equal(block.scaling,"minmax");
        assert.equal(block.productAbsence,"yes");
        assert.deepEqual(block.vectors[0],[120]);
      }
      assert.deepEqual(py.rankMatrix,js.rankMatrix);
      assert.equal(py.respected,js.respected);
      assert.equal(py.blocks.length,js.blocks.length);
      for(let i=0;i<py.blocks.length;i++){
        assert.equal(py.blocks[i].measure,js.blocks[i].measure);
        assert.ok(Math.abs(py.blocks[i].weight-js.blocks[i].weight)<1e-10);
      }
      assert.equal(await page.locator("#rank-wrap tbody tr").count(),8);
      for(const row of py.rankMatrix) assert.deepEqual([...row].sort((a,b)=>a-b),[1,2,3,4,5,6,7,8]);
      await page.locator("#rank-wrap tbody .rank-row-button").first().click();
      await page.locator("#nearest-result").waitFor({state:"visible"});
      assert.equal(await page.locator("#nearest-wrap tbody tr").count(),8);
      assert.match(await page.locator("#nearest-wrap tbody").innerText(),/A/);
      assert.equal(await page.locator("#nearest-wrap tbody tr").first().locator("th").innerText(),"1");
      await page.locator("#rank-wrap thead .rank-row-button").last().click();
      assert.match(await page.locator("#nearest-title").innerText(),/H$/);
      assert.equal(await page.locator("#nearest-wrap tbody tr").count(),8);
      await page.locator("#restart").click();
      await page.locator("#block-stage").waitFor({state:"visible"});
      assert.deepEqual(errors,[]);
      console.log("Prodotti:",misto?"blocco misto":"blocchi indipendenti","— parità JS, motore Python, ranghi e riavvio verificati.");
      await page.close();
    }
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
