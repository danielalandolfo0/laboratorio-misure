/* Bridge JSON: inizializzazione condivisa, anticipabile durante le domande. */
(() => {
  "use strict";
  let caricamento = null;
  let ultimoProfilo = null;
  async function carica() {
    const t0 = performance.now();
    if (typeof loadPyodide !== "function") throw Error("Python non disponibile.");
    const runtime = await loadPyodide({indexURL:"https://cdn.jsdelivr.net/pyodide/v0.29.0/full/"});
    const comune = await fetch("python/matematica_base.py?v=20261210-demo-correlation-fix1",{cache:"no-cache"});
    if (!comune.ok) throw Error("Modulo matematico comune non disponibile.");
    runtime.FS.writeFile("matematica_base.py", await comune.text());
    const risposta = await fetch("python/metric_learning.py?v=20261210-demo-correlation-fix1",{cache:"no-cache"});
    if (!risposta.ok) throw Error("Modulo di apprendimento non disponibile.");
    await runtime.runPythonAsync(await risposta.text());
    return {runtime, apprendi:runtime.globals.get("apprendi_json"), statistiche:runtime.globals.get("statistiche_riscalamento_json"), ammissibilita:runtime.globals.get("ammissibilita_demo_json"), caricamento_ms:performance.now()-t0};
  }
  function avvia() {
    if (!caricamento) {
      caricamento = carica().catch(errore => {caricamento = null; throw errore;});
    }
    return caricamento;
  }
  function prepara() {
    // Nessun errore non gestito se la rete è indisponibile: train ritenterà.
    return avvia().then(()=>true,()=>false);
  }
  async function statistiche(colonne) {
    const payload = JSON.stringify(colonne);
    let motore;
    try { motore = await avvia(); }
    catch (_) { return null; } // Solo indisponibilità: il chiamante può usare il fallback.
    const r = JSON.parse(motore.statistiche(payload));
    if (!r.ok) throw Error(r.errore);
    return r.risultato;
  }
  async function ammissibilita(blocchi) {
    const payload = JSON.stringify(blocchi);
    let motore;
    try { motore = await avvia(); }
    catch (_) { return {risultato:JSON.parse(payload).map(b=>window.LearningTrainer.filterDemoMeasures(b)),motore:"javascript"}; }
    const r = JSON.parse(motore.ammissibilita(payload));
    if (!r.ok) throw Error(r.errore);
    return {risultato:r.risultato,motore:"python"};
  }
  async function train(config) {
    const t0 = performance.now();
    ultimoProfilo = null;
    // Snapshot: non lasciare mutare le risposte durante il caricamento.
    const payload = JSON.stringify(config);
    let motore;
    try {
      motore = await avvia();
    } catch (causa) {
      // Fallback solo per indisponibilità del motore, non per errori matematici.
      return {risultato:window.LearningTrainer.train(JSON.parse(payload)),motore:"javascript"};
    }
    const t1 = performance.now();
    const risposta = JSON.parse(motore.apprendi(payload));
    const t2 = performance.now();
    if (!risposta.ok) throw Error(risposta.errore);
    ultimoProfilo = {...risposta.profilo, caricamento_ms:motore.caricamento_ms, attesa_motore_ms:t1-t0, chiamata_python_ms:t2-t1, attesa_totale_ms:t2-t0};
    return {risultato:risposta.risultato,motore:"python",profilo:{...ultimoProfilo}};
  }
  window.LearningPython = Object.freeze({train,prepara,statistiche,ammissibilita,ultimoProfilo:()=>ultimoProfilo?{...ultimoProfilo}:null});
})();
