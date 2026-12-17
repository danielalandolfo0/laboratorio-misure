/* Collegamento sottile tra l'interfaccia e il preprocessing Python in Pyodide. */
(function () {
  "use strict";

  let runtimePython = null;
  let caricamentoMisure = null;
  let anteprimaImportazionePython = null;
  let analizzaCsvPython = null;
  let creaCsvPython = null;
  let creaPianoPython = null;
  let calcolaMatricePython = null;
  let creaRapportoPython = null;
  let analizzaDiagnosiPython = null;

  const ready = (async () => {
    if (typeof loadPyodide !== "function") {
      throw new Error("Non è stato possibile avviare Python nel browser.");
    }
    const pyodide = await loadPyodide({
      indexURL: "https://cdn.jsdelivr.net/pyodide/v0.29.0/full/"
    });
    // Scrivi il modulo comune nella FS Python prima di importare i motori.
    const comune = await fetch("python/matematica_base.py?v=20261217-hierarchy2", {cache:"no-cache"});
    if (!comune.ok) throw Error("Modulo matematico comune non disponibile.");
    pyodide.FS.writeFile("matematica_base.py", await comune.text());
    const risposta = await fetch("python/preprocessing.py?v=20261217-hierarchy2", { cache: "no-cache" });
    if (!risposta.ok) throw new Error("Non è stato possibile caricare il modulo Python di preprocessing.");
    await pyodide.runPythonAsync(await risposta.text());
    anteprimaImportazionePython = pyodide.globals.get("anteprima_importazione_json");
    analizzaCsvPython = pyodide.globals.get("analizza_csv_json");
    creaCsvPython = pyodide.globals.get("crea_csv_json");
    creaPianoPython = pyodide.globals.get("crea_piano_json");
    calcolaMatricePython = pyodide.globals.get("calcola_matrice_json");
    creaRapportoPython = pyodide.globals.get("crea_rapporto_json");
    analizzaDiagnosiPython = pyodide.globals.get("analizza_diagnosi_numerica_json");
    runtimePython = pyodide;
  })();

  async function anteprimaImportazione(testo, opzioni = {}) {
    await ready;
    const risposta = JSON.parse(anteprimaImportazionePython(testo, JSON.stringify(opzioni)));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta;
  }

  async function preparaTabella(testo, scelte = [], importazione = {}) {
    await ready;
    const risposta = JSON.parse(analizzaCsvPython(
      testo, JSON.stringify(scelte), JSON.stringify(importazione)
    ));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta.risultato;
  }

  async function creaCsv(intestazioni, righe) {
    await ready;
    const risposta = JSON.parse(creaCsvPython(JSON.stringify(intestazioni), JSON.stringify(righe)));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta.csv;
  }

  async function creaPiano(testo, scelte, interpretazione, importazione = {}) {
    await ready;
    const risposta = JSON.parse(creaPianoPython(
      testo,
      JSON.stringify(scelte),
      JSON.stringify(interpretazione),
      JSON.stringify(importazione)
    ));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta.piano;
  }

  async function calcolaMatrice(testo, scelte, interpretazione, importazione = {}) {
    await ready;
    const risposta = JSON.parse(calcolaMatricePython(
      testo,
      JSON.stringify(scelte),
      JSON.stringify(interpretazione),
      JSON.stringify(importazione)
    ));
    if (!risposta.ok) {
      const errore = new Error(risposta.errore);
      if (risposta.rapportoProblemi) {
        errore.rapportoProblemi = risposta.rapportoProblemi;
      }
      throw errore;
    }
    return risposta.matrice;
  }

  async function creaRapporto(testo, scelte, interpretazione, nomeFile, importazione = {}) {
    await ready;
    const risposta = JSON.parse(creaRapportoPython(
      testo,
      JSON.stringify(scelte),
      JSON.stringify(interpretazione),
      nomeFile,
      JSON.stringify(importazione)
    ));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta.rapporto;
  }

  async function analizzaDiagnosi(testo, scelte, nomi, importazione = {}) {
    await ready;
    const risposta = JSON.parse(analizzaDiagnosiPython(
      testo, JSON.stringify(scelte), JSON.stringify(nomi),
      JSON.stringify(importazione)
    ));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta;
  }

  // Il modulo delle misure viene caricato alla prima richiesta,
  // riutilizzando l'interprete Python del CSV.
  async function caricaMisure() {
    await ready;
    const risposta = await fetch("python/misure.py?v=20261217-hierarchy2", {cache: "no-cache"});
    if (!risposta.ok) throw new Error("Non è stato possibile caricare le misure Python.");
    const codice = await risposta.text();
    // Namespace separato per non alterare le funzioni del preprocessing.
    const spazio = runtimePython.runPython("dict()");
    try {
      await runtimePython.runPythonAsync(codice, {globals: spazio});
      return {
        binaria: spazio.get("calcola_binaria_json"),
        minkowski: spazio.get("calcola_minkowski_json"),
        altreNumeriche: spazio.get("calcola_altre_numeriche_json"),
        correlazione: spazio.get("calcola_correlazione_json"),
        stringa: spazio.get("calcola_stringa_json"),
        gerarchica: spazio.get("calcola_gerarchica_json")
      };
    } finally {
      spazio.destroy();
    }
  }

  async function calcolaMisura(famiglia, tipo, x, y, parametri = {}) {
    if (!caricamentoMisure) caricamentoMisure = caricaMisure();
    let calcola;
    try {
      calcola = (await caricamentoMisure)[famiglia];
    } catch (causa) {
      caricamentoMisure = null;
      const errore = new Error("Motore Python delle misure non disponibile.", {cause: causa});
      errore.motoreNonDisponibile = true;
      throw errore;
    }
    const risposta = JSON.parse(calcola(tipo, JSON.stringify(x),
      JSON.stringify(y), JSON.stringify(parametri)));
    if (!risposta.ok) throw new Error(risposta.errore);
    return risposta.risultato;
  }

  const calcolaBinaria = (...args) => calcolaMisura("binaria", ...args);
  const calcolaMinkowski = (...args) => calcolaMisura("minkowski", ...args);
  const calcolaAltreNumeriche = (...args) => calcolaMisura("altreNumeriche", ...args);
  const calcolaCorrelazione = (...args) => calcolaMisura("correlazione", ...args);
  const calcolaStringa = (...args) => calcolaMisura("stringa", ...args);

  const calcolaGerarchica = (...args) => calcolaMisura("gerarchica", ...args);

  window.Preprocessing = { ready, anteprimaImportazione, preparaTabella, creaCsv, creaPiano, calcolaMatrice, creaRapporto, analizzaDiagnosi, calcolaBinaria, calcolaMinkowski, calcolaAltreNumeriche, calcolaCorrelazione, calcolaStringa, calcolaGerarchica };
})();
