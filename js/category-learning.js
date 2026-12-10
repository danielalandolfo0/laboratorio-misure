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
  const FEATURES = [
    {key:"color",label:"Colore",type:"categorical"},
    {key:"material",label:"Materiale",type:"categorical"},
    {key:"price",label:"Prezzo",type:"numeric"}
  ];
  const state = {
    assignments:Object.fromEntries(FEATURES.map(f=>[f.key,"independent"])),
    scaling:{}, decisions:{}, meaningQueue:[], meaningIndex:0, local:null,
    trainingBlocks:[], answers:[], selected:new Set(), current:[], triples:[], tripleIndex:0
  };

  function showStage(id) {
    for (const stage of ["block-stage","scaling-stage","meaning-stage","local-similarity","comparison-stage","completion-stage"]) $(stage).hidden = stage !== id;
    $("dataset-intro").hidden = id !== "block-stage";
    $(id).scrollIntoView({behavior:"smooth",block:"start"});
  }

  function table(headers,data,className="data-table") {
    const t=document.createElement("table");t.className=className;
    const h=t.createTHead().insertRow();headers.forEach(v=>{const th=document.createElement("th");th.textContent=v;h.append(th);});
    const body=t.createTBody();
    data.forEach(row=>{const tr=body.insertRow();row.forEach((v,i)=>{const c=i===0?document.createElement("th"):document.createElement("td");if(i===0)c.scope="row";c.textContent=v;tr.append(c);});});
    return t;
  }

  $("dataset-preview").append(table(["Prodotto","Colore","Materiale","Prezzo"],ROWS.map(r=>[r.name,r.color,r.material,String(r.price)])));

  function activeGroups() {
    const map=new Map();
    for(const feature of FEATURES) {
      const assigned=state.assignments[feature.key];
      const key=assigned==="independent"?feature.key:assigned;
      if(!map.has(key)) map.set(key,[]);
      map.get(key).push(feature);
    }
    return [...map].map(([key,features])=>{
      const target=FEATURES.find(f=>f.key===key);
      return {key,label:target?target.label:features.map(f=>f.label).join(" + "),features};
    });
  }

  function renderBlocks() {
    $("block-body").innerHTML=FEATURES.map(feature=>{
      const options=[
        ["independent","Caratteristica indipendente"],
        ...FEATURES.map(target=>[target.key,"Blocco "+target.label])
      ];
      return '<tr><th scope="row">'+feature.label+'</th><td>'+(feature.type==="categorical"?"Categoriale":"Numerico")+
        '</td><td><select class="group-assignment" data-feature="'+feature.key+'">'+
        options.map(([value,label])=>'<option value="'+value+'"'+(state.assignments[feature.key]===value?' selected':'')+'>'+label+'</option>').join("")+
        '</select></td></tr>';
    }).join("");
  }
  renderBlocks();

  function scalingName(method){return {minmax:"Min–max",zscore:"Z-score",robust:"Mediana e IQR",maxabs:"Max-abs",none:"Valori originali"}[method]||method;}
  function renderScaling() {
    $("scaling-body").innerHTML=activeGroups().map(group=>{
      const numeric=group.features.filter(f=>f.type==="numeric");
      const categorical=group.features.filter(f=>f.type==="categorical");
      const type=numeric.length&&categorical.length?"Misto":numeric.length?"Numerico":"Categoriale";
      if(!numeric.length) return '<tr><th scope="row">'+group.label+'</th><td>'+type+'</td><td>Nessun riscalamento · categorie</td></tr>';
      state.scaling[group.key] ??= "minmax";
      return '<tr><th scope="row">'+group.label+'<br><small>'+group.features.map(f=>f.label).join(" · ")+'</small></th><td>'+type+
        '</td><td class="category-scale"><select data-scale="'+group.key+'">'+
        ["minmax","zscore","robust","maxabs","none"].map(v=>'<option value="'+v+'"'+(state.scaling[group.key]===v?' selected':'')+'>'+scalingName(v)+(v==="minmax"?" (suggerito)":"")+'</option>').join("")+
        '</select></td></tr>';
    }).join("");
  }

  function values(feature){return ROWS.map(r=>Number(r[feature.key]));}
  function quantile(xs,p){const s=[...xs].sort((a,b)=>a-b),k=(s.length-1)*p,lo=Math.floor(k),hi=Math.ceil(k);return s[lo]+(s[hi]-s[lo])*(k-lo);}
  function scaled(feature,method){
    const xs=values(feature);
    if(method==="zscore"){const m=xs.reduce((a,b)=>a+b,0)/xs.length,sd=Math.sqrt(xs.reduce((q,x)=>q+(x-m)**2,0)/xs.length);return xs.map(x=>sd?(x-m)/sd:0);}
    if(method==="robust"){const m=quantile(xs,.5),span=quantile(xs,.75)-quantile(xs,.25);return xs.map(x=>span?(x-m)/span:0);}
    if(method==="maxabs"){const m=Math.max(...xs.map(Math.abs));return xs.map(x=>m?x/m:0);}
    if(method==="minmax"){const lo=Math.min(...xs),span=Math.max(...xs)-lo;return xs.map(x=>span?(x-lo)/span:0);}
    return xs;
  }

  $("block-body").onchange=event=>{
    const select=event.target.closest(".group-assignment");if(!select)return;
    state.assignments[select.dataset.feature]=select.value;
  };
  $("confirm-blocks").onclick=()=>{void window.LearningPython.prepara();renderScaling();showStage("scaling-stage");};
  document.querySelectorAll("[data-back]").forEach(button=>button.onclick=()=>showStage(button.dataset.back));
  $("scaling-body").onchange=event=>{const s=event.target.closest("select[data-scale]");if(s)state.scaling[s.dataset.scale]=s.value;};

  function buildMeaningQueue(){
    state.meaningQueue=[];
    activeGroups().forEach((group,groupIndex)=>group.features.forEach(feature=>state.meaningQueue.push({group,groupIndex,feature})));
  }
  $("confirm-scaling").onclick=()=>{buildMeaningQueue();state.meaningIndex=0;renderMeaning();showStage("meaning-stage");};

  function renderMeaning(){
    const item=state.meaningQueue[state.meaningIndex];
    if(!item){startGlobal();return;}
    const {group,groupIndex,feature}=item;
    $("meaning-progress").textContent="Blocco "+(groupIndex+1)+" di "+activeGroups().length+" · "+group.label+" · Colonna "+feature.label;
    $("meaning-back").textContent=state.meaningIndex===0?"Indietro: riscalamento":"Domanda precedente";
    if(feature.type==="categorical"){
      $("meaning-content").innerHTML='<section class="meaning-item category-question"><h3>'+group.label+'</h3><p class="meaning-columns">Colonna categoriale: '+feature.label+'</p>'+
        '<h4>Come vuoi confrontare categorie diverse in questa colonna?</h4>'+
        '<button type="button" data-choice="matching">Considerale tutte ugualmente diverse</button>'+
        '<button type="button" data-choice="custom">Definisci tu quanto sono simili</button></section>';
    } else {
      $("meaning-content").innerHTML='<section class="meaning-item category-question"><h3>'+group.label+'</h3><p class="meaning-columns">Colonna numerica: '+feature.label+'</p>'+
        '<h4>Lo zero significa che questa quantità è assente?</h4>'+
        '<button type="button" data-choice="yes">Sì</button><button type="button" data-choice="no">No</button><button type="button" data-choice="unsure">Non sono sicuro</button></section>';
    }
    $("meaning-error").hidden=true;
  }

  $("meaning-content").onclick=event=>{
    const button=event.target.closest("button[data-choice]");if(!button)return;
    const item=state.meaningQueue[state.meaningIndex],feature=item.feature,choice=button.dataset.choice;
    if(feature.type==="categorical"&&choice==="custom"){beginLocal(item);return;}
    state.decisions[feature.key]=feature.type==="categorical"?{mode:"matching"}:{mode:"numeric",absence:choice};
    state.meaningIndex++;renderMeaning();
  };
  $("meaning-back").onclick=()=>{if(state.meaningIndex===0){showStage("scaling-stage");return;}state.meaningIndex--;renderMeaning();};

  function beginLocal(item){
    const categories=[...new Set(ROWS.map(r=>String(r[item.feature.key])))],pairs=[];
    for(let i=0;i<categories.length;i++)for(let j=i+1;j<categories.length;j++)pairs.push([categories[i],categories[j]]);
    state.local={item,pairs,scores:Array(pairs.length).fill(null),index:0};renderLocal();showStage("local-similarity");
  }
  function renderLocal(){
    const l=state.local,[a,b]=l.pairs[l.index];
    $("local-progress").textContent=l.item.group.label+" · "+l.item.feature.label+" · Confronto "+(l.index+1)+" di "+l.pairs.length;
    $("category-pair").innerHTML='<div class="category-value">'+a+'</div><div class="category-value">'+b+'</div>';
    $("similarity").value=String(l.scores[l.index]??.5);$("similarity").dispatchEvent(new Event("input"));
    $("local-confirm").textContent=l.index===l.pairs.length-1?"Concludi addestramento":"Conferma e continua";
  }
  $("similarity").oninput=()=>{$("score").textContent=Number($("similarity").value).toFixed(2).replace(".",",");};
  $("local-back").onclick=()=>{if(state.local.index>0){state.local.index--;renderLocal();}else showStage("meaning-stage");};
  $("local-confirm").onclick=()=>{
    const l=state.local;l.scores[l.index]=Number($("similarity").value);
    if(l.index<l.pairs.length-1){l.index++;renderLocal();return;}
    state.decisions[l.item.feature.key]={mode:"custom",similarities:l.pairs.map(([a,b],i)=>({a,b,s:l.scores[i]}))};
    state.local=null;state.meaningIndex++;renderMeaning();
    if(state.meaningQueue[state.meaningIndex])showStage("meaning-stage");
  };

  function emptyMatrix(){return ROWS.map(()=>ROWS.map(()=>0));}
  function categoricalMatrix(feature,decision){
    const m=emptyMatrix();
    let lookup=null;
    if(decision.mode==="custom"){
      lookup=new Map();
      decision.similarities.forEach(({a,b,s})=>{lookup.set(a+"\u0000"+b,1-s);lookup.set(b+"\u0000"+a,1-s);});
    }
    for(let i=0;i<ROWS.length;i++)for(let j=i+1;j<ROWS.length;j++){
      const a=String(ROWS[i][feature.key]),b=String(ROWS[j][feature.key]);
      const d=a===b?0:decision.mode==="custom"?lookup.get(a+"\u0000"+b):1;
      m[i][j]=m[j][i]=d;
    }
    return m;
  }
  function numericMatrix(feature,method){
    const xs=scaled(feature,method),m=emptyMatrix();let max=0;
    for(let i=0;i<xs.length;i++)for(let j=i+1;j<xs.length;j++){const d=Math.abs(xs[i]-xs[j]);m[i][j]=m[j][i]=d;max=Math.max(max,d);}
    if(max>0)for(let i=0;i<m.length;i++)for(let j=0;j<m.length;j++)m[i][j]/=max;
    return m;
  }
  function meanMatrices(matrices){
    return ROWS.map((_,i)=>ROWS.map((__,j)=>matrices.reduce((s,m)=>s+m[i][j],0)/matrices.length));
  }

  function buildTrainingBlocks(){
    return activeGroups().map(group=>{
      if(group.features.length===1){
        const f=group.features[0],decision=state.decisions[f.key];
        if(f.type==="categorical"){
          return {id:group.key,label:group.label,candidateMeasures:[decision.mode==="custom"?"custom_category":"matching"],vectors:ROWS.map(r=>[String(r[f.key])]),...(decision.mode==="custom"?{categorySimilarities:decision.similarities}:{})};
        }
        const xs=scaled(f,state.scaling[group.key]||"minmax");
        let measures=["manhattan","euclidean"];
        if((decision.absence==="yes"||decision.absence==="unsure")&&xs.every(v=>v>=0))measures.push("canberra","braycurtis");
        return {id:group.key,label:group.label,candidateMeasures:[...new Set(measures)],vectors:xs.map(v=>[v])};
      }
      const matrices=group.features.map(f=>f.type==="categorical"?categoricalMatrix(f,state.decisions[f.key]):numericMatrix(f,state.scaling[group.key]||"minmax"));
      return {id:group.key,label:group.label,candidateMeasures:["custom_block"],vectors:ROWS.map(()=>[0]),precomputedMatrix:meanMatrices(matrices)};
    });
  }

  function startGlobal(){
    state.trainingBlocks=buildTrainingBlocks();state.triples=[];
    for(let i=0;i<ROWS.length;i++)for(let j=i+1;j<ROWS.length;j++)for(let k=j+1;k<ROWS.length;k++)state.triples.push([i,j,k]);
    for(let i=state.triples.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[state.triples[i],state.triples[j]]=[state.triples[j],state.triples[i]];}
    state.tripleIndex=0;state.answers=[];renderComparison();showStage("comparison-stage");
  }

  function card(row){return '<button class="candidate-card" type="button" data-id="'+row.id+'" aria-pressed="false"><span class="selection-mark" aria-hidden="true">✓</span><span class="candidate-content"><span class="candidate-title">Prodotto '+row.name+'</span><span class="product-fields"><span><strong>Colore:</strong> '+row.color+'</span><span><strong>Materiale:</strong> '+row.material+'</span><span><strong>Prezzo:</strong> '+row.price+'</span></span></span></button>';}
  function renderComparison(){
    const idx=state.triples[state.tripleIndex++%state.triples.length];state.current=idx.map(i=>ROWS[i]);state.selected.clear();
    const step=state.answers.length+1;$("comparison-counter").textContent="Confronto "+step+" · "+step+" di 10";$("comparison-progress").style.width=(step*10)+"%";
    $("product-candidates").innerHTML=state.current.map(card).join("");$("next-comparison").disabled=true;
  }
  $("product-candidates").onclick=event=>{const c=event.target.closest(".candidate-card");if(!c)return;const id=Number(c.dataset.id);if(state.selected.has(id))state.selected.delete(id);else if(state.selected.size<2)state.selected.add(id);$("next-comparison").disabled=state.selected.size!==2;$("product-candidates").querySelectorAll(".candidate-card").forEach(x=>{const on=state.selected.has(Number(x.dataset.id));x.setAttribute("aria-pressed",String(on));x.classList.toggle("selection-locked",state.selected.size===2&&!on);});};
  $("skip-comparison").onclick=renderComparison;
  $("next-comparison").onclick=()=>{if(state.selected.size!==2)return;const chosen=[...state.selected],excluded=state.current.find(r=>!state.selected.has(r.id)).id;state.answers.push({step:state.answers.length+1,candidates:state.current.map(r=>r.id),chosen,excluded});if(state.answers.length<10){renderComparison();return;}showStage("completion-stage");renderResult();};

  async function renderResult(){
    $("result-summary").textContent="Calcolo del risultato…";
    delete $("result-summary").dataset.motore;
    $("restart").disabled=true;
    try{
      const {risultato:result,motore}=await window.LearningPython.train({rowIds:ROWS.map(r=>r.id),blocks:state.trainingBlocks,answers:state.answers,gamma:.05,lambda:.01});
      $("result-summary").dataset.motore=motore;
      $("result-summary").textContent="La distanza rispetta "+result.respected+" delle "+result.total+" scelte.";
      $("result-measures").replaceChildren(table(["Blocco","Misura scelta","Peso"],result.blocks.map(b=>[b.label,b.measureLabel,(100*b.weight).toFixed(1)+"%"])));
      const matrix=table(["Prodotto",...ROWS.map(r=>r.name)],result.rankMatrix.map((r,i)=>[ROWS[i].name,...r]),"rank-table");
      function button(cell,index){const b=document.createElement("button");b.type="button";b.className="rank-row-button";b.textContent=ROWS[index].name;b.onclick=()=>showNearest(index,result);cell.replaceChildren(b);}
      ROWS.forEach((_,i)=>{button(matrix.tHead.rows[0].cells[i+1],i);button(matrix.tBodies[0].rows[i].cells[0],i);});
      $("rank-wrap").replaceChildren(matrix);$("nearest-result").hidden=true;
    }catch(error){$("result-summary").textContent=error.message;$("result-measures").replaceChildren();$("rank-wrap").replaceChildren();$("nearest-result").hidden=true;}
    finally{$("restart").disabled=false;}
  }
  function showNearest(index,result){
    const ordered=ROWS.map((row,j)=>({row,j,rank:result.rankMatrix[index][j]})).sort((a,b)=>a.rank-b.rank||a.j-b.j);
    $("nearest-title").textContent="Prodotti più vicini a "+ROWS[index].name;
    $("nearest-wrap").replaceChildren(table(["Rango","Prodotto","Colore","Materiale","Prezzo"],ordered.map(x=>[x.rank,x.row.name,x.row.color,x.row.material,x.row.price]),"rank-table nearest-table"));
    $("nearest-result").hidden=false;$("nearest-result").scrollIntoView({behavior:"smooth",block:"start"});
  }
  $("restart").onclick=()=>location.reload();
})();