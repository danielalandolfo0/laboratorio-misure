"use strict";

(() => {
  const LABELS = Object.freeze({
    manhattan:"Manhattan", euclidean:"Euclidea", chebyshev:"Chebyshev",
    minkowski:"Minkowski (p = 3)", mahalanobis:"Mahalanobis", canberra:"Canberra",
    braycurtis:"Bray–Curtis", hellinger:"Hellinger", jensen_shannon:"Jensen–Shannon",
    aitchison:"Aitchison", cosine:"Coseno", correlation:"Correlazione",
    pointwise:"Punto per punto", dtw:"DTW", lcss:"LCSS", hamming:"Hamming",
    jaccard:"Jaccard", custom_category:"Similarità personalizzata", custom_block:"Dissimilarità del blocco", matching:"Matching", ordinal_steps:"Livelli ordinati",
    exact:"Confronto esatto", hamming_string:"Hamming", levenshtein:"Levenshtein",
    damerau_levenshtein:"Damerau–Levenshtein", gower:"Gower",
    hierarchy_rada:"Rada normalizzata", hierarchy_rada_weighted:"Rada pesata normalizzata", hierarchy_matching:"Matching dei percorsi"
  });

  const dot = (a,b) => a.reduce((sum,value,index) => sum + value * b[index], 0);
  const sum = values => values.reduce((total,value) => total + value, 0);

  function prepareMahalanobis(vectors) {
    if(!vectors.length||!vectors[0].length||vectors.length<=vectors[0].length)return null;
    const p=vectors[0].length,n=vectors.length,params=[];
    for(let j=0;j<p;j++){
      const column=vectors.map(v=>v[j]);
      let pre=1,origin=column[0],diff=column.map(v=>v-origin);
      if(diff.some(v=>!Number.isFinite(v))){
        pre=maxAbs(column);
        origin=origin/pre;
        diff=column.map(v=>v/pre-origin);
      }
      const scale=maxAbs(diff);
      if(!scale)return null;
      params.push([pre,origin,scale]);
    }
    const transform=v=>params.map(([pre,origin,scale],j)=>(v[j]/pre-origin)/scale);
    const rows=vectors.map(transform);
    const means=Array.from({length:p},(_,j)=>sum(rows.map(r=>r[j]))/n);
    const cov=means.map((_,i)=>means.map((__,j)=>
      sum(rows.map(r=>(r[i]-means[i])*(r[j]-means[j])))/n));
    const tol=1e-10*cov.reduce((m,r)=>Math.max(m,maxAbs(r)),0);
    const L=Array.from({length:p},()=>Array(p).fill(0));
    for(let i=0;i<p;i++)for(let j=0;j<=i;j++){
      let residual=cov[i][j];
      for(let k=0;k<j;k++)residual-=L[i][k]*L[j][k];
      if(i===j){
        if(!(residual>tol))return null;
        L[i][j]=Math.sqrt(residual);
      }else L[i][j]=residual/L[j][j];
    }
    return {transform,L};
  }

  function closure(vector) {
    if (vector.some(value => value < 0)) return null;
    const total = sum(vector);
    return total > 0 ? vector.map(value => value / total) : null;
  }

  function maxAbs(v) {
    return v.reduce((m,x)=>Math.max(m,Math.abs(x)),0);
  }
  function scaledCosine(x,y) {
    const sx=maxAbs(x),sy=maxAbs(y);
    if (!sx || !sy) return null;
    const a=x.map(v=>v/sx), b=y.map(v=>v/sy);
    return dot(a,b)/Math.sqrt(dot(a,a)*dot(b,b));
  }
  function cosine(a,b) {
    const den=Math.sqrt(dot(a,a)*dot(b,b));
    if(Number.isFinite(den)&&den>1e-12){
      const r=dot(a,b)/den;
      if(Number.isFinite(r))return r;
    }
    return scaledCosine(a,b);
  }
  function centerScaled(v) {
    const origin=v[0];
    let d=v.map(x=>x-origin);
    if(d.some(x=>!Number.isFinite(x))){
      const scale=maxAbs(v);
      d=v.map(x=>x/scale-origin/scale);
    }
    const scale=maxAbs(d);
    if(!scale)return d;
    d=d.map(x=>x/scale);
    const mean=sum(d)/d.length;
    return d.map(x=>x-mean);
  }
  function correlation(a,b) {
    if(a.every(v=>v===a[0])||b.every(v=>v===b[0]))return null;
    const averageA = sum(a) / a.length;
    const averageB = sum(b) / b.length;
    const centeredA = a.map(value => value - averageA);
    const centeredB = b.map(value => value - averageB);
    const den=Math.sqrt(dot(centeredA,centeredA)*dot(centeredB,centeredB));
    if(Number.isFinite(den)&&den>1e-12
        &&maxAbs(centeredA)>1e-6*maxAbs(a)
        &&maxAbs(centeredB)>1e-6*maxAbs(b)){
      const r=dot(centeredA,centeredB)/den;
      if(Number.isFinite(r))return r;
    }
    return scaledCosine(centerScaled(a),centerScaled(b));
  }

  function dtwDistance(a,b) {
    const rows = a.length + 1;
    const columns = b.length + 1;
    const table = Array.from({length:rows},() => Array(columns).fill(Infinity));
    table[0][0] = 0;
    for (let i = 1; i < rows; i++) for (let j = 1; j < columns; j++)
      table[i][j] = Math.abs(a[i - 1] - b[j - 1]) +
        Math.min(table[i - 1][j],table[i][j - 1],table[i - 1][j - 1]);
    return table[a.length][b.length] / (a.length + b.length);
  }

  function lcssDistance(a,b) {
    const epsilon = .5;
    const table = Array.from({length:a.length + 1},() => Array(b.length + 1).fill(0));
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++)
      table[i][j] = Math.abs(a[i - 1] - b[j - 1]) <= epsilon
        ? table[i - 1][j - 1] + 1
        : Math.max(table[i - 1][j],table[i][j - 1]);
    return 1 - table[a.length][b.length] / Math.min(a.length,b.length);
  }

  function distanceFunction(id,vectors) {
    const prepared = id === "mahalanobis" ? prepareMahalanobis(vectors) : null;
    if (id === "mahalanobis" && !prepared) return null;
    return (a,b) => {
      if (id === "manhattan") return sum(a.map((value,i) => Math.abs(value - b[i])));
      if (id === "euclidean" || id === "pointwise")
        return Math.sqrt(sum(a.map((value,i) => (value - b[i]) ** 2)));
      if (id === "chebyshev") return Math.max(...a.map((value,i) => Math.abs(value - b[i])));
      if (id === "minkowski") return sum(a.map((value,i) => Math.abs(value - b[i]) ** 3)) ** (1 / 3);
      if (id === "mahalanobis") {
        const x=prepared.transform(a),y=prepared.transform(b),L=prepared.L,z=[];
        for(let i=0;i<x.length;i++){
          let residual=x[i]-y[i];
          for(let k=0;k<i;k++)residual-=L[i][k]*z[k];
          z.push(residual/L[i][i]);
        }
        return Math.sqrt(dot(z,z));
      }
      if (id === "canberra") return sum(a.map((value,i) => {
        const denominator = Math.abs(value) + Math.abs(b[i]);
        return denominator ? Math.abs(value - b[i]) / denominator : 0;
      }));
      if (id === "braycurtis") {
        if (a.some(value => value < 0) || b.some(value => value < 0)) return null;
        const denominator = sum(a) + sum(b);
        return denominator ? sum(a.map((value,i) => Math.abs(value - b[i]))) / denominator : 0;
      }
      if (id === "hellinger") {
        const p = closure(a), q = closure(b);
        return p && q ? Math.sqrt(sum(p.map((value,i) => (Math.sqrt(value) - Math.sqrt(q[i])) ** 2))) / Math.sqrt(2) : null;
      }
      if (id === "jensen_shannon") {
        const p = closure(a), q = closure(b);
        if (!p || !q) return null;
        const middle = p.map((value,i) => (value + q[i]) / 2);
        const kl = (x,y) => sum(x.map((value,i) => value > 0 ? value * Math.log(value / y[i]) : 0));
        return Math.sqrt(Math.max(0,(kl(p,middle) + kl(q,middle)) / 2));
      }
      if (id === "aitchison") {
        if (a.some(value => value <= 0) || b.some(value => value <= 0)) return null;
        const clr = vector => {
          const logs = vector.map(Math.log);
          const average = sum(logs) / logs.length;
          return logs.map(value => value - average);
        };
        const x = clr(a), y = clr(b);
        return Math.sqrt(sum(x.map((value,i) => (value - y[i]) ** 2)));
      }
      if (id === "cosine") {
        const value = cosine(a,b);
        return value === null ? null : 1 - Math.max(-1,Math.min(1,value));
      }
      if (id === "correlation") {
        const value = correlation(a,b);
        return value === null ? null : 1 - Math.max(-1,Math.min(1,value));
      }
      if (id === "dtw") return dtwDistance(a,b);
      if (id === "lcss") return lcssDistance(a,b);
      if (id === "matching" || id === "exact") return sum(a.map((value,i) => value === b[i] ? 0 : 1)) / a.length;
      if (id === "hamming") return sum(a.map((value,i) => value === b[i] ? 0 : 1)) / a.length;
      if (id === "jaccard") {
        let intersection = 0, union = 0;
        for (let i = 0; i < a.length; i++) {
          if (a[i] || b[i]) union++;
          if (a[i] && b[i]) intersection++;
        }
        return union ? 1 - intersection / union : 0;
      }
      return null;
    };
  }

  // Percorsi equi-profondi: i nodi sono identificati dal prefisso, non dal singolo nome.
  function atcPath(code) {
    if(typeof code!=="string" || !/^[A-Z][0-9]{2}[A-Z]{2}[0-9]{2}$/.test(code) || code.length!==7)
      throw Error("È richiesto un codice ATC completo di sette caratteri.");
    return [code[0],code.slice(1,3),code[3],code[4],code.slice(5,7)];
  }
  function hierarchyCosts(paths,weights=null) {
    if(!Array.isArray(paths)||!paths.length||!Array.isArray(paths[0])||!paths[0].length)
      throw Error("Occorrono percorsi gerarchici non vuoti.");
    const h=paths[0].length;
    if(paths.some(p=>!Array.isArray(p)||p.length!==h||p.some(v=>typeof v!=="string"||!v.trim())))
      throw Error("I percorsi devono avere la stessa profondità e livelli testuali non vuoti.");
    if(weights===null)weights=Array(h).fill(1);
    if(!Array.isArray(weights)||weights.length!==h||weights.some(w=>!Number.isFinite(w)||w<=0))
      throw Error("Indicare un peso finito e strettamente positivo per ogni livello.");
    const max=Math.max(...weights),scaled=weights.map(w=>w/max);
    if(scaled.some(w=>w===0))throw Error("Rapporto tra pesi troppo piccolo per la precisione numerica.");
    const costs=Array(h+1).fill(0);
    for(let i=h-1;i>=0;i--)costs[i]=costs[i+1]+scaled[i];
    const normalized=costs.map(v=>v/costs[0]);
    if(normalized[h-1]===0)throw Error("Rapporto tra pesi troppo piccolo per la precisione numerica.");
    return normalized;
  }
  function lcaDepth(a,b) {
    let l=0;
    while(l<a.length && a[l]===b[l])l++;
    return l;
  }
  function hierarchyDistance(a,b,weights=null) {
    const costs=hierarchyCosts([a,b],weights);
    return costs[lcaDepth(a,b)];
  }
  function hierarchyMatrix(paths,weights=null,matching=false) {
    const costs=hierarchyCosts(paths,weights),n=paths.length,D=Array.from({length:n},()=>Array(n).fill(0));
    for(let i=0;i<n;i++)for(let j=i+1;j<n;j++){
      const l=lcaDepth(paths[i],paths[j]);
      D[i][j]=D[j][i]=matching?Number(l!==paths[i].length):costs[l];
    }
    return D;
  }
  function hierarchyOption(measure,vectors,block) {
    if(measure==="hierarchy_rada_weighted" && block.hierarchyWeights==null)
      throw Error("La Rada pesata richiede i pesi per livello.");
    return hierarchyMatrix(vectors,measure==="hierarchy_rada_weighted"?block.hierarchyWeights:null,measure==="hierarchy_matching");
  }

  function categoryMatrix(vectors, similarities) {
    if (!Array.isArray(similarities) || vectors.some(v => v.length !== 1 || typeof v[0] !== "string")) throw new Error("Configurazione categoriale non valida.");
    const categories = [...new Set(vectors.map(v => v[0]))];
    const index = new Map(categories.map((c,i) => [c,i]));
    const matrix = categories.map(() => categories.map(() => null));
    categories.forEach((_,i) => { matrix[i][i] = 0; });
    for (const {a,b,s} of similarities) {
      const i = index.get(a), j = index.get(b);
      if (i === undefined || j === undefined || i === j || matrix[i][j] !== null || !Number.isFinite(s) || s < 0 || s > 1)
        throw new Error("Confronto categoriale non valido o duplicato.");
      matrix[i][j] = matrix[j][i] = 1-s;
    }
    if (matrix.some(row => row.includes(null))) throw new Error("Completa tutti i confronti tra categorie.");
    return vectors.map(a => vectors.map(b => matrix[index.get(a[0])][index.get(b[0])]));
  }

  function normalizedMatrix(vectors,measure) {
    const distance = distanceFunction(measure,vectors);
    if (!distance) return null;
    const n = vectors.length;
    const matrix = Array.from({length:n},() => Array(n).fill(0));
    let maximum = 0;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const value = distance(vectors[i],vectors[j]);
      if (value === null || !Number.isFinite(value)) return null;
      matrix[i][j] = matrix[j][i] = value;
      maximum = Math.max(maximum,value);
    }
    // Evita di amplificare residui di arrotondamento di Aitchison.
    if (measure === "aitchison" && maximum <= 1e-12) return Array.from({length:n}, () => Array(n).fill(0));
    if (maximum > 0) for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) matrix[i][j] /= maximum;
    return matrix;
  }

  function projectSimplex(values) {
    const sorted = [...values].sort((a,b) => b - a);
    let running = 0, rho = 0;
    for (let i = 0; i < sorted.length; i++) {
      running += sorted[i];
      if (sorted[i] - (running - 1) / (i + 1) > 0) rho = i + 1;
    }
    const threshold = (sum(sorted.slice(0,rho)) - 1) / rho;
    return values.map(value => Math.max(0,value - threshold));
  }

  function objective(weights,deltas,gamma,lambda) {
    const hinge = deltas.length ? sum(deltas.map(delta => Math.max(0,gamma + dot(weights,delta)))) / deltas.length : 0;
    const uniform = 1 / weights.length;
    return hinge + lambda * sum(weights.map(weight => (weight - uniform) ** 2));
  }

  function optimizeWeights(deltas,dimensions,gamma,lambda) {
    let weights = Array(dimensions).fill(1 / dimensions);
    let best = [...weights], bestValue = objective(weights,deltas,gamma,lambda);
    for (let iteration = 0; iteration < 1800; iteration++) {
      const gradient = Array(dimensions).fill(0);
      for (const delta of deltas) if (gamma + dot(weights,delta) > 0)
        for (let r = 0; r < dimensions; r++) gradient[r] += delta[r] / deltas.length;
      const uniform = 1 / dimensions;
      for (let r = 0; r < dimensions; r++) gradient[r] += 2 * lambda * (weights[r] - uniform);
      const rate = .18 / Math.sqrt(iteration + 1);
      weights = projectSimplex(weights.map((weight,r) => weight - rate * gradient[r]));
      const value = objective(weights,deltas,gamma,lambda);
      if (value < bestValue) { bestValue = value; best = [...weights]; }
    }
    return {weights:best,objective:bestValue};
  }

  function configurations(options,index=0,current=[],result=[]) {
    if (index === options.length) { result.push([...current]); return result; }
    for (const option of options[index]) {
      current.push(option);
      configurations(options,index + 1,current,result);
      current.pop();
    }
    return result;
  }

  function configurationCount(options) {
    return options.reduce((total,choices) => total * choices.length,1);
  }

  function pairKey(first,second) {
    return first < second ? first + ":" + second : second + ":" + first;
  }

  function consistentConstraints(answers) {
    const constraints = [];
    const directions = new Set();
    for (const answer of answers) {
      const [a,b] = answer.chosen;
      const selected = pairKey(a,b);
      for (const alternative of [pairKey(a,answer.excluded), pairKey(b,answer.excluded)]) {
        const key = selected + "<" + alternative;
        constraints.push({left:selected,right:alternative,answer});
        directions.add(key);
      }
    }
    const contradictory = new Set();
    for (const constraint of constraints) {
      const key = constraint.left + "<" + constraint.right;
      const reverse = constraint.right + "<" + constraint.left;
      if (directions.has(reverse)) {
        contradictory.add(key);
        contradictory.add(reverse);
      }
    }
    return {
      retained:constraints.filter(constraint => !contradictory.has(constraint.left + "<" + constraint.right)),
      removed:constraints.filter(constraint => contradictory.has(constraint.left + "<" + constraint.right)).length
    };
  }

  function pairIndices(key,indexById) {
    const [first,second] = key.split(":").map(Number);
    return [indexById.get(first),indexById.get(second)];
  }

  // Solo fallback: replica il riscalamento Python sui vettori grezzi.
  function scaleVectors(vectors, method) {
    if (!vectors.length || !vectors[0].length || vectors.some(v=>v.length!==vectors[0].length || v.some(x=>typeof x!=="number"||!Number.isFinite(x))))
      throw Error("Il blocco da riscalare deve essere numerico, finito e rettangolare.");
    const columns=vectors[0].map((_,j)=>vectors.map(v=>v[j]));
    const scaled=columns.map(values=>{
      if(method==="none")return values;
      let center=0, span;
      if(method==="zscore"){
        center=values.reduce((a,b)=>a+b,0)/values.length;
        span=Math.sqrt(values.reduce((a,b)=>a+(b-center)**2,0)/values.length);
      }else if(method==="maxabs"){
        span=Math.max(...values.map(Math.abs));
      }else if(method==="robust"||method==="minmax"){
        const sorted=[...values].sort((a,b)=>a-b);
        const quantile=p=>{const k=(sorted.length-1)*p,lo=Math.floor(k);return sorted[lo]+(sorted[Math.ceil(k)]-sorted[lo])*(k-lo);};
        center=method==="robust"?quantile(.5):sorted[0];
        span=method==="robust"?quantile(.75)-quantile(.25):sorted.at(-1)-sorted[0];
      }else throw Error("Metodo di riscalamento non riconosciuto.");
      const result=values.map(v=>span?(v-center)/span:0);
      if(result.some(v=>!Number.isFinite(v)))throw Error("Riscalamento non finito.");
      return result;
    });
    return vectors.map((_,i)=>scaled.map(c=>c[i]));
  }

  // Solo fallback: filtro preliminare sui dati grezzi, come nel nucleo Python.
  function fullScatterRank(vectors,p) {
    return !!prepareMahalanobis(vectors);
  }
  function filterDemoMeasures({vectors,candidateMeasures,dimension:p,binary=false}) {
    if(candidateMeasures.length&&candidateMeasures.every(m=>["hierarchy_rada","hierarchy_rada_weighted","hierarchy_matching"].includes(m))){
      hierarchyCosts(vectors);
      if(!Number.isInteger(p)||p!==vectors[0].length)throw Error("Dimensione della gerarchia non valida.");
      return [...candidateMeasures];
    }
    if(!Number.isInteger(p)||p<1||vectors.some(v=>v.length!==p||v.some(x=>typeof x!=="number"||!Number.isFinite(x))))
      throw Error("Vettori del blocco non validi.");
    if(binary)return [...candidateMeasures];
    const excluded=new Set();
    if(p===1)for(const m of ["chebyshev","minkowski","mahalanobis"])excluded.add(m);
    if(vectors.some(v=>v.some(x=>x<0)))for(const m of ["canberra","braycurtis","hellinger","jensen_shannon","aitchison"])excluded.add(m);
    if(vectors.some(v=>v.some(x=>x<=0)))excluded.add("aitchison");
    if(p>1&&candidateMeasures.includes("mahalanobis")&&!fullScatterRank(vectors,p))excluded.add("mahalanobis");
    if(vectors.some(v=>v.every(x=>x===0)))excluded.add("cosine");
    if(vectors.some(v=>v.every(x=>x===v[0])))excluded.add("correlation");
    return candidateMeasures.filter(m=>!excluded.has(m));
  }
  function mixedBlockMatrix(vectors,components) {
    if (!vectors.length || !components.length || vectors.some(v=>v.length!==components.length))
      throw Error("Componenti del blocco misto non compatibili con i vettori.");
    const matrices=components.map((c,j)=>{
      const column=vectors.map(v=>[v[j]]);
      if(c.type==="numeric")return normalizedMatrix(scaleVectors(column,c.scaling),"manhattan");
      if(c.type==="categorical"){
        if(Object.hasOwn(c,"categorySimilarities"))return categoryMatrix(column,c.categorySimilarities);
        if(column.some(v=>typeof v[0]!=="string"))throw Error("La componente categoriale richiede stringhe.");
        return normalizedMatrix(column,"matching");
      }
      throw Error("Tipo di componente del blocco non riconosciuto.");
    });
    if(matrices.some(m=>!m))throw Error("Dissimilarità di una componente del blocco non calcolabile.");
    return vectors.map((_,i)=>vectors.map((__,j)=>matrices.reduce((s,m)=>s+m[i][j],0)/matrices.length));
  }

  function train({rowIds,blocks,answers,gamma=.05,lambda=.01}) {
    if (!answers.length) throw new Error("Non ci sono scelte da utilizzare.");
    const indexById = new Map(rowIds.map((id,index) => [id,index]));
    const constraints = consistentConstraints(answers);
    if (!constraints.retained.length)
      throw new Error("Le scelte producono soltanto disuguaglianze contraddittorie.");
    const prepared = blocks.map(block => {
      const hierarchical=block.candidateMeasures.some(m=>m.startsWith("hierarchy_"));
      if(hierarchical && (!block.candidateMeasures.every(m=>["hierarchy_rada","hierarchy_rada_weighted","hierarchy_matching"].includes(m)) || Object.hasOwn(block,"productAbsence")))
        throw Error("Un blocco gerarchico richiede soltanto misure gerarchiche.");
      if(hierarchical && Object.hasOwn(block,"scaling") && block.scaling!=="none")
        throw Error("I livelli gerarchici non devono essere riscalati.");
      const vectors = Object.hasOwn(block,"scaling") && !hierarchical ? scaleVectors(block.vectors,block.scaling) : block.vectors;
      const measures = [...block.candidateMeasures];
      if(Object.hasOwn(block,"productAbsence")){
        if(vectors.some(v=>v.length!==1)||!["yes","no","unsure"].includes(block.productAbsence))
          throw Error("Configurazione della quantità dei prodotti non valida.");
        if(["yes","unsure"].includes(block.productAbsence)&&vectors.every(v=>v[0]>=0))
          for(const m of ["canberra","braycurtis"])if(!measures.includes(m))measures.push(m);
      }
      const options = measures.map(measure => ({
        measure,
        matrix:["hierarchy_rada","hierarchy_rada_weighted","hierarchy_matching"].includes(measure) ? hierarchyOption(measure,vectors,block) : measure === "custom_category" ? categoryMatrix(vectors,block.categorySimilarities) : measure === "custom_block" ? (Object.hasOwn(block,"components") ? mixedBlockMatrix(vectors,block.components) : block.precomputedMatrix) : normalizedMatrix(vectors,measure)
      })).filter(option => option.matrix);
      if (!options.length) throw new Error('Nessuna misura calcolabile per il blocco “' + block.label + '”.');
      return {...block,options};
    });
    const optionGroups = prepared.map(block => block.options);
    const totalConfigurations = configurationCount(optionGroups);
    const evaluate = choice => {
      const deltas = [];
      for (const constraint of constraints.retained) {
        const [a,b] = pairIndices(constraint.left,indexById);
        const [c,d] = pairIndices(constraint.right,indexById);
        deltas.push(choice.map(option => option.matrix[a][b] - option.matrix[c][d]));
      }
      const fitted = optimizeWeights(deltas,prepared.length,gamma,lambda);
      return {choice:[...choice],weights:fitted.weights,objective:fitted.objective};
    };
    let best = null;
    if (totalConfigurations <= 256) {
      for (const choice of configurations(optionGroups)) {
        const fitted = evaluate(choice);
        if (!best || fitted.objective < best.objective - 1e-12) best = fitted;
      }
    } else {
      // Per molti blocchi la ricerca cartesiana cresce esponenzialmente. Si usa
      // una ricerca coordinata deterministica con più partenze, mantenendo una
      // sola misura per blocco e riottimizzando ogni volta i pesi sul simplesso.
      const starts = [optionGroups.map(options => options[0])];
      const maximumOptions = Math.max(...optionGroups.map(options => options.length));
      for (let seed=1; seed<Math.min(6,maximumOptions); seed++)
        starts.push(optionGroups.map(options => options[seed % options.length]));
      for (const start of starts) {
        let current = evaluate(start);
        for (let pass=0; pass<8; pass++) {
          let improved = false;
          for (let block=0; block<optionGroups.length; block++) {
            let localBest = current;
            for (const option of optionGroups[block]) {
              if (option === current.choice[block]) continue;
              const candidate = [...current.choice]; candidate[block] = option;
              const fitted = evaluate(candidate);
              if (fitted.objective < localBest.objective - 1e-12) localBest = fitted;
            }
            if (localBest !== current) { current = localBest; improved = true; }
          }
          if (!improved) break;
        }
        if (!best || current.objective < best.objective - 1e-12) best = current;
      }
    }
    let respected = 0;
    const combined = (i,j) => sum(best.choice.map((option,r) => best.weights[r] * option.matrix[i][j]));
    for (const answer of answers) {
      const a = indexById.get(answer.chosen[0]);
      const b = indexById.get(answer.chosen[1]);
      const c = indexById.get(answer.excluded);
      const selected = combined(a,b);
      if (selected <= combined(a,c) + 1e-12 && selected <= combined(b,c) + 1e-12) respected++;
    }
    const rankMatrix = rankRows(rowIds, combined);
    return {
      blocks:prepared.map((block,r) => ({
        id:block.id,
        label:block.label,
        measure:best.choice[r].measure,
        measureLabel:LABELS[best.choice[r].measure] || best.choice[r].measure,
        weight:best.weights[r]
      })),
      respected,
      total:answers.length,
      rate:respected / answers.length,
      objective:best.objective,
      configurations:totalConfigurations,
      searchStrategy:totalConfigurations <= 256 ? "exhaustive" : "coordinate_multistart",
      constraintsUsed:constraints.retained.length,
      contradictoryConstraintsRemoved:constraints.removed,
      rowIds:[...rowIds],
      rankMatrix
    };
  }

  // Ordine totale: riferimento, distanza, identificatore numerico.
  function rankRows(rowIds, distance) {
    return rowIds.map((_,i) => {
      const ordered = rowIds.map((id,j) => ({id,j,distance:distance(i,j)})).sort((a,b) => {
        if (a.j === i) return b.j === i ? 0 : -1;
        if (b.j === i) return 1;
        return (a.distance - b.distance) || (a.id - b.id);
      });
      const ranks = Array(rowIds.length);
      ordered.forEach((item,position) => { ranks[item.j] = position + 1; });
      return ranks;
    });
  }

  window.LearningTrainer = Object.freeze({train,labels:LABELS,consistentConstraints,filterDemoMeasures,atcPath,lcaDepth,hierarchyDistance,hierarchyMatrix});
})();
