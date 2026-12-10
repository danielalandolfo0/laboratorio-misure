"use strict";
const assert = require("node:assert/strict");
const {chromium} = require("playwright");

(async () => {
  const browser = await chromium.launch(process.env.PAPILA_CHROMIUM_PATH ? {executablePath:process.env.PAPILA_CHROMIUM_PATH} : {});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(180000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto("http://127.0.0.1:8765/");
    assert.equal(await page.locator('#instance-images').count(),0);
    await page.locator("#learning-dataset").selectOption("apprendimento.html");
    await page.locator("#learning-dataset-choice button").click();
    assert.equal(await page.locator("#learning-title").innerText(), "Linnerud di scikit-learn");
    assert.equal(await page.locator("#learning-group-assignment-body tr").count(), 6);
    await page.goto("http://127.0.0.1:8765/");
    await page.locator("#learning-dataset").selectOption("papila.html");
    await page.locator("#learning-dataset-choice button").click();
    await page.locator("#papila-options").waitFor({state:"visible"});
    assert.match(await page.locator("#papila-count").innerText(),/244 pazienti/);
    assert.ok(await page.locator("#papila-features tr").count()>=20);
    assert.equal(await page.locator('.papila-use[data-key="Diagnosis_OD"]').isDisabled(),true);
    assert.equal(await page.locator('.papila-show[data-key="Diagnosis_OD"]').isDisabled(),true);
    assert.equal(await page.locator('.papila-use[data-key="image_OD"]').isDisabled(),true);
    assert.equal(await page.locator('.papila-show[data-key="image_OD"]').isChecked(),true);
    assert.equal(await page.locator("input[type=file]").count(),0);
    await page.locator("#papila-confirm-selection").click();
    assert.ok(await page.locator("#papila-blocks tr").count()>=8);
    await page.locator('.papila-assignment[data-key="Age_OS"]').selectOption("Age_OS");
    await page.locator("#papila-confirm-blocks").click();
    assert.ok(await page.locator("#papila-scaling select").count()>=4);
    await page.locator('[data-back="papila-block-stage"]').click();
    assert.equal(await page.locator('.papila-assignment[data-key="Age_OS"]').inputValue(),"Age_OS");
    await page.locator('.papila-assignment[data-key="Age_OS"]').selectOption("Age");
    await page.locator("#papila-confirm-blocks").click();
    await page.locator("#papila-confirm-scaling").click();
    assert.match(await page.locator("#papila-question-progress").innerText(),/Blocco 1/);
    await page.locator("#papila-question-skip").click();
    assert.match(await page.locator("#papila-question-progress").innerText(),/Blocco 2/);
    await page.locator("#papila-question-back").click();
    assert.match(await page.locator("#papila-question-progress").innerText(),/Blocco 1/);
    await page.locator("#papila-question-skip").click();
    assert.match(await page.locator("#papila-question-progress").innerText(),/Blocco 2/);
    let answered=0;
    while (!await page.locator("#papila-start").isVisible()) {
      const options=page.locator("#papila-measures .papila-answer");
      if (!await options.count()) { await page.locator("#papila-question-continue").click(); continue; }
      const title=await page.locator("#papila-measures h4").innerText();
      const choice=/assenze/i.test(title) ? "yes" : /parti o percentuali/i.test(title) ? "no" : /momenti successivi/i.test(title) ? "no" : /che cosa dovrebbe/i.test(title) ? "values" : /zero significa/i.test(title) ? "no" : "unsure";
      await page.locator('.papila-answer[data-answer="'+choice+'"]').click();
      answered++;
    }
    assert.ok(answered>=4);
    await page.locator("#papila-start").click();
    await page.locator("#papila-comparison").waitFor({state:"visible"});
    assert.equal(await page.locator("#papila-start").getAttribute("data-motore"),"python");
    await page.evaluate(()=>{
      const py=window.LearningPython;
      window.LearningTrainer={train(){throw Error("Fallback JS inatteso");}};
      window.LearningPython={...py,train(c){window.__papilaTraining=JSON.parse(JSON.stringify(c));return py.train(c);}};
    });
    const config=await page.evaluate(() => JSON.parse(sessionStorage.getItem("laboratorio-misure:papila-config:v1")));
    const candidates=new Set(config.blocks.flatMap(block=>block.candidateMeasures));
    for (const measure of ["minkowski","mahalanobis","canberra","braycurtis","hellinger","jensen_shannon","aitchison","cosine","pointwise","dtw","lcss"])
      assert.equal(candidates.has(measure),true,"Misura PAPILA mancante: "+measure);
    assert.equal(await page.locator(".candidate-card").count(),3);
    assert.equal(await page.locator(".candidate-card img").count(),6);
    await page.waitForFunction(() => [...document.querySelectorAll('.candidate-card img')].some(img => img.complete && img.naturalWidth > 0),null,{timeout:30000});
    assert.equal(await page.locator(".candidate-card").first().innerText().then(t => /Diagnos/i.test(t)),false);
    for (let i=0;i<10;i++) {
      await page.locator(".candidate-card").nth(0).click();
      await page.locator(".candidate-card").nth(1).click();
      await page.locator("#papila-next").click();
    }
    assert.equal(await page.locator("#papila-completion").isVisible(),true);
    await page.locator("#papila-ranking").waitFor({state:"visible"});
    assert.equal(await page.locator("#papila-result").getAttribute("data-motore"),"python");
    const raw=await page.evaluate(()=>window.__papilaTraining);
    assert.ok(raw.blocks.every(b=>["none","minmax","zscore","robust","maxabs"].includes(b.scaling)));
    assert.ok(raw.blocks.some(b=>b.scaling!=="none" && b.vectors.some(r=>r.some(v=>v>1))));
    const profilo=await page.evaluate(()=>window.LearningPython.ultimoProfilo());
    assert.ok(profilo && profilo.istanze>=3 && profilo.matrici_candidate>=4);
    assert.ok(profilo.totale_ms>=0 && profilo.attesa_motore_ms>=0);
    console.log("Profilo PAPILA (ms):",JSON.stringify(profilo));
    assert.ok(await page.locator("#papila-weights tr").count()>=4);
    assert.match(await page.locator("#papila-weights").innerText(),/Manhattan|Euclidea/);
    assert.equal(await page.locator("#papila-nearest li").count(),10);
    await page.locator("#papila-neighbor-count").fill("20");
    assert.equal(await page.locator("#papila-nearest li").count(),20);
    await page.locator("#papila-nearest li button").first().click();
    assert.equal(await page.locator("#papila-nearest-card .candidate-card").count(),2,JSON.stringify({html:await page.locator("#papila-nearest-card").innerHTML(),errors}));
    const reference=await page.locator("#papila-reference option:checked").innerText();
    assert.match(await page.locator("#papila-nearest-card > div").first().innerText(),new RegExp(reference));
    await page.locator("#papila-reference").selectOption("1");
    assert.equal(await page.locator("#papila-nearest-card .candidate-card").count(),0);
    const download=await Promise.all([page.waitForEvent("download"),page.locator("#papila-download-ranks").click()]).then(([file])=>file);
    const fs=require("node:fs");
    const csv=fs.readFileSync(await download.path(),"utf8").replace(/^\uFEFF/,"").trim().split(/\r?\n/);
    const count=await page.locator("#papila-reference option").count();
    assert.equal(csv.length,count+1);
    assert.equal(csv[0].split(",").length,count+1);
    assert.equal(csv[1].split(",").length,count+1);
    assert.deepEqual(errors,[]);
    console.log("Linnerud conservato; percorso PAPILA verificato in Chromium.");
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
