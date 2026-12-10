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
    await page.evaluate(()=>{window.Misure.calcolaNumerica=()=>{throw Error("Fallback JS inatteso");};});
    for(const [tipo,valore] of [
      ["cosine",7/Math.sqrt(170)], ["pearson",-1], ["spearman",-1], ["kendall_tau_b",-1]
    ]){
      await page.locator("#measure").selectOption(tipo);
      await result(await page.evaluate(v=>window.Misure.formatta(v),valore));
      const ranghi = ["spearman","kendall_tau_b"].includes(tipo);
      assert.equal(await page.locator("#rank-panel").isVisible(),ranghi);
      assert.equal(await page.locator("#geometry-panel").isVisible(),!ranghi);
      assert.equal(await page.locator("#contribution-panel").isVisible(),false);
    }
    await page.locator("#vector-x").fill("1,1,3");
    await page.locator("#vector-y").fill("1,2,2");
    await page.locator("#calculate").click();
    await result("0,5");
    assert.equal(await page.locator("#rank-details .rank-stat strong").allTextContents().then(x=>x.join(",")),"1,0,1,1");
    assert.match(await page.locator("#rank-orders").innerText(),/R=1,5/);
    await page.locator("#vector-x").fill("1,1,1");
    await page.locator("#calculate").click();
    await result("Non definita");
    assert.match(await page.locator("#error").innerText(),/coppie confrontabili/);
    assert.equal(await page.locator("#rank-panel").isVisible(),true);
    await page.locator("#measure").selectOption("spearman");
    await result("Non definita");
    assert.match(await page.locator("#error").innerText(),/stesso rango/);
    await page.locator("#measure").selectOption("pearson");
    await result("Non definita");
    assert.match(await page.locator("#error").innerText(),/costante/);
    await page.locator("#measure").selectOption("cosine");
    await page.locator("#vector-x").fill("0,0");
    await page.locator("#vector-y").fill("1,2");
    await page.locator("#calculate").click();
    await result("Non definita");
    assert.match(await page.locator("#error").innerText(),/nullo/);
    await page.locator("#vector-x").fill("1e308,1e308");
    await page.locator("#vector-y").fill("1e308,1e308");
    await page.locator("#calculate").click();
    await result("1");
    assert.ok(!(await page.locator("#plot").innerHTML()).includes("NaN"));
    await page.close();

    const fallback=await browser.newPage();
    await fallback.route("**/python/misure.py?*",r=>r.abort());
    await fallback.goto("http://127.0.0.1:8765/",{waitUntil:"domcontentloaded"});
    await fallback.locator("#measure").selectOption("pearson");
    await fallback.waitForFunction(()=>{
      const el=document.getElementById("result");
      return el.dataset.motore==="javascript" && el.textContent==="-1";
    });
    console.log("Correlazioni: Python, ranghi, pareggi, degenerazioni, valori estremi e fallback verificati.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
