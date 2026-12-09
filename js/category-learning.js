"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const ROWS = [
    {id:1,name:"A",color:"Rosso",material:"Legno",price:120},
    {id:2,name:"B",color:"Rosa",material:"Bambù",price:110},
    {id:3,name:"C",color:"Blu",material:"Metallo",price:150},
    {id:4,name:"D",color:"Viola",material:"Legno",price:90},
    {id:5,name:"E",color:"Rosso",material:"Metallo",price:140},
    {id:6,name:"F",color:"Blu",material:"Bambù",price:100},
    {id:7,name:"G",color:"Rosa",material:"Legno",price:130},
    {id:8,name:"H",color:"Viola",material:"Metallo",price:80}
  ];
  const BLOCKS = [
    {key:"color",label:"Colore",type:"categorical"},
    {key:"material",label:"Materiale",type:"categorical"},
    {key:"price",label:"Prezzo",type:"numeric"}
  ];
  const state = {
    scaling:{price:"minmax"},
    meaningIndex:0,
    decisions:{},
    local:null,
    trainingBlocks:[],
    answers:[],
    selected:new Set(),
    current:[],
    triples:[],
    tripleIndex:0
  };

  function showStage(id) {
    for (const stage of ["block-stage","scaling-stage","meaning-stage","local-similarity","comparison-stage","completion-stage"]) {
      $(stage).hidden = stage !== id;
    }
    $(id).scrollIntoView({behavior:"smooth",block:"start"});
  }

  function table(headers, data, className="data-table") {
    const t=document.createElement("table"); t.className=className;
    const thead=t.createTHead(), hr=thead.insertRow();
    headers.forEach(value=>{const th=document.createElement("th");th.textContent=value;hr.append(th);});
    const body=t.createTBody();
    data.forEach(row=>{const tr=body.insertRow();row.forEach((value,i)=>{const cell=i===0?document.createElement("th"):document.createElement("td");if(i===0)cell.scope="row";cell.textContent=value;tr.append(cell);});});
    return t;
  }

  $("dataset-preview").append(table(
    ["Prodotto","Colore","Materiale","Prezzo"],
    ROWS.map(row=>[row.name,row.color,row.material,String(row.price)])
  ));

  $("block-body").innerHTML = BLOCKS.map(block =>
    "<tr><th scope=\"row\">"+block.label+"</th><td>"+(block.type==="categorical"?"Categoriale":"Numerico")+
    "</td><td>Blocco indipendente · "+block.label+"</td></tr>"
  ).join("");

  function scalingName(method) {
    return {minmax:"Min–max",zscore:"Z-score",robust:"Mediana e IQR",maxabs:"Max-abs",none:"Valori originali"}[method] || method;
  }
  function renderScaling() {
    $("scaling-body").innerHTML = BLOCKS.map(block => {
      if (block.type === "categorical") return "<tr><th scope=\"row\">"+block.label+"</th><td>Categoriale</td><td>Nessun riscalamento · categorie</td></tr>";
      const method=state.scaling[block.key] || "minmax";
      return "<tr><th scope=\"row\">"+block.label+"</th><td>Numerico</td><td class=\"category-scale\"><select data-scale=\""+block.key+"\">"+
        ["minmax","zscore","robust","maxabs","none"].map(value=>"<option value=\""+value+"\""+(value===method?" selected":"")+">"+scalingName(value)+(value==="minmax"?" (suggerito)":"")+"</option>").join("")+
        "</select></td></tr>";
    }).join("");
  }
  renderScaling();

  function numericValues(key) { return ROWS.map(row=>Number(row[key])); }
  function quantile(values,p) {
    const sorted=[...values].sort((a,b)=>a-b), position=(sorted.length-1)*p, lo=Math.floor(position), hi=Math.ceil(position);
    return sorted[lo]+(sorted[hi]-sorted[lo])*(position-lo);
  }
  function scaledValues(key, method) {
    const values=numericValues(key);
    if(method==="zscore") {
      const mean=values.reduce((a,b)=>a+b,0)/values.length;
      const sd=Math.sqrt(values.reduce((sum,v)=>sum+(v-mean)**2,0)/values.length);
      return values.map(v=>sd?(v-mean)/sd:0);
    }
    if(method==="robust") {
      const med=quantile(values,.5), span=quantile(values,.75)-quantile(values,.25);
      return values.map(v=>span?(v-med)/span:0);
    }
    if(method==="maxabs") {
      const max=Math.max(...values.map(Math.abs)); return values.map(v=>max?v/max:0);
    }
    if(method==="minmax") {
      const min=Math.min(...values), span=Math.max(...values)-min; return values.map(v=>span?(v-min)/span:0);
    }
    return values;
  }

  $("confirm-blocks").onclick=()=>showStage("scaling-stage");
  document.querySelectorAll("[data-back]").forEach(button=>button.onclick=()=>showStage(button.dataset.back));
  $("scaling-body").onchange=event=>{
    const select=event.target.closest("select[data-scale]"); if(!select)return;
    state.scaling[select.dataset.scale]=select.value;
  };
  $("confirm-scaling").onclick=()=>{state.meaningIndex=0;renderMeaning();showStage("meaning-stage");};

  function renderMeaning() {
    const block=BLOCKS[state.meaningIndex];
    if(!block){startGlobal();return;}
    $("meaning-progress").textContent="Blocco "+(state.meaningIndex+1)+" di "+BLOCKS.length+" · "+block.label;
    $("meaning-back").textContent=state.meaningIndex===0?"Indietro: riscalamento":"Blocco precedente";
    if(block.type==="categorical") {
      $("meaning-content").innerHTML =
        '<section class="meaning-item category-question"><h3>'+block.label+'</h3>'+
        '<p class="meaning-columns">I valori di questa colonna rappresentano categorie.</p>'+
        '<h4>Come vuoi confrontare categorie diverse?</h4>'+
        '<button type="button" data-category-choice="matching">Considerale tutte ugualmente diverse</button>'+
        '<button type="button" data-category-choice="custom">Definisci tu quanto sono simili</button></section>';
    } else {
      $("meaning-content").innerHTML =
        '<section class="meaning-item category-question"><h3>'+block.label+'</h3>'+
        '<p class="meaning-columns">Una quantità numerica.</p>'+
        '<h4>Lo zero significa che questa quantità è assente?</h4>'+
        '<button type="button" data-numeric-choice="yes">Sì</button>'+
        '<button type="button" data-numeric-choice="no">No</button>'+
        '<button type="button" data-numeric-choice="unsure">Non sono sicuro</button></section>';
    }
    $("meaning-error").hidden=true;
  }

  function setCategoricalMatching(block) {
    state.decisions[block.key]={mode:"matching"};
    state.meaningIndex++;renderMeaning();
  }
  function beginLocal(block) {
    const categories=[...new Set(ROWS.map(row=>row[block.key]))];
    const pairs=[];
    for(let i=0;i<categories.length;i++) for(let j=i+1;j<categories.length;j++) pairs.push([categories[i],categories[j]]);
    state.local={block,pairs,scores:Array(pairs.length).fill(null),index:0};
    renderLocal();showStage("local-similarity");
  }
  $("meaning-content").onclick=event=>{
    const block=BLOCKS[state.meaningIndex];
    const categoryChoice=event.target.closest("[data-category-choice]");
    if(categoryChoice) {
      if(categoryChoice.dataset.categoryChoice==="matching") setCategoricalMatching(block);
      else beginLocal(block);
      return;
    }
    const numericChoice=event.target.closest("[data-numeric-choice]");
    if(numericChoice) {
      state.decisions[block.key]={mode:"numeric",absence:numericChoice.dataset.numericChoice};
      state.meaningIndex++;renderMeaning();
    }
  };
  $("meaning-back").onclick=()=>{
    if(state.meaningIndex===0){showStage("scaling-stage");return;}
    state.meaningIndex--;renderMeaning();
  };

  function renderLocal() {
    const local=state.local, pair=local.pairs[local.index];
    $("local-progress").textContent=local.block.label+" · Confronto "+(local.index+1)+" di "+local.pairs.length;
    $("category-pair").innerHTML='<div class="category-value">'+pair[0]+'</div><div class="category-value">'+pair[1]+'</div>';
    $("similarity").value=String(local.scores[local.index]??.5);
    $("similarity").dispatchEvent(new Event("input"));
    $("local-confirm").textContent=local.index===local.pairs.length-1?"Concludi addestramento":"Conferma e continua";
  }
  $("similarity").oninput=()=>{$("score").textContent=Number($("similarity").value).toFixed(2).replace(".",",");};
  $("local-back").onclick=()=>{
    const local=state.local;
    if(local.index>0){local.index--;renderLocal();return;}
    showStage("meaning-stage");
  };
  $("local-confirm").onclick=()=>{
    const local=state.local;
    local.scores[local.index]=Number($("similarity").value);
    if(local.index<local.pairs.length-1){local.index++;renderLocal();return;}
    if(!local.scores.every(Number.isFinite))return;
    state.decisions[local.block.key]={
      mode:"custom",
      similarities:local.pairs.map(([a,b],i)=>({a,b,s:local.scores[i]}))
    };
    state.local=null;
    state.meaningIndex++;
    renderMeaning();
    if(BLOCKS[state.meaningIndex]) showStage("meaning-stage");
  };

  function buildTrainingBlocks() {
    return BLOCKS.map(block=>{
      const decision=state.decisions[block.key];
      if(block.type==="categorical") {
        return {
          id:block.key,label:block.label,
          candidateMeasures:[decision.mode==="custom"?"custom_category":"matching"],
          vectors:ROWS.map(row=>[String(row[block.key])]),
          ...(decision.mode==="custom"?{categorySimilarities:decision.similarities}: {})
        };
      }
      const scaled=scaledValues(block.key,state.scaling[block.key]||"minmax");
      let measures=["manhattan","euclidean"];
      if(decision?.absence==="yes" && scaled.every(v=>v>=0)) measures.push("canberra","braycurtis");
      if(decision?.absence==="unsure" && scaled.every(v=>v>=0)) measures.push("canberra","braycurtis");
      return {id:block.key,label:block.label,candidateMeasures:[...new Set(measures)],vectors:scaled.map(v=>[v])};
    });
  }

  function startGlobal() {
    try {
      state.trainingBlocks=buildTrainingBlocks();
    } catch(error) {
      $("meaning-error").textContent=error.message;$("meaning-error").hidden=false;showStage("meaning-stage");return;
    }
    state.triples=[];
    for(let i=0;i<ROWS.length;i++)for(let j=i+1;j<ROWS.length;j++)for(let k=j+1;k<ROWS.length;k++)state.triples.push([i,j,k]);
    for(let i=state.triples.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[state.triples[i],state.triples[j]]=[state.triples[j],state.triples[i]];}
    state.tripleIndex=0;state.answers=[];renderComparison();showStage("comparison-stage");
  }

  function productCard(row) {
    return '<button class="candidate-card" type="button" data-id="'+row.id+'" aria-pressed="false">'+
      '<span class="selection-mark" aria-hidden="true">✓</span><span class="candidate-content">'+
      '<span class="candidate-title">Prodotto '+row.name+'</span><span class="product-fields">'+
      '<span><strong>Colore:</strong> '+row.color+'</span><span><strong>Materiale:</strong> '+row.material+'</span><span><strong>Prezzo:</strong> '+row.price+'</span>'+
      '</span></span></button>';
  }
  function renderComparison() {
    const indices=state.triples[state.tripleIndex++%state.triples.length];
    state.current=indices.map(i=>ROWS[i]); state.selected.clear();
    const step=state.answers.length+1;
    $("comparison-counter").textContent="Confronto "+step+" · "+step+" di 10";
    $("comparison-progress").style.width=(step*10)+"%";
    $("product-candidates").innerHTML=state.current.map(productCard).join("");
    $("next-comparison").disabled=true;
  }
  function updateSelection() {
    $("next-comparison").disabled=state.selected.size!==2;
    $("product-candidates").querySelectorAll(".candidate-card").forEach(card=>{
      const selected=state.selected.has(Number(card.dataset.id));
      card.setAttribute("aria-pressed",String(selected));
      card.classList.toggle("selection-locked",state.selected.size===2&&!selected);
    });
  }
  $("product-candidates").onclick=event=>{
    const card=event.target.closest(".candidate-card");if(!card)return;
    const id=Number(card.dataset.id);
    if(state.selected.has(id))state.selected.delete(id);else if(state.selected.size<2)state.selected.add(id);
    updateSelection();
  };
  $("skip-comparison").onclick=renderComparison;
  $("next-comparison").onclick=()=>{
    if(state.selected.size!==2)return;
    const chosen=[...state.selected];
    const excluded=state.current.find(row=>!state.selected.has(row.id)).id;
    state.answers.push({step:state.answers.length+1,candidates:state.current.map(row=>row.id),chosen,excluded});
    if(state.answers.length<10){renderComparison();return;}
    renderResult();showStage("completion-stage");
  };

  function renderResult() {
    try {
      const result=window.LearningTrainer.train({rowIds:ROWS.map(row=>row.id),blocks:state.trainingBlocks,answers:state.answers,gamma:.05,lambda:.01});
      $("result-summary").textContent="La distanza rispetta "+result.respected+" delle "+result.total+" scelte.";
      $("result-measures").replaceChildren(table(["Blocco","Misura scelta","Peso"],result.blocks.map(block=>[block.label,block.measureLabel,(100*block.weight).toFixed(1)+"%"])));
      const matrix=table(["Prodotto",...ROWS.map(row=>row.name)],result.rankMatrix.map((r,i)=>[ROWS[i].name,...r]),"rank-table");
      function makeButton(cell,index) {
        const button=document.createElement("button");button.type="button";button.className="rank-row-button";button.textContent=ROWS[index].name;
        button.setAttribute("aria-label","Mostra la classifica del prodotto "+ROWS[index].name);
        button.onclick=()=>showNearest(index,result);cell.replaceChildren(button);
      }
      ROWS.forEach((_,i)=>{makeButton(matrix.tHead.rows[0].cells[i+1],i);makeButton(matrix.tBodies[0].rows[i].cells[0],i);});
      $("rank-wrap").replaceChildren(matrix);$("nearest-result").hidden=true;
    } catch(error) {
      $("result-summary").textContent=error.message;
      $("result-measures").replaceChildren();$("rank-wrap").replaceChildren();$("nearest-result").hidden=true;
    }
  }
  function showNearest(index,result) {
    const ordered=ROWS.map((row,j)=>({row,j,rank:result.rankMatrix[index][j]})).filter(item=>item.j!==index).sort((a,b)=>a.rank-b.rank||a.j-b.j);
    $("nearest-title").textContent="Prodotti più vicini a "+ROWS[index].name;
    $("nearest-wrap").replaceChildren(table(["Rango","Prodotto","Colore","Materiale","Prezzo"],ordered.map(item=>[item.rank,item.row.name,item.row.color,item.row.material,item.row.price]),"rank-table nearest-table"));
    $("nearest-result").hidden=false;$("nearest-result").scrollIntoView({behavior:"smooth",block:"start"});
  }
  $("restart").onclick=()=>location.reload();
})();