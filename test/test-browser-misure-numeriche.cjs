"use strict";
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({headless:true,args:["--no-sandbox"]});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(120000);
    await page.goto("http://127.0.0.1:8765/",{waitUntil:"domcontentloaded"});
    await page.waitForFunction(()=>document.getElementById("result").dataset.motore==="python");
    const result = async (valore) => {
      await page.waitForFunction(v=>{
        const el=document.getElementById("result");
        return el.dataset.motore==="python" && el.textContent===v;
      },valore);
    };
    // Disattiva il fallback per provare che ogni misura passa da Python.
    await page.evaluate(()=>{window.Misure.calcolaNumerica=()=>{throw Error("Fallback JS inatteso");};});
    for(const [tipo,valore] of [
      ["manhattan","5"], ["euclidean","3,605551"], ["chebyshev","3"],
      ["minkowski","3,271066"], ["weighted_minkowski","3,271066"],
      ["standardized_euclidean","3,605551"]
    ]){
      await page.locator("#measure").selectOption(tipo);
      await result(valore);
      assert.equal(await page.locator("#bars .bar-row").count(),2);
      assert.equal(await page.locator("#geometry-panel").isVisible(),true);
    }
    await page.locator("#measure").selectOption("weighted_minkowski");
    await page.locator("#q").fill("2");
    await page.locator("#vector-parameter").fill("2,1");
    await page.locator("#calculate").click();
    await result("4,123106");
    await page.locator("#vector-parameter").fill("0,1");
    await page.locator("#calculate").click();
    await page.waitForFunction(()=>document.getElementById("error").textContent.includes("strettamente positivi"));
    await page.locator("#measure").selectOption("euclidean");
    await page.locator("#vector-x").fill("0,0");
    await page.locator("#vector-y").fill("1e154,1e154");
    await page.locator("#calculate").click();
    const atteso=await page.evaluate(async()=>{
      const r=await window.Preprocessing.calcolaMinkowski("euclidean",[0,0],[1e154,1e154]);
      if(Math.abs(r.valore/(Math.SQRT2*1e154)-1)>1e-12) throw Error("Norma estrema errata");
      return window.Misure.formatta(r.valore);
    });
    await result(atteso);
    // I due quadrati sono finiti e il grafico non deve contenere NaN.
    assert.equal(await page.locator("#bars .bar-row").count(),2);
    assert.ok(!(await page.locator("#bars").innerHTML()).includes("NaN"));
    await page.locator("#vector-y").fill("1e200,1e200");
    await page.locator("#calculate").click();
    await page.waitForFunction(()=>document.getElementById("bars").textContent.includes("intervallo numerico"));
    assert.ok(!(await page.locator("#plot").innerHTML()).includes("NaN"));
    await page.close();
    const fallback=await browser.newPage();
    await fallback.route("**/python/misure.py?*",r=>r.abort());
    await fallback.goto("http://127.0.0.1:8765/",{waitUntil:"domcontentloaded"});
    await fallback.locator("#measure").selectOption("euclidean");
    await fallback.waitForFunction(()=>{
      const el=document.getElementById("result");
      return el.dataset.motore==="javascript" && el.textContent==="3,605551";
    });
    console.log("Famiglia Minkowski: Python, contributi, errori, valori estremi e fallback verificati.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
