"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const rows = [
    ["A","Rosso","Legno",120],["B","Rosa","Bambù",110],["C","Blu","Metallo",150],
    ["D","Viola","Legno",90],["E","Rosso","Metallo",140],["F","Blu","Bambù",100],
    ["G","Rosa","Legno",130],["H","Viola","Metallo",80]
  ];
  const labels = ["Prodotto","Colore","Materiale","Prezzo"];
  const ids = rows.map((_,i)=>i+1);
  let column=1, pairs=[], scores=[], pairIndex=0, blocks=[], answers=[], current=[], selected=new Set(), triples=[], cursor=0;
  function stage(id) {
    for(const name of ["setup","meaning","local","global","result"]) $(name).hidden=name!==id;
    $(id).scrollIntoView({block:"start"});
  }
  function table(headers, data) {
    const t=document.createElement("table"); t.className="data-table";
    const head=t.createTHead().insertRow();
    headers.forEach(v=>{const cell=document.createElement("th");cell.textContent=v;head.append(cell);});
    const body=t.createTBody();
    data.forEach(row=>{const tr=body.insertRow();row.forEach(v=>{tr.insertCell().textContent=v;});});
    return t;
  }
  $("data").append(table(labels,rows));
  function meaning() {
    if(column>2) {
      blocks.push({id:"price",label:"Prezzo",candidateMeasures:["manhattan"],vectors:rows.map(r=>[r[3]])});
      triples=[];
      for(let i=0;i<rows.length;i++) for(let j=i+1;j<rows.length;j++) for(let k=j+1;k<rows.length;k++) triples.push([i,j,k]);
      for(let i=triples.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[triples[i],triples[j]]=[triples[j],triples[i]];}
      stage("global"); renderGlobal(); return;
    }
    $("column-progress").textContent="Colonna "+column+" di 2";
    $("column-title").textContent=labels[column];stage("meaning");
  }
  function saveBlock(custom) {
    blocks.push({id:"category-"+column,label:labels[column],candidateMeasures:[custom?"custom_category":"matching"],vectors:rows.map(r=>[r[column]]),...(custom?{categorySimilarities:pairs.map(([a,b],i)=>({a,b,s:scores[i]}))}:{})});
    column++;meaning();
  }
  $("begin").onclick=meaning;
  $("classic").onclick=()=>saveBlock(false);
  $("custom").onclick=()=>{
    const categories=[...new Set(rows.map(r=>r[column]))];
    pairs=categories.flatMap((a,i)=>categories.slice(i+1).map(b=>[a,b]));
    scores=Array(pairs.length).fill(null);pairIndex=0;
    if(!pairs.length){saveBlock(true);return;}
    stage("local");renderPair();
  };
  function renderPair(){
    $("local-progress").textContent=labels[column]+" · Confronto "+(pairIndex+1)+" di "+pairs.length;
    $("pair").replaceChildren(...pairs[pairIndex].map(v=>{const el=document.createElement("strong");el.textContent=v;return el;}));
    $("similarity").value=String(scores[pairIndex]??.5);
    $("similarity").oninput();
    $("confirm").textContent=pairIndex===pairs.length-1?"Concludi addestramento":"Conferma e continua";
  }
  $("similarity").oninput=()=>{$("score").textContent=Number($("similarity").value).toFixed(2).replace(".",",");};
  $("previous").onclick=()=>{if(pairIndex===0){stage("meaning");return;}pairIndex--;renderPair();};
  $("confirm").onclick=()=>{
    scores[pairIndex]=Number($("similarity").value);
    if(pairIndex+1<pairs.length){pairIndex++;renderPair();}
    else if(scores.every(s=>Number.isFinite(s))) saveBlock(true);
  };
  function renderGlobal(){
    current=triples[cursor++%triples.length];selected=new Set();
    $("global-progress").textContent="Confronto "+(answers.length+1)+" di 10";
    $("global-cards").replaceChildren(...current.map(i=>{
      const b=document.createElement("button");b.type="button";b.className="candidate-card";b.setAttribute("aria-pressed","false");
      b.textContent=rows[i].map((v,j)=>labels[j]+": "+v).join("\n");
      b.onclick=()=>{if(selected.has(i))selected.delete(i);else if(selected.size<2)selected.add(i);b.setAttribute("aria-pressed",String(selected.has(i)));$("next").disabled=selected.size!==2;};return b;
    }));$("next").disabled=true;
  }
  $("skip").onclick=renderGlobal;
  $("next").onclick=()=>{
    if(selected.size!==2)return;
    answers.push({step:answers.length+1,candidates:current.map(i=>ids[i]),chosen:[...selected].map(i=>ids[i]),excluded:ids[current.find(i=>!selected.has(i))]});
    if(answers.length<10){renderGlobal();return;}
    stage("result");
    try{
      const result=window.LearningTrainer.train({rowIds:ids,blocks,answers});
      $("summary").textContent="Disuguaglianze rispettate: "+result.respected+" di "+result.total+".";
      $("result-table").replaceChildren(table(["Colonna","Misura","Peso"],result.blocks.map(b=>[b.label,b.measureLabel,(100*b.weight).toFixed(1)+"%"])));
      const heading=document.createElement("h3");heading.textContent="Matrice dei ranghi";
      const hint=document.createElement("p");hint.textContent="Seleziona un prodotto nelle intestazioni di riga o colonna per vedere la sua classifica.";
      const matrix=table(labels.slice(0,1).concat(rows.map(r=>r[0])),result.rankMatrix.map((r,i)=>[rows[i][0],...r]));
      const ranking=document.createElement("section");ranking.hidden=true;ranking.setAttribute("aria-live","polite");
      function showRanking(index){
        const title=document.createElement("h3");title.textContent="Prodotti più vicini a "+rows[index][0];
        const reference=document.createElement("p");reference.textContent="Riferimento: "+rows[index].map((v,j)=>labels[j]+": "+v).join(" · ");
        const ordered=rows.map((row,j)=>({row,j,rank:result.rankMatrix[index][j]})).filter(item=>item.j!==index).sort((a,b)=>a.rank-b.rank||a.j-b.j);
        ranking.replaceChildren(title,reference,table(["Rango",...labels],ordered.map(item=>[item.rank,...item.row])));
        ranking.hidden=false;ranking.scrollIntoView({block:"start",behavior:"smooth"});
      }
      function productButton(cell,index){
        const button=document.createElement("button");button.type="button";button.textContent=rows[index][0];button.className="secondary-action";button.setAttribute("aria-label","Classifica del prodotto "+rows[index][0]);button.onclick=()=>showRanking(index);cell.replaceChildren(button);
      }
      rows.forEach((_,i)=>{productButton(matrix.tHead.rows[0].cells[i+1],i);productButton(matrix.tBodies[0].rows[i].cells[0],i);});
      $("result-table").append(heading,hint,matrix,ranking);
    }catch(e){$("summary").textContent=e.message;}
  };
  $("restart").onclick=()=>location.reload();
})();