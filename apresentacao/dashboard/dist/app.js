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
  const triColors = {"Conteúdo sexual":"#117d70","Violência":"#a94f30","Criminalidade":"#2d60a8"};
  const categories = Object.keys(triColors);
  const state = {atlas:"5", model:"exploratorio", compare:new Set(["5","4"]), triage:"Conteúdo sexual"};
  const plots = new Map();
  const getGroups = mode => data.rodadas[mode].grupos;
  const ids = mode => Object.keys(getGroups(mode)).sort((a,b) => a >= 0 && b >= 0 ? a-b : b-a);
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
    $("story-metrics").innerHTML=lines.map(s=>{
      const a=s.rows[0], b=s.rows.at(-1);
      return '<div class="story-row" style="--story-color:'+s.color+'"><span>'+esc(s.name)+'</span><strong>'+pct(a.value)+' a '+pct(b.value)+'</strong><small>'+pp(b.value-a.value)+'</small></div>';
    }).join("");
    $("noise-summary").innerHTML=[["Análise integral",12331,colors[0]],["Ensaio com versos",27246,colors[1]]].map(([name,count,color])=>{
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
        for(const [x,y,id,title,artist,year] of batch) {
          const cx=fx(x),cy=fy(y);
          ctx.beginPath(); ctx.arc(cx,cy,main?3.1:2.15,0,Math.PI*2);ctx.fill();
          points.push({x:cx,y:cy,text:[title,artist+" · "+year, model.grupos[id]?.nome??"Revisão de transcrição"].join("\n")});
        }
      }
      ctx.globalAlpha=1;
      return points.reverse();
    });
    $("map-information").textContent=n(selected.length)+" pontos em destaque na amostra · Eixos UMAP 1 e UMAP 2. A fonte escolhida altera a curva.";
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
    $("atlas-source-label").textContent=sources[source]+" · todos os registros da faixa no denominador.";
    drawLines("atlas-line",[groupLine(mode,state.atlas,source,"period",colors[0])]);
    drawMap(mode,state.atlas);
  }

  function openAtlas(mode,id) {
    $("atlas-model").value=mode;
    state.atlas=id;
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
    const chosen=[...state.compare];
    $("compare-selections").innerHTML=ids(mode).map(id=>'<button type="button" class="chip" data-compare="'+id+'" aria-pressed="'+state.compare.has(id)+'" '+(!state.compare.has(id)&&chosen.length>=4?"disabled":"")+'>'+esc(group[id].nome)+'</button>').join("");
    const series=chosen.map((id,i)=>groupLine(mode,id,source,grain,colors[i],metric));
    labelLegend($("compare-legend"),series);
    drawLines("compare-lines",series,{metric});
    $("compare-note").textContent = (grain==="rolling"?"Cada ponto soma as contagens dos cinco anos encerrados no ano indicado. ":"") +
      (source==="kg"?"O Kaggle não fornece anos para as três primeiras faixas deste acervo. ":"") +
      (source==="text"?"Cada faixa usa as contagens de textos distintos da rodada.":"Cada faixa inclui o ruído no denominador.");
    table($("series-table"),["Grupo","Faixa","No grupo","Total na faixa","Participação"],series.flatMap(s=>s.rows.map(r=>[s.name,r.label,r.total?n(r.count):"—",r.total?n(r.total):"—",pct(r.value)])));
    ranks();
  }

  function ranks() {
    const start=Number($("rank-start").value),end=Number($("rank-end").value);
    const mode=$("compare-model").value, source=$("compare-source").value;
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
    for (const id of state.compare) {
      const name=getGroups(mode)[id].nome;
      for (const row of getSeries(mode,id,source,grain)) {
        rows.push([name,row.label,row.total?row.count:"",row.total||"",row.value===null?"":decimal.format(row.value),sources[source]]);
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
    urban:{years:[1970,1980,1991,2000,2010,2022],values:[["Grau de urbanização",colors[0],[55.92,67.59,75.59,81.25,84.36,87.41]]],note:"População residente · 93,1 milhões em 1970 e 203,1 milhões em 2022.",source:"IBGE · Censo Demográfico",url:"https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102138.pdf#page=97"},
    crime:{years:range(2014,2025),unit:" /100 mil",values:[["Registrados",colors[1],[30.2,29.3,30.8,32.1,28.2,22,23.9,22.8,22.1,21.7,20.1]],["Estimados",colors[2],[32,31.1,32.7,33.8,30.7,25.5,26.6,25.3,24.9,23.5,23.4]]],note:"Homicídios por 100 mil habitantes. O indicador cobre violência letal.",source:"Ipea e FBSP · Atlas da Violência 2026",url:"https://repositorio.ipea.gov.br/entities/publication/9ab87dfc-33eb-4ac2-8a54-f4f1543dabbc"},
    religion:{years:[2010,2022],values:[["População evangélica no Brasil",colors[0],[21.7,26.9]]],note:"Pessoas de 10 anos ou mais, por religião declarada. No Distrito Federal, o percentual de 2022 foi 29,2%.",source:"IBGE · Censo Demográfico 2022",url:"https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/3f1708b5d315aca50d5a7d8764469c45.pdf#page=9"}
  };
  function context() {
    const chart = contextCharts[$("context-select").value];
    const series=chart.values.map(([name,color,values])=>({
      name,color,rows:chart.years.map((year,i)=>({label:String(year), y:values[i]}))
    }));
    labelLegend($("context-legend"),series);
    drawLines("context-chart",series,{positions:chart.years,unit:chart.unit});
    $("context-note").innerHTML=esc(chart.note)+' <a href="'+chart.url+'" target="_blank" rel="noopener">'+esc(chart.source)+'</a>';
  }

  const pages={panorama:overview,atlas,comparar:compare,triagem:triage,metodo:context};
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
    ["triage-source",triage],["triage-model",triage],["context-select",context]
  ]) $(id).addEventListener("change",action);
  $("atlas-model").addEventListener("change",() => { state.atlas=$("atlas-model").value==="integral"?"0":"5"; atlas(); });
  $("topic-list").addEventListener("click",event=>{const t=event.target.closest("[data-topic]");if(t){state.atlas=t.dataset.topic;atlas();$("topic-list").querySelector('[data-topic="'+state.atlas+'"]').focus({preventScroll:true});}});
  $("compare-model").addEventListener("change",() => { state.compare=new Set($("compare-model").value==="integral"?["1","-1"]:["5","4"]);compare(); });
  $("compare-selections").addEventListener("click",event=>{
    const button=event.target.closest("[data-compare]");
    if(!button)return;
    const id=button.dataset.compare;
    if(state.compare.has(id)){if(state.compare.size===1)return;state.compare.delete(id);}
    else if(state.compare.size<4)state.compare.add(id);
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
  $("export-series").addEventListener("click",exportSeries);
  $("see-noise").addEventListener("click",()=>openAtlas("exploratorio","-1"));
  $("see-integral-noise").addEventListener("click",()=>openAtlas("integral","-1"));
  for(const id of ["rank-start","rank-end"]) $(id).replaceChildren(...periods.map((label,i)=>new Option(label,String(i))));
  $("rank-end").value="5";
  document.querySelector(".hero-wave").innerHTML=data.anos.filter((_,i)=>i%2===0).map((_,i)=>{
    const j=i*2, count=data.cobertura_anual.mb[j]+data.cobertura_anual.kg[j];
    return '<i style="--amplitude:'+Math.min(98,15+count/17)+'%;--shift:'+((i%4)*3-5)+'px"></i>';
  }).join("");
  window.addEventListener("hashchange",navigate);
  navigate();
})();
