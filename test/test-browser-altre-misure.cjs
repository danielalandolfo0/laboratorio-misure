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
    const errore = async testo => page.waitForFunction(t=>{
      const el=document.getElementById("error");
      return getComputedStyle(el).display!=="none" && el.textContent.includes(t);
    },testo);
    await page.evaluate(()=>{window.Misure.calcolaNumerica=()=>{throw Error("Fallback JS inatteso");};});
    for(const [tipo,valore] of [
      ["mahalanobis","3,605551"], ["canberra","1,1"],
      ["bray_curtis","0,555556"], ["chi_square","1,67332"]
    ]){
      await page.locator("#measure").selectOption(tipo);
      await result(valore);
      assert.equal(await page.locator("#bars .bar-row").count(),2);
      assert.equal(await page.locator("#geometry-panel").isVisible(),true);
    }
    await page.locator("#measure").selectOption("mahalanobis");
    await page.locator("#matrix-s").fill("2,0;0,1");
    await page.locator("#calculate").click();
    await result("3,316625");
    await page.locator("#matrix-s").fill("1,2;0,1");
    await page.locator("#calculate").click();
    await errore("simmetrica");
    await page.locator("#matrix-s").fill("1,1;1,1");
    await page.locator("#calculate").click();
    await errore("definita positiva");
    await page.locator("#measure").selectOption("bray_curtis");
    await page.locator("#vector-x").fill("0,0");
    await page.locator("#vector-y").fill("0,0");
    await page.locator("#calculate").click();
    await result("Non definita");
    await errore("entrambi nulli");
    await page.locator("#vector-x").fill("-1,0");
    await page.locator("#calculate").click();
    await errore("coordinate non negative");
    await page.locator("#measure").selectOption("chi_square");
    await errore("coordinate non negative");
    await page.locator("#measure").selectOption("canberra");
    await page.locator("#vector-x").fill("1e308");
    await page.locator("#vector-y").fill("-1e308");
    await page.locator("#calculate").click();
    await result("1");
    assert.equal(await page.locator("#bars .bar-row").count(),1);
    await page.locator("#measure").selectOption("bray_curtis");
    await page.locator("#vector-x").fill("1e308,1e308");
    await page.locator("#vector-y").fill("0,0");
    await page.locator("#calculate").click();
    await result("1");
    assert.equal(await page.locator("#bars .bar-row").count(),2);
    assert.ok(!(await page.locator("#bars").innerHTML()).includes("NaN"));
    await page.close();

    const fallback=await browser.newPage();
    await fallback.route("**/python/misure.py?*",r=>r.abort());
    await fallback.goto("http://127.0.0.1:8765/",{waitUntil:"domcontentloaded"});
    await fallback.locator("#measure").selectOption("canberra");
    await fallback.waitForFunction(()=>{
      const el=document.getElementById("result");
      return el.dataset.motore==="javascript" && el.textContent==="1,1";
    });
    console.log("Altre dissimilarità: Python, grafici, domini, valori estremi e fallback verificati.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
