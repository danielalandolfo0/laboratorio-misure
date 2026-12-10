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
    const result = async valore => page.waitForFunction(v=>{
      const el=document.getElementById("result");
      return el.dataset.motore==="python" && el.textContent===v;
    },valore);
    const errore = async testo => page.waitForFunction(t=>{
      const el=document.getElementById("error");
      return getComputedStyle(el).display!=="none" && el.textContent.includes(t);
    },testo);
    const inserisci = async (x,y) => {
      await page.locator("#vector-x").fill(x);
      await page.locator("#vector-y").fill(y);
      await page.locator("#calculate").click();
    };
    await page.evaluate(()=>{window.Misure.calcolaStringa=()=>{throw Error("Fallback JS inatteso");};});
    await page.locator("#data-type").selectOption("string");
    for(const [tipo,valore] of [
      ["string_hamming","2"], ["string_hamming_normalized","1"],
      ["levenshtein","2"], ["levenshtein_normalized","1"], ["damerau_levenshtein","1"]
    ]){
      await page.locator("#measure").selectOption(tipo);
      await result(valore);
      assert.equal(await page.locator("#string-panel").isVisible(),true);
      if(tipo.startsWith("string_hamming")){
        assert.equal(await page.locator(".string-pair").count(),2);
        assert.equal(await page.locator(".string-pair.different").count(),2);
      }else{
        assert.equal(await page.locator(".string-matrix tbody tr").count(),3);
        assert.equal(await page.locator(".string-matrix .final-cell").innerText(),tipo==="damerau_levenshtein"?"1":"2");
      }
    }
    await inserisci("CA","ABC");
    await result("2");
    assert.equal(await page.locator(".string-matrix .final-cell").innerText(),"2");
    await page.locator("#measure").selectOption("string_hamming");
    await errore("stessa lunghezza");
    await inserisci("😀 <","😀 &");
    await result("1");
    assert.equal(await page.locator(".string-pair").count(),3);
    assert.equal(await page.locator(".string-pair.different").count(),1);
    assert.match(await page.locator("#string-visualization").innerText(),/␠/);
    await inserisci("","");
    await result("0");
    await page.locator("#measure").selectOption("string_hamming_normalized");
    await errore("stringhe vuote");
    await page.locator("#measure").selectOption("levenshtein_normalized");
    await errore("stringhe vuote");
    await page.locator("#measure").selectOption("levenshtein");
    await result("0");
    await inserisci("","abc");
    await result("3");
    assert.equal(await page.locator(".string-matrix .final-cell").innerText(),"3");
    await page.close();

    const fallback=await browser.newPage();
    await fallback.route("**/python/misure.py?*",r=>r.abort());
    await fallback.goto("http://127.0.0.1:8765/",{waitUntil:"domcontentloaded"});
    await fallback.locator("#data-type").selectOption("string");
    await fallback.locator("#measure").selectOption("damerau_levenshtein");
    await fallback.waitForFunction(()=>{
      const el=document.getElementById("result");
      return el.dataset.motore==="javascript" && el.textContent==="1";
    });
    console.log("Stringhe: Python, matrici, Unicode, casi limite e fallback verificati.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
