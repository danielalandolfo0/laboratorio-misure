/* Bridge JSON: il trainer Python viene caricato soltanto al primo calcolo. */
(() => {
  "use strict";
  let caricamento = null;
  async function carica() {
    if (typeof loadPyodide !== "function") throw Error("Python non disponibile.");
    const runtime = await loadPyodide({indexURL:"https://cdn.jsdelivr.net/pyodide/v0.29.0/full/"});
    const risposta = await fetch("python/metric_learning.py?v=20261210-learning1",{cache:"no-cache"});
    if (!risposta.ok) throw Error("Modulo di apprendimento non disponibile.");
    await runtime.runPythonAsync(await risposta.text());
    return {runtime, apprendi:runtime.globals.get("apprendi_json")};
  }
  async function train(config) {
    // Snapshot: non lasciare mutare le risposte durante il caricamento.
    const payload = JSON.stringify(config);
    if (!caricamento) caricamento = carica();
    let motore;
    try {
      motore = await caricamento;
    } catch (causa) {
      caricamento = null;
      // Fallback solo per indisponibilità del motore, non per errori matematici.
      return {risultato:window.LearningTrainer.train(JSON.parse(payload)),motore:"javascript"};
    }
    const risposta = JSON.parse(motore.apprendi(payload));
    if (!risposta.ok) throw Error(risposta.errore);
    return {risultato:risposta.risultato,motore:"python"};
  }
  window.LearningPython = Object.freeze({train});
})();
