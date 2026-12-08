(() => {
  "use strict";

  const data = window.LETRAS_DATA;
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const integer = new Intl.NumberFormat("pt-BR");
  const decimal = new Intl.NumberFormat("pt-BR", {minimumFractionDigits:2, maximumFractionDigits:2});
  const tickNumber = new Intl.NumberFormat("pt-BR", {maximumFractionDigits:2});
  const n = value => integer.format(value);
  const pct = value => Number.isFinite(value) ? decimal.format(value) + "%" : "—";
  const pp = value => (value < 0 ? "−" : value > 0 ? "+" : "") + decimal.format(Math.abs(value)) + " p.p.";
  const share = (count, total) => total ? count / total * 100 : null;
  const periods = ["1970–79","1980–89","1990–99","2000–09","2010–19","2020–26"];
  const colors = ["#117d70","#2d60a8","#a94f30","#7546a0"];
  const sources = {all:"Consolidada",mb:"MusicBrainz",kg:"Kaggle",text:"Textos distintos por faixa"};
  const sourceName = source => ({all:"Todas as fontes",text:"Letras distintas por faixa",compare:"Todas as fontes e MusicBrainz"}[source] ?? sources[source]);
  const triColors = {"Conteúdo sexual":"#117d70","Violência":"#a94f30","Criminalidade":"#2d60a8"};
  const categories = Object.keys(triColors);
  const presets = {
    "dance-water":{model:"exploratorio",topics:["5","4"],source:"all"},
    "love-farewells":{model:"exploratorio",topics:["0","3"],source:"all"},
    "dance-samba":{model:"exploratorio",topics:["5","2"],source:"all"},
    "faith-sources":{model:"integral",topics:["1"],source:"compare"}
  };
  const state = {atlas:"5", point:null, compare:new Set(["5","4"]), triage:"Conteúdo sexual", society:"urban"};
  const plots = new Map();
  const getGroups = mode => data.rodadas[mode].grupos;
  const ids = mode => Object.keys(getGroups(mode)).sort((a,b) => a >= 0 && b >= 0 ? a-b : b-a);
  for (const mode of Object.keys(data.rodadas)) {
    const group = getGroups(mode)["-1"];
    group.nome = "Letras sem grupo";
    group.descricao = "O programa teve dificuldade de associar essas letras a um dos grupos. Elas continuam na contagem do acervo.";
  }
  const range = (start, end) => Array.from({length:end-start}, (_,i) => start+i);
  const periodBuckets = data.decadas.map((start,i) => ({label:periods[i], years:range(start-1970, Math.min(start-1960,57))}));
  const table = (target, head, rows) => {
    target.innerHTML = "<table><thead><tr>" + head.map(t => "<th scope='col'>" + esc(t) + "</th>").join("") +
      "</tr></thead><tbody>" + rows.map(row => "<tr>" + row.map(t => "<td>" + esc(t) + "</td>").join("") + "</tr>").join("") + "</tbody></table>";
  };
  const labelLegend = (target, series) => {
    target.innerHTML = series.map(({name,color}) => '<span><i style="--swatch:'+color+'"></i>'+esc(name)+'</span>').join("");
  };

  function buckets(grain) {
    if (grain === "period") return periodBuckets;
    return data.anos.map((year,i) => ({
      label:String(year), years:grain === "rolling" ? (i < 4 ? [] : range(i-4,i+1)) : [i]
    }));
  }

  function sumBucket(years, values, source) {
    return years.reduce((total,i) => total + (source === "kg" ? 0 : values.mb[i]) + (source === "mb" ? 0 : values.kg[i]), 0);
  }

  function getSeries(mode, code, source="all", grain="period") {
    const group = getGroups(mode)[code];
    if (source === "text") {
      return group.bases["Por texto distinto"].map((r,i) => ({label:periods[i], count:r[2], total:r[3], value:r[1]}));
    }
    return buckets(grain).map(({label,years}) => {
      const count = sumBucket(years,group.contagens,source);
      const total = sumBucket(years,data.cobertura_anual,source);
      return {label,count,total,value:share(count,total)};
    });
  }

  function plot(id, draw) {
    const node = $(id);
    let graph = plots.get(id);
    if (!graph) {
      const canvas = document.createElement("canvas"), tip = document.createElement("div");
      canvas.setAttribute("role","img");
      canvas.setAttribute("aria-label",node.getAttribute("aria-label"));
      tip.className = "tooltip";
      tip.hidden = true;
      node.replaceChildren(canvas,tip);
      const ctx = canvas.getContext("2d");
      graph = {canvas,tip,ctx,nodes:[],draw:null,paint:null,w:0,h:0};
      graph.paint = () => {
        const w = Math.floor(node.clientWidth), h = Math.floor(node.clientHeight);
        if (!w || !h || !graph.draw) return;
        const ratio = Math.max(1,Math.min(devicePixelRatio || 1,2));
        canvas.width = Math.round(w*ratio);
        canvas.height = Math.round(h*ratio);
        ctx.setTransform(ratio,0,0,ratio,0,0);
        ctx.font = '12px "Segoe UI", sans-serif';
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        graph.w=w; graph.h=h; tip.hidden=true;
        graph.nodes = graph.draw(ctx,w,h) ?? [];
      };
      new ResizeObserver(() => graph.paint()).observe(node);
      const show = event => {
        const rect = canvas.getBoundingClientRect();
        const x = event.clientX-rect.left, y = event.clientY-rect.top;
        let best = null, distance = Infinity;
        for (const p of graph.nodes) {
          const d = p.y === null ? Math.abs(p.x-x) : Math.hypot(p.x-x,p.y-y);
          if (d < distance) { best=p; distance=d; }
        }
        if (!best || distance > (best.y === null ? 33 : 19) || y < 4 || y > graph.h-20) { tip.hidden=true; return; }
        tip.textContent = best.text;
        tip.hidden = false;
        tip.style.left = Math.max(2,Math.min(x+12,graph.w-tip.offsetWidth-3))+"px";
        tip.style.top = Math.max(3,Math.min(y+12,graph.h-tip.offsetHeight-4))+"px";
      };
      canvas.addEventListener("pointermove",show);
      canvas.addEventListener("pointerdown",show);
      canvas.addEventListener("pointerleave",() => {tip.hidden=true;});
      plots.set(id,graph);
    }
    graph.draw = draw;
    graph.paint();
  }

  function axisMax(max) {
    if (!(max > 0)) return [1,.25];
    const unit = Math.pow(10,Math.floor(Math.log10(max/4)));
    const step = ([1,2,2.5,5,10].find(value => value >= max/4/unit) ?? 10) * unit;
    return [Math.ceil(max/step)*step,step];
  }
  function stroke(ctx, x1,y1,x2,y2, color, width=1) {
    ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2);
    ctx.strokeStyle = color; ctx.lineWidth=width; ctx.stroke();
  }

  function frame(ctx,w,h,maximum,step,format) {
    const area = {left:w<390?43:54,right:w-17,top:13,bottom:h-29};
    const py = value => area.bottom-(area.bottom-area.top)*value/maximum;
    ctx.fillStyle="#546b7a"; ctx.textAlign="right"; ctx.textBaseline="middle";
    for (let i=0;i<=Math.round(maximum/step);i++) {
      const value = i*step, y = py(value);
      stroke(ctx,area.left,y,area.right,y,"#e0e8eb");
      ctx.fillText(format(value),area.left-7,y);
    }
    return {area,py};
  }

  function ticks(ctx, xs, labels, y, maxTicks) {
    const interval = Math.max(1,Math.ceil((xs.length-1)/maxTicks));
    ctx.fillStyle="#546b7a"; ctx.textAlign="center"; ctx.textBaseline="middle";
    let last = -Infinity;
    xs.forEach((x,i) => {
      if ((i % interval && i !== xs.length-1) || x-last < 32) return;
      ctx.fillText(labels[i],x,y);
      last=x;
    });
  }

  function drawLines(id, series, options={}) {
    const labels = series[0]?.rows.map(r=>r.label) ?? [];
    const fmt = options.metric==="sum" ? n : options.unit ? x => tickNumber.format(x) : x => tickNumber.format(x)+"%";
    const fmtTooltip = options.metric==="sum" ? n : options.unit ? x => tickNumber.format(x)+options.unit : pct;
    plot(id,(ctx,w,h) => {
      const [max,step] = axisMax(Math.max(0,...series.flatMap(s=>s.rows.map(r=>r.y ?? 0))));
      const {area,py} = frame(ctx,w,h,max,step,fmt);
      const timeline = options.positions ?? labels.map((_,i)=>i);
      const first = timeline[0] ?? 0, last=timeline.at(-1) ?? 1;
      const xs = timeline.map(x => area.left+5+(area.right-area.left-10)*(last===first ? .5 : (x-first)/(last-first)));
      ticks(ctx,xs,labels,area.bottom+16,w<420?5:8);
      for (const s of series) {
        ctx.beginPath(); ctx.strokeStyle=s.color; ctx.lineWidth=s.color===options.highlight?3.7:2.5;
        let started = false;
        for (const [i,row] of s.rows.entries()) {
          if (row.y===null) {started=false;continue;}
          if (started) ctx.lineTo(xs[i],py(row.y));
          else {ctx.moveTo(xs[i],py(row.y));started=true;}
        }
        ctx.stroke();
        if (labels.length<=12) {
          for (const [i,row] of s.rows.entries()) {
            if (row.y === null) continue;
            ctx.beginPath(); ctx.fillStyle=s.color; ctx.arc(xs[i],py(row.y),3.4,0,Math.PI*2); ctx.fill();
          }
        }
      }
      return xs.map((x,i) => ({x,y:null,text:[labels[i], ...series.map(s=>{
        const value=s.rows[i];
        return s.name+"  "+(value.y===null?"sem cobertura":fmtTooltip(value.y)+(value.total ? " · "+n(value.count)+"/"+n(value.total) : ""));
      })].join("\n")}));
    });
  }

  function groupLine(mode,id,source,grain,color,metric="share") {
    const model = getGroups(mode);
    const rows = getSeries(mode,id,source,grain).map(row => ({
      ...row,y:metric==="sum"&&row.total ? row.count : row.value
    }));
    return {name:model[id].nome,color,rows};
  }

  function drawCoverage() {
    const rows = buckets($("coverage-grain").value).map(({label,years}) => ({
      label, mb:sumBucket(years,data.cobertura_anual,"mb"),kg:sumBucket(years,data.cobertura_anual,"kg")
    }));
    plot("coverage",(ctx,w,h) => {
      const [max,step] = axisMax(Math.max(...rows.map(r=>r.mb+r.kg)));
      const {area,py} = frame(ctx,w,h,max,step,n);
      const slot=(area.right-area.left)/rows.length, bar=slot*(rows.length>10?.77:.64);
      const xs=rows.map((_,i)=>area.left+slot*(i+.5));
      ticks(ctx,xs,rows.map(row=>row.label),area.bottom+16,w<450?5:8);
      rows.forEach((row,i)=>{
        ctx.fillStyle="#117d70"; ctx.fillRect(xs[i]-bar/2,py(row.mb),bar,area.bottom-py(row.mb));
        ctx.fillStyle="#d78849"; ctx.fillRect(xs[i]-bar/2,py(row.mb+row.kg),bar,py(row.mb)-py(row.mb+row.kg));
      });
      return rows.map((row,i)=>({x:xs[i],y:null,text:row.label+" · "+n(row.mb+row.kg)+" registros\nMusicBrainz "+n(row.mb)+"\nKaggle "+n(row.kg)}));
    });
  }

  function overview() {
    const lines = ["5","4"].map((id,i)=>groupLine("exploratorio",id,"all","period",colors[i]));
    drawLines("story",lines);
    labelLegend($("story-legend"),lines);
    const cards=[
      ["Dança e festa quase quadruplicou",lines[0].rows[0].value,lines[0].rows.at(-1).value,"A maior alta na análise de até cinco versos.",colors[0]],
      ["Água e paisagens perdeu espaço",lines[1].rows[0].value,lines[1].rows.at(-1).value,"A participação caiu de uma faixa para a seguinte.",colors[1]],
      ["Mais expressões ligadas a sexo",...([data.triagem["Conteúdo sexual"].series.Consolidada[0],data.triagem["Conteúdo sexual"].series.Consolidada.at(-1)].map(([,count,total])=>share(count,total))),"Na busca por palavras e expressões.",colors[2]]
    ];
    $("headline-findings").innerHTML=cards.map(([label,a,b,description,color])=>'<article class="finding" style="--finding-color:'+color+'"><h2>'+esc(label)+'</h2><strong>'+pct(a)+' <span>a</span> '+pct(b)+'</strong><small>'+esc(description)+'</small></article>').join("");
    const faith = ["all","mb"].map((source,i)=>({name:sourceName(source),color:colors[i],rows:getSeries("integral","1",source)}));
    $("story-metrics").innerHTML=faith.map(s=>{
      const a=s.rows[0], b=s.rows.at(-1);
      return '<div class="story-row" style="--story-color:'+s.color+'"><span>'+esc(s.name)+'</span><strong>'+pct(a.value)+' a '+pct(b.value)+'</strong><small>'+pp(b.value-a.value)+'</small></div>';
    }).join("");
    $("noise-summary").innerHTML=[["Letra inteira",12331,colors[0]],["Até cinco versos",27246,colors[1]]].map(([name,count,color])=>{
      const rate=share(count,34528);
      return '<div class="noise-row"><header><span>'+name+'</span><strong>'+pct(rate)+'</strong></header><div class="track" aria-hidden="true"><i style="width:'+rate+'%;--bar:'+color+'"></i></div><small>'+n(count)+' registros</small></div>';
    }).join("");
    drawCoverage();
  }

  function drawMap(mode, code) {
    const model=data.rodadas[mode], context=$("map-context").checked;
    const selected=model.amostra.filter(p=>p[2]===code);
    const others=context?model.amostra.filter(p=>p[2]!==code):[];
    const bounds=model.bounds;
    const [minX,maxX,minY,maxY]=[Math.floor(bounds[0]), Math.ceil(bounds[1]), Math.floor(bounds[2]), Math.ceil(bounds[3])];
    plot("point-map",(ctx,w,h)=>{
      const left=39,right=w-14,top=15,bottom=h-37;
      const fx=x=>left+(right-left)*(x-minX)/(maxX-minX);
      const fy=y=>bottom-(bottom-top)*(y-minY)/(maxY-minY);
      ctx.textAlign="center";ctx.textBaseline="middle";ctx.fillStyle="#536b7a";
      for(let i=0;i<=5;i++){
        const tx=minX+(maxX-minX)*i/5,x=fx(tx);
        stroke(ctx,x,top,x,bottom,"#e3ebed");ctx.fillText(tickNumber.format(tx),x,bottom+13);
      }
      for(let i=0;i<=5;i++){
        const ty=minY+(maxY-minY)*i/5,y=fy(ty);
        stroke(ctx,left,y,right,y,"#e3ebed");ctx.fillText(tickNumber.format(ty),left-20,y);
      }
      ctx.fillText("UMAP 1",(left+right)/2,h-5);
      const points = [];
      for(const batch of [others,selected]) {
        const main = batch===selected;
        ctx.fillStyle = main ? "#117d70" : "#9cabb8";
        ctx.globalAlpha = main ? .82 : .33;
        for(const point of batch) {
          const [x,y,id,title,artist,year]=point, cx=fx(x),cy=fy(y);
          ctx.beginPath(); ctx.arc(cx,cy,main?3.1:2.15,0,Math.PI*2);ctx.fill();
          if (point===state.point) {
            ctx.save();ctx.globalAlpha=1;ctx.strokeStyle="#ae4a32";ctx.lineWidth=2;
            ctx.beginPath();ctx.arc(cx,cy,8,0,Math.PI*2);ctx.stroke();ctx.restore();
          }
          points.push({x:cx,y:cy,text:[title,artist+" · "+year, model.grupos[id]?.nome??"Revisão de transcrição"].join("\n")});
        }
      }
      ctx.globalAlpha=1;
      return points.reverse();
    });
    $("map-other-legend").hidden=!context;
    $("map-information").textContent=n(selected.length)+" letras do grupo aparecem neste mapa. Pontos próximos tendem a representar letras parecidas.";
  }

  const searchText = value => value.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase();
  function atlasSearch() {
    const query=searchText($("atlas-search").value.trim());
    const results=$("search-results");
    results.hidden=query.length<2;
    if (results.hidden) return;
    const terms=query.split(/\s+/);
    const points=data.rodadas[$("atlas-model").value].amostra;
    const found=points.flatMap((point,i)=>terms.every(term=>searchText(point[3]+" "+point[4]).includes(term))?[i]:[]);
    $("search-status").textContent=found.length
      ? n(found.length)+" resultado"+(found.length===1?"":"s")+" na amostra"+(found.length>7?" · mostrando os primeiros 7":"")
      : "Nenhuma música desta amostra corresponde à busca.";
    $("search-options").innerHTML=found.slice(0,7).map(i=>{
      const p=points[i];
      return '<li><button type="button" data-point="'+i+'"><strong>'+esc(p[3])+'</strong><span>'+esc(p[4])+' · '+p[5]+'</span></button></li>';
    }).join("");
  }

  function mapExample() {
    plot("map-demo",(ctx,w,h)=>{
      const anchors=[[.25,.46,"#117d70"],[.74,.33,"#be7e36"],[.58,.7,"#426ea8"]];
      anchors.forEach(([ax,ay,color],j)=>{
        for(let k=0;k<14;k++){
          const angle=(k+1)*2.4, radius=Math.sqrt(k/13);
          ctx.fillStyle=color;ctx.globalAlpha=.68;
          ctx.beginPath();ctx.arc(w*(ax+Math.cos(angle)*.11*radius),h*(ay+Math.sin(angle+j)*.18*radius),4.5,0,Math.PI*2);ctx.fill();
        }
      });
      ctx.fillStyle="#a2aeb9";ctx.globalAlpha=.54;
      for(let k=0;k<19;k++){
        ctx.beginPath();ctx.arc(w*(.08+((k*43)%89)/108),h*(.15+((k*59)%83)/116),3.2,0,Math.PI*2);ctx.fill();
      }
      ctx.globalAlpha=1;
      ctx.strokeStyle=anchors[0][2];ctx.lineWidth=2;
      ctx.beginPath();ctx.arc(w*.25,h*.46,10,0,Math.PI*2);ctx.stroke();
      stroke(ctx,w*.25+8,h*.46-7,w*.38,h*.23,"#526677");
      stroke(ctx,w*.38,h*.23,w*.47,h*.23,"#526677");
      ctx.fillStyle="#213549";ctx.textAlign="left";ctx.textBaseline="middle";
      ctx.fillText("Uma letra",w*.49,h*.23);
    });
  }

  function atlas() {
    const mode=$("atlas-model").value, group=getGroups(mode)[state.atlas], source=$("atlas-source").value;
    $("topic-list").innerHTML=ids(mode).map(id=>{
      const t=getGroups(mode)[id];
      return '<button class="topic" type="button" data-topic="'+id+'" aria-pressed="'+(id===state.atlas)+'"><span>'+esc(t.nome)+'</span><span>'+n(t.n)+'</span></button>';
    }).join("");
    $("atlas-title").textContent=group.nome;
    $("atlas-description").textContent=group.descricao;
    const summaries=[["Registros",group.n],["Textos distintos",group.textos],["Artistas",group.artistas]].filter(([,v])=>Number.isFinite(v));
    $("atlas-stats").innerHTML=summaries.map(([label,val])=>"<div><strong>"+n(val)+"</strong><span>"+label+"</span></div>").join("");
    $("atlas-examples").innerHTML=group.exemplos ? group.exemplos.split(" | ").map(example=>{
      const [title,...labels]=example.split(" · ");
      return "<div><strong>"+esc(title)+"</strong><span>"+esc(labels.join(" · "))+"</span></div>";
    }).join("") : "<p>Categoria mantida para revisão das transcrições.</p>";
    $("atlas-source-label").textContent=sourceName(source)+" · porcentagem sobre o total de registros da faixa.";
    const point = $("map-selected-song");
    point.hidden=!state.point;
    if (state.point) point.textContent=state.point[3]+" · "+state.point[4]+" ("+state.point[5]+")";
    drawLines("atlas-line",[groupLine(mode,state.atlas,source,"period",colors[0])]);
    drawMap(mode,state.atlas);
  }

  function openAtlas(mode,id) {
    $("atlas-model").value=mode;
    state.atlas=id;
    state.point=null;
    $("atlas-search").value="";
    $("search-results").hidden=true;
    if (current()==="atlas") atlas();
    else location.hash="atlas";
  }
  function compare() {
    const mode=$("compare-model").value,source=$("compare-source").value;
    const style=$("compare-grain"), metric=$("compare-metric").value;
    if(source==="text") style.value="period";
    style.disabled=source==="text";
    const grain=style.value;
    const group=getGroups(mode);
    const limit=source==="compare"?2:4;
    state.compare=new Set([...state.compare].slice(0,limit));
    const chosen=[...state.compare];
    $("compare-selections").innerHTML=ids(mode).map(id=>'<button type="button" class="chip" data-compare="'+id+'" aria-pressed="'+state.compare.has(id)+'" '+(!state.compare.has(id)&&chosen.length>=limit?"disabled":"")+'>'+esc(group[id].nome)+'</button>').join("");
    const series=compareLines(mode,source,grain,metric);
    document.querySelectorAll(".preset").forEach(button=>{
      const preset=presets[button.dataset.preset];
      button.setAttribute("aria-pressed",String(preset.model===mode&&preset.source===source&&grain==="period"&&metric==="share"&&preset.topics.length===chosen.length&&preset.topics.every(id=>state.compare.has(id))));
    });
    labelLegend($("compare-legend"),series);
    drawLines("compare-lines",series,{metric});
    $("compare-note").textContent = (grain==="rolling"?"Cada ponto soma as contagens dos cinco anos encerrados no ano indicado. ":"") +
      (source==="kg"?"O Kaggle não fornece anos para as três primeiras faixas deste acervo. ":"") +
      (source==="compare"?"Escolha até dois temas para ver as duas fontes. O ranking abaixo usa todas as fontes. ":"") +
      (source==="text"?"Cada faixa usa as contagens de letras distintas dessa análise.":"O total de cada faixa inclui as letras sem grupo.");
    table($("series-table"),["Grupo","Faixa","No grupo","Total na faixa","Participação"],series.flatMap(s=>s.rows.map(r=>[s.name,r.label,r.total?n(r.count):"—",r.total?n(r.total):"—",pct(r.value)])));
    ranks();
  }

  function compareLines(mode,source,grain,metric) {
    return [...state.compare].flatMap((id,i)=>{
      if (source!=="compare") return [{...groupLine(mode,id,source,grain,colors[i],metric),origin:source}];
      return ["all","mb"].map((origin,j)=>{
        const line=groupLine(mode,id,origin,grain,colors[i*2+j],metric);
        return {...line,name:line.name+" · "+sourceName(origin),origin};
      });
    });
  }

  function selectPreset(id) {
    const preset=presets[id];
    $("compare-model").value=preset.model;
    $("compare-source").value=preset.source;
    $("compare-grain").value="period";
    $("compare-metric").value="share";
    state.compare=new Set(preset.topics);
    if (current()==="comparar") compare();
    else location.hash="comparar";
  }

  function ranks() {
    const start=Number($("rank-start").value),end=Number($("rank-end").value);
    const mode=$("compare-model").value, source=$("compare-source").value==="compare"?"all":$("compare-source").value;
    const items=ids(mode).filter(id=>Number(id)>=0).flatMap(id=>{
      const s=getSeries(mode,id,source),a=s[start]?.value,b=s[end]?.value;
      return Number.isFinite(a)&&Number.isFinite(b)?[{id,name:getGroups(mode)[id].nome,value:b-a}]:[];
    }).sort((a,b)=>b.value-a.value);
    const highest=Math.max(0,...items.map(item=>Math.abs(item.value)));
    if (!items.length || start>=end) {
      $("ranks").innerHTML='<p>Selecione duas faixas com cobertura, em ordem cronológica.</p>';
      return;
    }
    const drawRank=(name,rows,color)=>'<div class="rank-group"><h3>'+name+'</h3>'+rows.map(row=>'<button type="button" data-rank="'+row.id+'"><div class="rank-label"><span>'+esc(row.name)+'</span><span>'+pp(row.value)+'</span></div><div class="track" aria-hidden="true"><i style="width:'+100*Math.abs(row.value)/(highest||1)+'%;--bar:'+color+'"></i></div></button>').join("")+(rows.length?"":"<p>Nenhum grupo nesta direção.</p>")+'</div>';
    $("ranks").innerHTML=drawRank("Altas",items.filter(r=>r.value>0),colors[0])+drawRank("Quedas",items.filter(r=>r.value<0).reverse(),colors[2]);
  }

  function exportSeries() {
    const mode=$("compare-model").value, source=$("compare-source").value, grain=$("compare-grain").value;
    const quot = value => '"'+String(value??"").replaceAll('"','""')+'"';
    const rows=[["grupo","faixa","registros_no_grupo","denominador","percentual","recorte"]];
    for (const line of compareLines(mode,source,grain,$("compare-metric").value)) {
      for (const row of line.rows) {
        rows.push([line.name,row.label,row.total?row.count:"",row.total||"",row.value===null?"":decimal.format(row.value),sourceName(line.origin)]);
      }
    }
    const file=new Blob(["\uFEFF",rows.map(row=>row.map(quot).join(";")).join("\r\n")],{type:"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(file), link=document.createElement("a");
    link.href=url;link.download="series-letras.csv";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),2000);
  }

  function triage() {
    const filter=$("triage-source").value;
    const series=categories.map(category=>{
      const q=data.triagem[category];
      const indexed=new Map(q.series[sources[filter]].map(r=>[r[0],r]));
      const rows=data.decadas.map((year,i)=>{
        const [,count,total]=indexed.get(year)??[year,0,0];
        return {label:periods[i],count,total,y:share(count,total)};
      });
      return {name:category,color:triColors[category],rows};
    });
    $("triage-summary").innerHTML=series.map(s=>'<button data-category="'+esc(s.name)+'" aria-pressed="'+(s.name===state.triage)+'"><span>'+esc(s.name)+'</span><strong>'+pct(s.rows.find(r=>r.total)?.y)+' a '+pct(s.rows.at(-1).y)+'</strong></button>').join("");
    labelLegend($("triage-legend"),series);
    drawLines("triage-lines",series,{highlight:triColors[state.triage]});
    const review=data.triagem[state.triage].revisao;
    const descriptions={
      "Conteúdo sexual":"A alta de sinalizações também aparece quando se restringe a fonte do ano ao MusicBrainz.",
      "Violência":"Mulheres de Atenas é um exemplo de coerção que passou fora da busca. A variação temática ficou inconclusiva.",
      "Criminalidade":"Expressões como assalto aos sentidos mostram o limite dos marcadores. A variação temática ficou inconclusiva."
    };
    $("audit-title").textContent="Leitura · "+state.triage;
    $("audit-text").textContent=descriptions[state.triage]+" O quadro usa a amostra da leitura nas duas faixas de ponta.";
    table($("audit-table"),["Faixa","Referência contextual","Fora do sentido","Ambígua"],[1970,2020].map((year,i)=>{
      const r=review[year];
      return [i?periods.at(-1):periods[0],r.referencia_contextual??0,r.fora_do_sentido??0,r.ambiguo??0];
    }));
    const mode=$("triage-model").value, groups=getGroups(mode);
    const ratios=Object.entries(data.triagem[state.triage].atribuicoes[mode]).sort((a,b)=>b[1]-a[1]);
    const total=ratios.reduce((sum,[,count])=>sum+count,0);
    $("triage-groups").innerHTML=ratios.map(([id,count])=>'<div class="mini-row"><header><span>'+esc(groups[id]?.nome??"Revisão de transcrição")+'</span><strong>'+n(count)+'</strong></header><div class="track" aria-hidden="true"><i style="width:'+share(count,total)+'%"></i></div></div>').join("");
  }

  const contextCharts = {
    urban:{
      title:"Um país mais urbano",
      description:"A parcela da população em áreas urbanas cresceu entre os censos de 1970 e 2022.",
      years:[1970,1980,1991,2000,2010,2022],values:[["População em áreas urbanas",colors[0],[55.92,67.59,75.59,81.25,84.36,87.41]]],
      note:"A população residente passou de 93,1 milhões em 1970 a 203,1 milhões em 2022.",
      links:[["IBGE · Censo Demográfico 2022", "https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102138.pdf#page=97"]],
      hookTitle:"Menos água e paisagens",hook:"A participação desse grupo recuou de 3,98% a 0,92% entre as faixas de ponta. Vale explorar como mudaram as imagens usadas nas letras.",preset:"dance-water",action:"Comparar Dança e paisagens"
    },
    streaming:{
      title:"O peso do digital na música gravada",
      description:"A receita mostra o alcance comercial da distribuição digital no mercado fonográfico do Brasil em 2025.",
      metrics:[["R$ 3,96 bi","Receita total do setor em 2025"],["R$ 3,4 bi","Receita digital em 2025"],["+13,2%","Receita digital em relação a 2024"]],
      note:"Os valores se referem ao mercado fonográfico. As curvas das letras dão o mesmo peso a cada registro do acervo.",
      links:[["Pró-Música Brasil · reportagem da Agência Brasil sobre 2025","https://www.cnnbrasil.com.br/economia/money/mercado/mercado-fonografico-brasileiro-atinge-r-39-bi-de-faturamento-em-2025/"],["Spotify · Uma década no Brasil","https://newsroom.spotify.com/decade-in-brazil-portuguese/"]],
      hookTitle:"Dança e festa no acervo",hook:"Vai Ter Piseiro, de Deavele Santos, é um exemplo do grupo. Em 2021, Os Barões da Pisadinha foram os artistas mais ouvidos no Spotify Brasil.",preset:"dance-samba",action:"Comparar Dança e samba"
    },
    religion:{
      title:"Religião declarada no Censo",
      description:"Veja a participação de evangélicos na população brasileira de 10 anos ou mais.",
      years:[2010,2022],values:[["População evangélica no Brasil",colors[0],[21.7,26.9]]],
      note:"No Distrito Federal, o percentual em 2022 foi 29,2%.",
      links:[["IBGE · Censo Demográfico 2022","https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/3f1708b5d315aca50d5a7d8764469c45.pdf#page=9"]],
      hookTitle:"A fonte do ano muda a curva de Fé e louvor",hook:"A proporção sobe quando usamos todas as datas do acervo e recua quando usamos só o MusicBrainz. O Censo mede religião declarada pela população.",preset:"faith-sources",action:"Comparar Fé e louvor por fonte"
    },
    crime:{
      title:"Homicídios registrados e estimados",
      description:"Taxas do Atlas da Violência para o Brasil, por 100 mil habitantes, de 2014 a 2024.",
      years:range(2014,2025),unit:" /100 mil",values:[["Registrados",colors[1],[30.2,29.3,30.8,32.1,28.2,22,23.9,22.8,22.1,21.7,20.1]],["Estimados",colors[2],[32,31.1,32.7,33.8,30.7,25.5,26.6,25.3,24.9,23.5,23.4]]],
      note:"O Atlas mede mortes por violência letal. As estimativas incluem parte das mortes violentas registradas com causa indeterminada.",
      links:[["Ipea e FBSP · Atlas da Violência 2026","https://repositorio.ipea.gov.br/entities/publication/9ab87dfc-33eb-4ac2-8a54-f4f1543dabbc"]],
      hookTitle:"Violência nas letras",hook:"A busca encontrou expressões ligadas à violência, mas também deixou passar exemplos conhecidos. A evolução do tema ficou inconclusiva no acervo.",category:"Violência",action:"Ver o que a busca encontrou"
    },
    listening:{
      title:"Como as pessoas ouvem música",
      description:"A pesquisa internacional da IFPI de 2023 incluiu participantes do Brasil.",
      metrics:[["20,7 h","Média semanal de escuta na pesquisa"],["73%","Relataram uso de streaming de áudio licenciado"]],
      note:"Os números resumem o conjunto dos mercados pesquisados.",
      links:[["IFPI · Engaging with Music 2023","https://www.ifpi.org/ifpis-global-study-finds-were-listening-to-more-music-in-more-ways-than-ever/"]],
      hookTitle:"Como o repertório muda",hook:"Os temas do acervo revelam o que aparece nas letras disponíveis. A pesquisa de hábitos ajuda a perguntar como esse repertório circula entre ouvintes.",preset:"love-farewells",action:"Comparar Amor e despedidas"
    }
  };

  function context() {
    const chart=contextCharts[state.society];
    document.querySelectorAll("[data-context]").forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.context===state.society)));
    $("context-title").textContent=chart.title;
    $("context-description").textContent=chart.description;
    $("context-legend").hidden=!chart.values;
    $("context-chart").hidden=!chart.values;
    $("context-metrics").hidden=!chart.metrics;
    if (chart.values) {
      const series=chart.values.map(([name,color,values])=>({
        name,color,rows:chart.years.map((year,i)=>({label:String(year), y:values[i]}))
      }));
      labelLegend($("context-legend"),series);
      drawLines("context-chart",series,{positions:chart.years,unit:chart.unit});
    } else {
      $("context-metrics").innerHTML=chart.metrics.map(([value,label])=>'<article class="metric"><strong>'+esc(value)+'</strong><span>'+esc(label)+'</span></article>').join("");
    }
    $("context-note").textContent=chart.note;
    $("context-sources").innerHTML=chart.links.map(([label,url])=>'<a href="'+esc(url)+'" target="_blank" rel="noopener">'+esc(label)+'</a>').join("");
    $("society-hook-title").textContent=chart.hookTitle;
    $("society-hook").textContent=chart.hook;
    $("society-action").textContent=chart.action;
    $("society-action").href=chart.category?"#triagem":"#comparar";
  }

  const pages={panorama:overview,atlas,comparar:compare,triagem:triage,sociedade:context,metodo:()=>{}};
  function current() {
    const name=location.hash.slice(1);
    return Object.hasOwn(pages,name)?name:"panorama";
  }
  function navigate() {
    const page=current();
    document.querySelectorAll("[data-page]").forEach(section=>{section.hidden=section.id!==page;});
    document.querySelectorAll("[data-nav]").forEach(link=>{
      if (link.dataset.nav===page) link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    });
    pages[page]();
    if (location.hash!=="#conteudo") window.scrollTo(0,0);
  }

  for(const [id,action] of [
    ["coverage-grain",drawCoverage],["atlas-source",atlas],["map-context",atlas],["compare-source",compare],
    ["compare-grain",compare],["compare-metric",compare],["rank-start",ranks],["rank-end",ranks],
    ["triage-source",triage],["triage-model",triage]
  ]) $(id).addEventListener("change",action);
  $("atlas-model").addEventListener("change",() => { state.atlas=$("atlas-model").value==="integral"?"0":"5";state.point=null;atlas();atlasSearch(); });
  $("topic-list").addEventListener("click",event=>{const t=event.target.closest("[data-topic]");if(t){state.atlas=t.dataset.topic;state.point=null;atlas();$("topic-list").querySelector('[data-topic="'+state.atlas+'"]').focus({preventScroll:true});}});
  $("atlas-search").addEventListener("input",atlasSearch);
  $("atlas-search").addEventListener("keydown",event=>{if(event.key==="Escape")$("search-results").hidden=true;});
  $("search-options").addEventListener("click",event=>{
    const item=event.target.closest("[data-point]");
    if(!item) return;
    state.point=data.rodadas[$("atlas-model").value].amostra[Number(item.dataset.point)];
    state.atlas=state.point[2];
    $("atlas-search").value=state.point[3];
    $("search-results").hidden=true;
    atlas();
    $("atlas-search").focus({preventScroll:true});
  });
  $("map-guide").addEventListener("toggle",()=>{if($("map-guide").open)mapExample();});
  document.addEventListener("click",event=>{
    const button=event.target.closest("[data-preset]");
    if(button)selectPreset(button.dataset.preset);
    if(!event.target.closest(".map-search"))$("search-results").hidden=true;
  });
  $("compare-model").addEventListener("change",() => { state.compare=new Set($("compare-model").value==="integral"?["1","-1"]:["5","4"]);compare(); });
  $("compare-selections").addEventListener("click",event=>{
    const button=event.target.closest("[data-compare]");
    if(!button)return;
    const id=button.dataset.compare;
    if(state.compare.has(id)){if(state.compare.size===1)return;state.compare.delete(id);}
    else if(state.compare.size<($("compare-source").value==="compare"?2:4))state.compare.add(id);
    compare();
    $("compare-selections").querySelector('[data-compare="'+id+'"]').focus({preventScroll:true});
  });
  $("compare-current").addEventListener("click",()=>{
    $("compare-model").value=$("atlas-model").value;
    $("compare-source").value=$("atlas-source").value;
    state.compare=new Set([state.atlas]);location.hash="comparar";
  });
  $("ranks").addEventListener("click",event=>{const item=event.target.closest("[data-rank]");if(item)openAtlas($("compare-model").value,item.dataset.rank);});
  $("triage-summary").addEventListener("click",event=>{const item=event.target.closest("[data-category]");if(item){state.triage=item.dataset.category;triage();}});
  $("society-controls").addEventListener("click",event=>{
    const button=event.target.closest("[data-context]");
    if (button){state.society=button.dataset.context;context();}
  });
  $("society-action").addEventListener("click",event=>{
    const section=contextCharts[state.society];
    if(section.preset){event.preventDefault();selectPreset(section.preset);}
    else if(section.category)state.triage=section.category;
  });
  $("export-series").addEventListener("click",exportSeries);
  $("see-noise").addEventListener("click",()=>openAtlas("exploratorio","-1"));
  for(const id of ["rank-start","rank-end"]) $(id).replaceChildren(...periods.map((label,i)=>new Option(label,String(i))));
  $("rank-end").value="5";
  document.querySelector(".hero-wave").innerHTML=data.anos.filter((_,i)=>i%2===0).map((_,i)=>{
    const j=i*2, count=data.cobertura_anual.mb[j]+data.cobertura_anual.kg[j];
    return '<i style="--amplitude:'+Math.min(98,15+count/17)+'%;--shift:'+((i%4)*3-5)+'px"></i>';
  }).join("");
  window.addEventListener("hashchange",()=>{if(location.hash!=="#conteudo")navigate();});
  navigate();
})();
