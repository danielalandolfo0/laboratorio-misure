"use strict";

(() => {
  const T = window.LearningTrainer;
  const byId = id => document.getElementById(id);
  const form = byId("hierarchy-form");
  const format = value => String(Number(value.toPrecision(6))).replace(".", ",");
  function calculate() {
    byId("hierarchy-error").textContent = "";
    byId("hierarchy-result").hidden = true;
    try {
      const paths = ["code-a","code-b"].map(id => T.atcPath(byId(id).value.trim().toUpperCase()));
      const weights = Array.from({length:5}, (_,i) => Number(byId("weight-"+(i+1)).value));
      const depth = T.lcaDepth(paths[0], paths[1]);
      const uniform = T.hierarchyDistance(...paths);
      const weighted = T.hierarchyDistance(...paths, weights);
      const matching = T.hierarchyMatrix(paths,null,true)[0][1];
      byId("path-a").textContent = paths[0].join(" / ");
      byId("path-b").textContent = paths[1].join(" / ");
      byId("lca-depth").textContent = depth;
      byId("matching").textContent = format(matching);
      byId("rada").textContent = format(uniform);
      byId("weighted").textContent = format(weighted);
      byId("hierarchy-result").hidden = false;
    } catch (error) {
      byId("hierarchy-error").textContent = error.message;
    }
  }
  form.addEventListener("submit", event => { event.preventDefault(); calculate(); });
  form.addEventListener("input", () => { byId("hierarchy-result").hidden = true; byId("hierarchy-error").textContent = ""; });
  calculate();
})();
