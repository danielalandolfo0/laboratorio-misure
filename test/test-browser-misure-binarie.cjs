"use strict";
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function avvia(browser, prepara = async () => {}) {
  const page = await browser.newPage();
  page.setDefaultTimeout(120000);
  await prepara(page);
  await page.goto("http://127.0.0.1:8765/", {waitUntil: "domcontentloaded"});
  await page.waitForFunction(() => !!window.Preprocessing?.calcolaBinaria);
  await page.evaluate(async () => { await window.Preprocessing.ready; });
  return page;
}

async function risultato(page, motore, valore) {
  await page.waitForFunction(({motore, valore}) => {
    const el = document.getElementById("result");
    return el.dataset.motore === motore && el.textContent === valore;
  }, {motore, valore});
}

(async () => {
  const browser = await chromium.launch({headless: true, args: ["--no-sandbox"]});
  try {
    // Il calcolatore numerico iniziale usa già Python.
    let sblocca;
    const attesa = new Promise(resolve => { sblocca = resolve; });
    const page = await avvia(browser, p => p.route("**/python/misure.py?*", async route => {
      await attesa;
      await route.continue();
    }));
    try {
      await page.locator("#data-type").selectOption("binary");
      await page.waitForFunction(() => document.getElementById("result").textContent === "Calcolo…");
      await page.locator("#data-type").selectOption("string");
      await page.locator("#measure").selectOption("string_hamming");
      await page.waitForFunction(() => document.getElementById("result").textContent === "Calcolo…");
    } finally {
      sblocca();
    }
    await risultato(page, "python", "2");
    // Una risposta binaria tardiva non può sovrascrivere l'ultimo calcolo.
    await page.evaluate(() => {
      const originale = window.Preprocessing.calcolaBinaria;
      let sbloccaBinaria;
      const attesaBinaria = new Promise(resolve => { sbloccaBinaria = resolve; });
      window.sbloccaBinaria = sbloccaBinaria;
      window.Preprocessing.calcolaBinaria = async (...args) => {
        await attesaBinaria;
        return originale(...args);
      };
      window.ripristinaBinaria = () => { window.Preprocessing.calcolaBinaria = originale; };
    });
    try {
      await page.locator("#data-type").selectOption("binary");
      await page.locator("#measure").selectOption("jaccard");
      await page.locator("#data-type").selectOption("string");
      await page.locator("#measure").selectOption("string_hamming");
      await risultato(page, "python", "2");
    } finally {
      await page.evaluate(async () => {
        window.sbloccaBinaria();
        window.ripristinaBinaria();
        // Il prossimo task viene eseguito dopo le microtask dei calcoli pendenti.
        await new Promise(resolve => setTimeout(resolve, 0));
      });
    }
    assert.equal(await page.locator("#result").innerText(), "2");
    assert.equal(await page.locator("#string-panel").isVisible(), true);
    // Il calcolo Python deve funzionare anche con il vecchio metodo
    // disattivato. Non è sufficiente verificare il valore del fallback.
    await page.evaluate(() => {
      window.Misure.calcolaBinaria = () => { throw Error("Fallback JS inatteso"); };
    });
    await page.locator("#data-type").selectOption("binary");
    await page.locator("#measure").selectOption("jaccard");
    await risultato(page, "python", "0,666667");
    assert.equal(await page.locator("#binary-panel").isVisible(), true);
    await page.locator("#vector-x").fill("0, 0");
    await page.locator("#vector-y").fill("0, 0");
    await page.locator("#measure").selectOption("dice");
    await risultato(page, "python", "Non definita");
    assert.match(await page.locator("#error").innerText(), /entrambi nulli/);
    await page.locator("#vector-x").fill("0, 2");
    await page.locator("#calculate").click();
    await page.waitForFunction(() => document.getElementById("error").textContent.includes("0 oppure 1"));
    await page.locator("#data-type").selectOption("numeric");
    await page.locator("#measure").selectOption("euclidean");
    await risultato(page, "python", "3,605551");
    await page.close();

    const fallback = await avvia(browser, p => p.route("**/python/misure.py?*", route => route.abort()));
    await fallback.locator("#data-type").selectOption("binary");
    await fallback.locator("#measure").selectOption("jaccard");
    await risultato(fallback, "javascript", "0,666667");
    await fallback.close();
    console.log("Calcolatore binario Python: risultati, errori, concorrenza e fallback verificati.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
