const C = {bg:"#F6F5F0", paper:"#FEFDF8", ink:"#193047", muted:"#4B5B69", blue:"#2D4BBC", teal:"#087976", clay:"#AF502D", gray:"#7D8D98", pale:"#C8D0D2", grid:"#D9DFE0", white:"#FFFFFF"};
const palette = ["#2D4BBC","#087976","#AD512F","#6F4C8C","#366B84","#B2721B","#837129","#845347","#B1406B","#516342"];
const invis = {style:"solid",fill:"none",width:0};
const grid = {style:"solid",fill:C.grid,width:1};
const axis = {typeface:"Arial",fontSize:"13pt",color:C.muted};
const decades = ["1970–79","1980–89","1990–99","2000–09","2010–19","2020–26"];
const local = "Projeto Redes Neurais · resultados_topicos/revisao_metodologica e resultados_topicos/exploracao_visual";
const design = "Referência metodológica: Brandizzi, L. E. N. JuriDiscovery (2026). Adaptação a letras de músicas.";
const modeName = {integral:"Análise integral", exploratorio:"Ensaio com trechos"};
const fmt = (x,n=0) => x == null ? "—" : x.toLocaleString("pt-BR",{minimumFractionDigits:n,maximumFractionDigits:n});
const pct = (x,n=2) => fmt(x,n)+"%";
const pp = x => (x>0?"+":x<0?"−":"")+fmt(Math.abs(x),2)+" p.p.";
const groupIds = mode => Object.keys(mode.grupos).sort((a,b)=> a==="-1" ? 1 : b==="-1" ? -1 : Number(a)-Number(b));
const colorOf = id => Number(id)<0 ? C.gray : palette[Number(id)%palette.length];
const pos = (left,top,width,height)=>({left,top,width,height});
const volume = x => x.reduce((a,b)=>a+b,0);

function tx(s,name,str,x,y,w,h,size,o={}) {
  const q=s.shapes.add({name,geometry:"textbox",position:pos(x,y,w,h),fill:"none",line:invis});
  q.text=String(str);
  q.text.style={typeface:"Arial",fontSize:size+"pt",color:o.color??C.ink,bold:o.b??false,italic:o.i??false,insets:0,verticalAlignment:"top",alignment:o.a??"left"};
  return q;
}
function box(s,name,x,y,w,h,fill=C.paper) {
  return s.shapes.add({name,geometry:"rect",position:pos(x,y,w,h),fill,line:invis});
}
function base(deck,title,sub,foot,notes=[],sources=[local]) {
  const s=deck.slides.add({width:1280,height:720});
  s.background.fill=C.bg;
  tx(s,"Title",title,66,52,1148,62,title.length>54?29:32,{b:true});
  tx(s,"Subtitle",sub,69,116,1138,51,16,{color:C.muted});
  box(s,"Linha do rodapé",69,654,1140,1,C.grid);
  tx(s,"Rodapé",foot,69,671,1140,32,10,{color:C.muted,i:true});
  s.speakerNotes.text=[
    ...notes.map(n=>({bulletCharacter:"•",runs:[n]})),
    {runs:[]},{runs:[{run:"Fontes",style:{bold:true}}]},
    ...sources.map(n=>({bulletCharacter:"•",runs:[n]}))
  ];
  return s;
}
function metric(s,label,value,detail,x,y,w,c=C.teal) {
  box(s,label,x,y,w,132,C.paper);
  box(s,"Cor · "+label,x,y,4,132,c);
  tx(s,label,label,x+20,y+11,w-38,31,13,{color:C.muted,b:true});
  tx(s,"Valor · "+label,value,x+20,y+40,w-38,53,31,{color:c,b:true});
  tx(s,"Detalhe · "+label,detail,x+20,y+96,w-38,32,12,{color:C.muted});
}
function split(s,items,top=192) {
  const w=items.length===3?355:549;
  items.forEach(([head,body,c=C.teal],i)=>{
    const x=70+i*(w+33);
    box(s,head,x,top,w,374,C.paper);
    box(s,"Cor · "+head,x,top,w,4,c);
    tx(s,head,head,x+22,top+25,w-44,73,22,{b:true,color:c});
    tx(s,"Texto · "+head,body,x+22,top+108,w-44,245,19,{color:C.ink});
  });
}
function side(s,head,body,x=875,y=204,w=326) {
  tx(s,head,head,x,y,w,58,18,{b:true});
  tx(s,"Texto · "+head,body,x,y+61,w,148,16,{color:C.muted});
}
function line(s,series,categories,area,opts={}) {
  const num=opts.format??"0.0%";
  return s.charts.add("line",{
    position:area,categories,hasLegend:series.length>1,legend:{position:"top",overlay:false,textStyle:axis},
    series:series.map(([name,values,col,symbol="circle",width=3])=>({name,values,valuesFormatCode:num,line:{style:"solid",fill:col,width},marker:{symbol,size:symbol==="none"?2:6,fill:col}})),
    lineOptions:{smooth:false},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid,tickLabelPosition:opts.annual?"none":"low"},
    yAxis:{textStyle:axis,numberFormatCode:num,min:0,max:opts.max,majorGridlines:grid,line:invis}
  });
}
const values = serie => serie.map(r=>r[1]/100);
function hist(s,rows,area,max=undefined,style="0") {
  return s.charts.add("bar",{
    position:area,categories:rows.map(r=>r[0]),hasLegend:false,
    series:[{name:"Quantidade",values:rows.map(r=>r[1]),valuesFormatCode:style,points:rows.map(([,,c],idx)=>({idx,fill:c??C.teal}))}],
    barOptions:{direction:"column",grouping:"clustered",gapWidth:75},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid,tickLabelPosition:"low"},
    yAxis:{textStyle:axis,numberFormatCode:style,min:0,max,majorGridlines:grid,line:invis},
    dataLabels:{showValue:true,position:"outEnd",numberFormatCode:style,numberFormatSourceLinked:false,textStyle:{...axis,bold:true}}
  });
}
function bars(s,rows,{x=70,y=190,w=1097,dy=48,label=340,format=fmt,max=undefined}={}) {
  const maxv=max??Math.max(...rows.map(r=>r[1]));
  for(const [i,[name,value,c=C.teal]] of rows.entries()){
    const yy=y+i*dy;
    tx(s,name,name,x,yy,label-15,32,14,{b:true});
    box(s,"Escala · "+name,x+label,yy+2,w-label-120,21,C.grid);
    if(value>0) box(s,"Barra · "+name,x+label,yy+2,Math.max(2,(w-label-120)*value/maxv),21,c);
    tx(s,"Valor · "+name,format(value),x+w-108,yy,104,32,14,{b:true,a:"right",color:c});
  }
}
function table(s,headers,rows,{x=70,y=174,widths,dy=43,shade=null}={}) {
  for(const [i,row] of [headers,...rows].entries()){
    let xx=x;
    for(const [j,v] of row.entries()){
      const fill=i===0?C.ink:shade?.(i-1,j)??(i%2===1?C.paper:"#EEEFEB");
      box(s,"Célula "+i+" "+j,xx,y+i*dy,widths[j]-2,dy-2,fill);
      tx(s,"Texto "+i+" "+j,v,xx+11,y+i*dy+(dy<=35?6:10),widths[j]-22,dy-2,dy<=35?12:14,
         {b:i===0||j===0,color:i===0?C.white:C.ink,a:j===0?"left":"center"});
      xx+=widths[j];
    }
  }
}
const mapSeries = (name,points,fill,size) => ({name,xValues:points.map(p=>p[0]),values:points.map(p=>p[1]),marker:{symbol:"circle",size,fill},line:invis});
function dotMap(s,mode,selected,area) {
  const b=mode.bounds;
  const left=Math.floor(b[0]-0.3),right=Math.ceil(b[1]+0.3),bottom=Math.floor(b[2]-0.3),top=Math.ceil(b[3]+0.3);
  const series=selected==null
    ? groupIds(mode).slice().reverse().map(k=>mapSeries(mode.grupos[k].nome,mode.fundo[k],colorOf(k),k==="-1"?3:5))
    : [mapSeries("Outros pontos",Object.entries(mode.fundo).filter(([k])=>k!==selected).flatMap(([,p])=>p),C.pale,3),
       mapSeries(mode.grupos[selected].nome,mode.grupos[selected].mapa,colorOf(selected),selected==="-1"?4:5)];
  s.charts.add("scatter",{
    position:area,series,scatterOptions:{style:"marker"},hasLegend:false,
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{position:"bottom",tickLabelPosition:"low",crossesAt:bottom,min:left,max:right,textStyle:axis,majorGridlines:grid},
    yAxis:{position:"left",tickLabelPosition:"low",crossesAt:left,min:bottom,max:top,textStyle:axis,majorGridlines:grid}
  });
  tx(s,"Eixo do mapa","UMAP 1",area.left+area.width-114,area.top+area.height-2,111,22,11,{color:C.muted,a:"right"});
  tx(s,"Eixo do mapa","UMAP 2",area.left+16,area.top-1,110,22,11,{color:C.muted});
}
function notesAtlas(g,id,kind) {
  const records=g.serie.map(([d,p,n,N],i)=>decades[i]+": "+fmt(n)+"/"+fmt(N)+" ("+pct(p)+")");
  return [
    modeName[kind]+(id==="-1"?" · atribuição HDBSCAN −1.":" · tópico "+id+"."),
    "Em ordem, os seis períodos registraram "+records.join("; ")+".",
    "A taxa mede a participação no catálogo. O ano é de catálogo; gênero musical ficou fora do agrupamento."
  ];
}
function atlas(deck,d,kind,id,view) {
  const mode=d.rodadas[kind],g=mode.grupos[id],c=colorOf(id);
  const [first,last]=[g.serie[0],g.serie.at(-1)];
  const meta=modeName[kind]+" · "+(id==="-1"?"letras sem grupo estável":"grupo "+id);
  const note=notesAtlas(g,id,kind);
  const foot="LRCLIB · "+modeName[kind]+" · 34.528 registros de 1970 a 2026.";
  let s;
  if(view===0){
    s=base(deck,g.nome+" no mapa",meta+" · amostra de letras distintas",foot,[
      ...note,"Uma segunda projeção UMAP, de duas dimensões, foi usada para leitura. O agrupamento usou cinco dimensões.",
      "Os grupos menores foram sobreamostrados para que apareçam. Distâncias no mapa são aproximadas."
    ]);
    dotMap(s,mode,id,pos(67,188,772,406));
    side(s,id==="-1"?"Pontos em destaque":"Letras em destaque",g.descricao,872,193);
    metric(s,"No mapa",fmt(g.mapa.length),"letras distintas da amostra",872,415,323,c);
    tx(s,"Leitura do mapa","Os pontos cinza dão referência de posição.",874,565,319,54,13,{color:C.muted});
  } else if(view===1) {
    s=base(deck,g.nome+" por período",meta+" · participação dentro de cada faixa","O denominador inclui o ruído. A última faixa vai de 2020 a 2026.",[
      ...note,"A linha MusicBrainz usa as mesmas atribuições; restringe os registros ao ano vindo dessa fonte.",
      "A faixa final com ano MusicBrainz contém 1.340 registros, ante 4.586 na análise consolidada."
    ]);
    line(s,[["Consolidada",values(g.serie),c],["Só MusicBrainz",values(g.bases.MusicBrainz),C.blue===c?C.teal:C.blue,"square"]],decades,pos(66,182,770,399));
    metric(s,"1970–1979",pct(first[1]),fmt(first[2])+" de "+fmt(first[3])+" registros",875,189,320,c);
    metric(s,"2020–2026",pct(last[1]),fmt(last[2])+" de "+fmt(last[3])+" registros",875,343,320,c);
    tx(s,"Variação entre pontas",pp(last[1]-first[1]),894,504,296,58,25,{b:true,color:c});
    tx(s,"Faixa de pico","Maior proporção em "+decades[d.decadas.indexOf(g.pico[0])]+".",894,555,290,54,13,{color:C.muted});
  } else if(view===2) {
    s=base(deck,id==="-1"?g.nome+" em exemplos":g.nome+" em letras",meta,foot,[
      ...note,"Os títulos ilustram leituras possíveis e pertencem ao catálogo. A frequência de artistas conta registros."
    ]);
    const ex=g.exemplos.split(" | ");
    const descricao=kind==="integral"&&id==="0"
      ? "Palavras como amor, coração e vida aproximam narrativas que vão de relacionamentos a histórias sobre trabalho."
      : kind==="exploratorio"&&id==="-1"
        ? "Letras sem grupo estável no ensaio com até cinco versos. O ruído é maior nesta rodada e inclui canções reconhecíveis."
        : g.descricao;
    tx(s,"Descrição",descricao,72,181,1124,81,23,{b:true});
    for(const [i,e] of ex.slice(0,2).entries()){
      const [song,...art]=e.split(" · ");
      const x=70+i*567;
      box(s,"Exemplo · "+song,x,285,540,116,C.paper);
      box(s,"Cor · "+song,x,285,540,4,c);
      tx(s,"Canção · "+song,song,x+17,304,504,40,song.length>37?18:21,{b:true,color:c});
      tx(s,"Artista · "+song,art.join(" · "),x+17,355,504,36,15,{color:C.muted});
    }
    metric(s,"Registros",fmt(g.n),"no período inteiro",70,451,350,c);
    metric(s,"Textos distintos",fmt(g.textos),"após normalização de texto",448,451,350,c);
    metric(s,"Artistas",fmt(g.artistas),"no grupo ou no ruído",826,451,350,c);
  } else {
    s=base(deck,g.nome+" ano a ano",meta+" · taxa anual e proporção móvel de cinco anos","Os extremos da série podem ter menos registros. Cada gráfico tem escala própria.",[
      ...note,"A proporção móvel soma os numeradores e denominadores dos cinco anos encerrados no ano do eixo. Começa em 1974.",
      "O cenário de textos distintos conta cada letra normalizada uma vez no catálogo. A década dessa letra segue o registro selecionado."
    ]);
    const finite=g.anual.filter(Number.isFinite);
    line(s,[["Ano",g.anual,C.gray,"none",1.5],["5 anos",g.movel,c,"none",3]],d.anos.map(String),pos(57,194,786,374),{annual:true});
    const ticks=[1970,1980,1990,2000,2010,2020,2026];
    ticks.forEach(a=>tx(s,"Ano "+a,a,122+((a-1970)/56)*702-22,572,44,24,11,{a:"center",color:C.muted}));
    const distinct=g.bases["Por texto distinto"];
    metric(s,"Por texto distinto",pp(distinct.at(-1)[1]-distinct[0][1]),pct(distinct[0][1])+" → "+pct(distinct.at(-1)[1]),876,197,321,c);
    const max=finite.length?Math.max(...finite):0;
    const year=d.anos[g.anual.indexOf(max)];
    side(s,"Maior taxa anual",year+" · "+pct(max*100)+" em "+fmt(d.totais_ano[year])+" registros da base naquele ano.",881,375,310);
  }
  return s;
}

export function makeAtlas({presentation,input}) {
  const list=[];
  let slot=19;
  for(const [kind, mode] of Object.entries(input.data.rodadas)){
    for(const id of groupIds(mode)){
      if(slot>=input.first && slot<=input.last){
        for(let v=0;v<4;v++){
          const slide=atlas(presentation,input.data,kind,id,v);
          list.push([slot+v,slide.id]);
        }
      }
      slot+=4;
    }
  }
  return {list,total:presentation.slides.items.length};
}

function intro(deck,d,i) {
  const I=d.rodadas.integral,E=d.rodadas.exploratorio;
  let s;
  switch(i){
    case 2:
      s=base(deck,"34.528 registros de 1970 a 2026","Quais assuntos aparecem nas letras e como sua participação muda no catálogo?",
        "O ano é o registrado no catálogo. O corpus usa as letras já reunidas no projeto.",
        ["O registro é identificado pelo par artista e título. Gravações diferentes podem trazer a mesma letra.","Nesse recorte há 29.376 textos distintos após limpeza; a base inclui 1.064 artistas."],[local]);
      metric(s,"Registros","34.528","pares de artista e título",72,207,350);
      metric(s,"Textos distintos","29.376","após limpeza e normalização",451,207,350,C.blue);
      metric(s,"Artistas","1.064","no recorte de 1970 a 2026",830,207,350,C.clay);
      tx(s,"Pergunta do estudo","Ler padrões na letra, reconhecer exemplos e acompanhar o tamanho dos grupos em cada período.",73,418,1045,152,27,{b:true});
      break;
    case 3:
      s=base(deck,"A base tem volumes diferentes a cada década","Total de registros por faixa de ano de catálogo","2020–26 cobre sete anos. A comparação principal usa proporções.",["Somar os seis volumes gera os 34.528 registros da análise."]);
      hist(s,decades.map((k,j)=>[k,d.volume[j],j===5?C.clay:C.teal]),pos(70,195,1114,415),11000);
      break;
    case 4:
      s=base(deck,"De onde vêm os anos das músicas","Letras da LRCLIB com anos vindos do MusicBrainz ou do Kaggle",
        "Fonte do ano é metadado. O agrupamento usa somente o texto da letra.",
        ["A coluna MusicBrainz/Kaggle identifica a fonte escolhida para o ano de cada registro.","A análise de sensibilidade mantém os mesmos tópicos e restringe o catálogo a uma fonte de ano."]);
      metric(s,"MusicBrainz",fmt(volume(d.musicbrainz)),"registros com ano dessa fonte",72,184,530,C.teal);
      metric(s,"Kaggle",fmt(volume(d.kaggle)),"registros com ano dessa fonte",640,184,530,C.blue);
      table(s,["Ano da fonte",...decades],[["MusicBrainz",...d.musicbrainz.map(n=>fmt(n))],["Kaggle",...d.kaggle.map(n=>fmt(n))]],{y:372,widths:[246,144,144,144,144,144,144],dy:54});
      break;
    case 5:
      s=base(deck,"A rede neural transforma texto em vetores","O multilingual E5 small gera a representação usada para encontrar vizinhos",
        "Embeddings de um modelo pré-treinado. A descoberta é não supervisionada.",
        ["A rede pré-treinada mapeia a letra, ou segmentos no ensaio, para um vetor de dimensão 384.","Ano, artista e gênero musical não entram como atributos explícitos do modelo."],
        [local,"Wang et al., Multilingual E5 Text Embeddings. https://huggingface.co/intfloat/multilingual-e5-small"]);
      split(s,[["Letra limpa","O preparo reduz marcações e ruídos de transcrição. A letra fornece a entrada."],["Rede E5","Um encoder pré-treinado representa cada entrada com 384 valores.",C.blue],["Vizinhança","A representação ajuda a identificar textos próximos antes do agrupamento.",C.clay]]);
      break;
    case 6:
      s=base(deck,"Como o BERTopic encontra os grupos","A descoberta, a leitura dos grupos e o uso do ano vêm em etapas",
        "Os anos de catálogo entram na análise temporal. Adaptação da dissertação de Loreane Brandizzi.",
        ["UMAP reduz os vetores para cinco dimensões usadas no HDBSCAN. Um segundo mapa em duas dimensões serve à visualização.",
         "HDBSCAN usa densidade e sinaliza pontos −1. c-TF-IDF ajuda a descrever grupos; os nomes vêm da leitura de termos e exemplos."],
        [local,design,"Grootendorst, BERTopic. https://arxiv.org/abs/2203.05794"]);
      split(s,[["UMAP","Reduz as 384 dimensões do vetor para cinco, preservando parte da estrutura de vizinhança."],
        ["HDBSCAN","Identifica regiões densas e mantém um código de ruído nas letras sem associação estável.",C.blue],
        ["c-TF-IDF e leitura","Palavras e expressões ajudam a ler cada grupo. Exemplos orientam o nome temático.",C.clay]]);
      break;
    case 7:
      s=base(deck,"Duas leituras sobre as mesmas letras","A rodada integral dá a visão principal. A rodada com trechos aprofunda a exploração.",
        "As duas rodadas usam os mesmos 34.528 registros de 1970 a 2026.",
        ["As atribuições pertencem a modelos diferentes; o mesmo registro pode cair em posições diferentes.","A rodada em trechos limita a entrada a até cinco partes úteis e tem mais ruído. Os rótulos das duas análises nunca são somados."],
        [local,design]);
      split(s,[["Análise integral","Usa a letra como unidade. A revisão deixou seis grupos interpretados, 12.331 registros no ruído e 80 em revisão de transcrição."],
        ["Ensaio com trechos","Usa até cinco versos distintos por letra na representação. Os dez grupos têm vocabulário mais específico e 27.246 registros ficaram no ruído.",C.blue]]);
      break;
    case 8:
      s=base(deck,"O que cada ponto do mapa representa","Os mapas usam coordenadas UMAP em duas dimensões e mantêm a posição dentro da rodada",
        "A amostra favorece a visibilidade dos grupos pequenos. A participação vem das curvas.",
        ["Projeção de duas dimensões e amostra de textos distintos. Coordenadas podem mudar entre as duas rodadas.","Não se usam contagens visuais de pontos como estimativa de participação."]);
      dotMap(s,E,"5",pos(69,181,763,420));
      side(s,"Um ponto por letra","As letras do grupo em destaque têm cor. Pontos cinza situam os outros grupos e letras em relação a ele.",875,218);
      side(s,"Quando muda a cor","Os mapas do mesmo ensaio preservam as coordenadas. Só muda a seleção em destaque.",875,415);
      break;
    case 9:
      s=base(deck,"Como ler as curvas no tempo","Exemplo real da participação de Dança e festa em duas faixas",
        "A taxa divide os registros no grupo por todos os registros do período, inclusive o ruído.",
        ["O cálculo para 1970–1979 é 31/3.138. Para 2020–2026 é 179/4.586.","A janela de cinco anos agrega numeradores e denominadores. A comparação de pontas usa pontos percentuais."]);
      metric(s,"1970–1979","0,99%","31 de 3.138 registros",72,199,350,C.teal);
      metric(s,"2020–2026","3,90%","179 de 4.586 registros",451,199,350,C.teal);
      metric(s,"Diferença",pp(E.grupos["5"].serie.at(-1)[1]-E.grupos["5"].serie[0][1]),"entre as faixas de ponta",830,199,350,C.teal);
      tx(s,"Como comparar","As faixas têm tamanhos diferentes. A proporção mostra quanto o grupo ocupa em cada catálogo do período.",73,408,1050,135,24,{b:true});
      break;
    case 10:
      s=base(deck,"Por que parte das letras fica no ruído","O HDBSCAN sinaliza letras sem uma associação suficientemente estável à densidade dos grupos",
        "O ruído entra nas contagens, no denominador das taxas e nos mapas.",
        ["A etiqueta −1 não significa que uma letra não tenha assunto. Grupos pequenos, letras com vários temas e limites de densidade podem gerar essa etiqueta.",
         "A análise integral mantém 80 entradas à parte para revisão de transcrição."]);
      split(s,[["12.331 no integral","35,71% dos 34.528 registros. A revisão confirmou 41 reatribuições de casos inicialmente no ruído."],
        ["27.246 no ensaio","78,91% dos mesmos registros. Os grupos do ensaio servem à exploração e pedem cuidado ao generalizar.",C.blue]]);
      break;
    case 11:
    case 12: {
      const kind=i===11?"integral":"exploratorio",model=d.rodadas[kind];
      const ids=groupIds(model).filter(k=>k!=="-1"), rows=ids.map(id=>[model.grupos[id].nome,fmt(model.grupos[id].n),pct(100*model.grupos[id].n/34528)]);
      s=base(deck,i===11?"Os seis grupos da análise integral":"Os dez grupos do ensaio com trechos",
        "Nomes interpretativos, contagem e participação sobre o catálogo inteiro",
        i===11?"Outros 12.331 registros aparecem no ruído e 80 em revisão de transcrição.":"Outros 27.246 registros permanecem no ruído.",
        ["O número do grupo é interno à rodada. Grupos com nomes parecidos podem conter letras diferentes."]);
      table(s,["Grupo","Registros","% dos 34.528"],rows,{y:175,widths:[620,245,245],dy:i===11?56:40});
      break;
    }
    case 13:
    case 14: {
      const kind=i===13?"integral":"exploratorio",model=d.rodadas[kind];
      const ids=groupIds(model).filter(k=>k!=="-1");
      const mid=(r,j)=>{
        if(j===0)return undefined;
        const se=model.grupos[ids[r]].serie;
        const q=se[j-1][1]/Math.max(...se.map(x=>x[1]));
        return q>.89?"#A9D4C8":q>.62?"#C3DFD7":q>.31?"#D9EAE5":"#E9F1EF";
      };
      s=base(deck,i===13?"Participação por década no integral":"Participação por década no ensaio",
        "A cor marca os períodos de maior participação dentro de cada linha",
        "Cada percentual usa todos os registros da faixa. Escala da cor relativa ao maior valor da linha.",
        ["Use os valores escritos para comparar grupos diferentes. As cores mostram o que foi alto para aquele grupo."]);
      table(s,["Grupo",...decades],ids.map(k=>[model.grupos[k].nome,...model.grupos[k].serie.map(r=>pct(r[1]))]),
        {y:177,widths:[336,131,131,131,131,131,131],dy:i===13?54:40,shade:mid});
      break;
    }
    case 15:
      s=base(deck,"O ruído muda de tamanho nas duas rodadas","Participação das letras sem grupo estável em cada faixa","A análise usa a mesma base com duas representações de texto.",["Compare a cobertura de grupos em cada rodada, sem forçar atribuições."]);
      line(s,[["Integral",values(I.grupos["-1"].serie),C.teal],["Ensaio",values(E.grupos["-1"].serie),C.blue,"square"]],decades,pos(67,185,820,420),{max:1,format:"0%"});
      metric(s,"Integral","35,71%","proporção no catálogo inteiro",887,211,300,C.teal);
      metric(s,"Ensaio","78,91%","proporção no catálogo inteiro",887,369,300,C.blue);
      break;
    case 16: {
      const biggest=Object.entries(d.transicao["0"]).sort((a,b)=>b[1]-a[1]).slice(0,7);
      s=base(deck,"O grupo amplo se distribui no ensaio","As mesmas 19.527 letras do grupo afetivo amplo, reclassificadas com a representação de trechos",
        "Sete destinos mais frequentes no ensaio. O grupo de origem é o tópico 0 da análise integral.",
        ["Como há muita dispersão, é prudente evitar chamar o grupo amplo inteiro de amor.","Os sete destinos estão ordenados por contagem."]);
      bars(s,biggest.map(([k,n])=>[E.grupos[k].nome,n,colorOf(k)]),{y:184,dy:60});
      break;
    }
    case 17:
    case 18: {
      const model=i===17?I:E;
      s=base(deck,i===17?"Mapa geral da análise integral":"Mapa geral do ensaio com trechos",
        "As cores mostram os grupos interpretados na amostra de letras distintas",
        "Amostra por grupo. As coordenadas só são comparáveis dentro da mesma rodada.",
        ["Dê atenção à sobreposição na projeção visual. O HDBSCAN agrupou em cinco dimensões."]);
      dotMap(s,model,null,pos(67,188,770,417));
      groupIds(model).forEach((id,j)=>{
        box(s,"Cor · "+id,878,202+j*34,11,11,colorOf(id));
        tx(s,"Grupo · "+id,model.grupos[id].nome,901,197+j*34,297,30,13,{b:id==="-1"});
      });
      break;
    }
    default: throw Error("Posição de abertura desconhecida "+i);
  }
  return s;
}

export function makeIntro({presentation,input}) {
  const list=[];
  for(let i=input.first;i<=input.last;i++) list.push([i,intro(presentation,input.data,i).id]);
  return {list,total:presentation.slides.items.length};
}

const primary = {
  spotify:"Spotify, Uma Década de Spotify no Brasil. https://newsroom.spotify.com/decade-in-brazil-portuguese/",
  alcance:"Spotify, Loud & Clear 2024. https://newsroom.spotify.com/2025-05-28/como-o-spotify-continua-impulsionando-a-industria-musical-brasileira/",
  ifpi:"IFPI, Engaging with Music 2023. https://www.ifpi.org/ifpis-global-study-finds-were-listening-to-more-music-in-more-ways-than-ever/",
  mercado:"Agência Brasil via CNN Brasil, dados da Pró-Música Brasil sobre 2025. https://www.cnnbrasil.com.br/economia/money/mercado/mercado-fonografico-brasileiro-atinge-r-39-bi-de-faturamento-em-2025/",
  mercado23:"Pró-Música Brasil, Mercado Brasileiro de Música 2023. https://pro-musicabr.org.br/wp-content/uploads/2024/03/Mercado-Brasileiro-em-2023.pdf#page=2",
  ibge:"IBGE, Censo Demográfico 2022, Malha de Setores Censitários, tabela 4. https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102138.pdf#page=97",
  religiao:"IBGE, Censo 2022, Religiões, comparação nacional e Distrito Federal. https://agenciadenoticias.ibge.gov.br/media/com_mediaibge/arquivos/3f1708b5d315aca50d5a7d8764469c45.pdf#page=9",
  ipea:"Ipea e FBSP, Atlas da Violência 2026, gráfico 1.1. https://repositorio.ipea.gov.br/server/api/core/bitstreams/6e855a6f-1a5d-494d-90aa-753862e10369/content#page=8",
  iphan:"Iphan, Samba de Roda. https://bcr.iphan.gov.br/bens-culturais/samba-de-roda-do-reconcavo-baiano/",
  chico:"Chico Buarque, Mulheres de Atenas. https://www.chicobuarque.com.br/obra/cancao/155"
};

const footTriagem="Marcadores indicam candidatos à leitura. Cada taxa usa todos os registros da sua faixa.";
function triagemSlide(deck,d,cat) {
  const q=d.triagem[cat], ser=q.series.Consolidada;
  const n=volume(ser.map(r=>r[1]));
  const leitura={
    Criminalidade:["Os termos acionaram 127 letras. A maior parte dos casos revisados na ponta recente pediu descarte ou cautela.","Antes: 3 de 3 com contexto. Depois: 5 de 15."],
    Violência:["Os termos acionaram 130 letras. As taxas das pontas são 0,16% e 0,15%.","Antes: 0 de 5 com contexto. Depois: 6 de 7."],
    "Conteúdo sexual":["Os termos acionaram 500 letras. A direção também aparece no MusicBrainz.","Antes: 5 de 15 com contexto. Depois: 15 de 15."]
  }[cat];
  const s=base(deck,"Onde aparece "+cat.toLocaleLowerCase("pt-BR"),"Taxa por período e distribuição dos marcadores nos grupos da análise integral",
    footTriagem,[
    "Casos sinalizados por período: "+ser.map((r,i)=>decades[i]+" "+fmt(r[1])+"/"+fmt(r[2])).join("; ")+".",
    leitura[0],leitura[1],"A triagem não enumera todas as representações do tema. Uma letra pode aparecer em mais de uma categoria."
  ]);
  const series=["Consolidada","MusicBrainz"].map((f,i)=>[f,q.series[f].map(r=>r[1]/r[2]),i===0?C.teal:C.blue,i===0?"circle":"square"]);
  line(s,series,decades,pos(60,186,672,384));
  const entries=Object.entries(q.atribuicoes.integral).sort((a,b)=>b[1]-a[1]);
  const top=entries.slice(0,2), rest=n-volume(top.map(([,v])=>v));
  tx(s,"Localização","Nos grupos do integral",758,198,430,37,19,{b:true});
  const rows=[...top.map(([id,v])=>[id==="-1"?"Ruído":id==="0"?"Grupo afetivo amplo":d.rodadas.integral.grupos[id].nome,v,colorOf(id)]),["Demais atribuições",rest,C.gray]];
  bars(s,rows,{x:757,y:263,w:440,dy:55,label:206});
  tx(s,"Resumo da revisão",leitura[1],763,460,431,91,17,{b:true,color:C.muted});
  return s;
}

function fechamento(deck,d,i) {
  const I=d.rodadas.integral,E=d.rodadas.exploratorio;
  const dance=E.grupos["5"], water=E.grupos["4"];
  let s;
  switch(i) {
    case 93: {
      s=base(deck,"As duas direções resistem a recortes da base","Dança e festa sobe e Água e paisagens recua em todos os recortes.",
        "Taxas entre 1970–79 e 2020–26. Cada recorte tem seu próprio denominador.",
        ["A base MusicBrainz tem 3.138 registros no início e 1.340 no fim. O recorte por texto distinto tem 2.226 no início e 4.474 no fim.",
         "Essas conferências mantêm as atribuições da rodada exploratória. O controle de janelas iguais compara 1970–76 e 2020–26: 21/2.115 para 179/4.586 em Dança e festa e 89/2.115 para 42/4.586 em Água e paisagens."]);
      const ar=(ser)=>[pct(ser[0][1])+" → "+pct(ser.at(-1)[1]),pp(ser.at(-1)[1]-ser[0][1])];
      table(s,["Recorte","Dança e festa","Variação","Água e paisagens","Variação"],[
        ["Consolidado",...ar(dance.serie),...ar(water.serie)],
        ["Só MusicBrainz",...ar(dance.bases.MusicBrainz),...ar(water.bases.MusicBrainz)],
        ["Por texto distinto",...ar(dance.bases["Por texto distinto"]),...ar(water.bases["Por texto distinto"])],
        ["Janelas de sete anos",...ar([[1970,2100/2115],dance.serie.at(-1)]),...ar([[1970,8900/2115],water.serie.at(-1)])]
      ],{y:193,widths:[251,241,167,247,205],dy:66});
      tx(s,"Períodos de janelas iguais","Janelas de sete anos comparam 1970–1976 e 2020–2026.",74,557,1120,36,13,{color:C.muted});
      break;
    }
    case 94:
    case 95: {
      const g=i===94?dance:water;
      s=base(deck,i===94?"Quem aparece em Dança e festa":"Quem aparece em Água e paisagens",
        "Quatro artistas com mais registros no grupo em cada ponta da série",
        "Os números contam registros agrupados no ensaio. Cada coluna usa a escala do seu período.",
        ["As gravações entram pelo ano de catálogo. As contagens dependem dos artistas presentes no acervo e podem incluir versões.","Empates seguem a ordem das atribuições do corpus."]);
      const ca=i===94?C.teal:C.blue;
      tx(s,"Primeira faixa","1970–1979 · "+fmt(g.serie[0][2])+" registros",72,190,544,42,18,{b:true,color:ca});
      tx(s,"Faixa recente","2020–2026 · "+fmt(g.serie.at(-1)[2])+" registros",643,190,545,42,18,{b:true,color:ca});
      bars(s,g.topArtistasFaixa["1970"].map(r=>[...r,ca]),{x:72,y:261,w:535,dy:64,label:206});
      bars(s,g.topArtistasFaixa["2020"].map(r=>[...r,ca]),{x:643,y:261,w:535,dy:64,label:206});
      break;
    }
    case 96: {
      const g=I.grupos["1"];
      s=base(deck,"Fé e louvor muda de direção conforme a fonte","O grupo sobe no catálogo consolidado e recua entre os registros com ano MusicBrainz",
        "Análise integral revisada. Os filtros preservam a atribuição ao grupo.",
        ["O catálogo consolidado passa de 142/3.138 para 279/4.586. No MusicBrainz passa de 142/3.138 para 17/1.340.",
         "O Censo de 2022 indica que 29,2% dos moradores de 10 anos ou mais no DF declararam religião evangélica. A média nacional era 26,9%, ante 21,7% em 2010.",
         "Identidade religiosa declarada, letra agrupada e escuta são três medidas diferentes."],[local,primary.religiao]);
      line(s,[["Consolidada",values(g.serie),C.teal],["Só MusicBrainz",values(g.bases.MusicBrainz),C.blue,"square"]],decades,pos(64,180,775,418));
      metric(s,"Consolidada","4,53% → 6,08%","1970–79 a 2020–26",859,203,340,C.teal);
      metric(s,"Só MusicBrainz","4,53% → 1,27%","1970–79 a 2020–26",859,367,340,C.blue);
      break;
    }
    case 97: {
      const ids=["0","3","2","6"];
      s=base(deck,"Outras curvas que ajudam a contar a história","Os grupos diferem no assunto, no volume e na intensidade da mudança",
        "Ensaio com trechos. Participação no início e no fim do recorte.",
        ["As demais curvas, inclusive grupos pequenos, estão no atlas. No Samba e roda vale ler o repertório dos registros alcançados pela clusterização."]);
      table(s,["Grupo","1970–79","2020–26","Mudança","Total"],ids.map(id=>{
        const g=E.grupos[id],a=g.serie[0], b=g.serie.at(-1);
        return [g.nome,pct(a[1]),pct(b[1]),pp(b[1]-a[1]),fmt(g.n)];
      }),{y:196,widths:[401,160,160,190,195],dy:65});
      break;
    }
    case 101:
      s=base(deck,"Como investigamos três assuntos específicos","Criminalidade, violência e conteúdo sexual por busca lexical e leitura amostral",
        footTriagem,["Triagem sobre a letra inteira, com padrões definidos por categoria.","Os casos podem ter metáfora, menção incidental, enquadramento contextual ou passar despercebidos.","Houve leitura amostral de 60 casos sinalizados nas duas pontas; sem amostra independente das letras que ficaram de fora."]);
      split(s,[["Buscar expressões","Cada categoria tem termos definidos antes da checagem. Uma letra pode acionar mais de uma categoria."],
        ["Contar por faixa","Divide-se o número de sinalizações pelo total de registros. As atribuições mostram onde os casos caíram no modelo.",C.blue],
        ["Ler o contexto","Classifica-se uma amostra das sinalizações em referência contextual, fora do sentido ou ambígua.",C.clay]]);
      break;
    case 103: return triagemSlide(deck,d,"Criminalidade");
    case 104: return triagemSlide(deck,d,"Violência");
    case 105: return triagemSlide(deck,d,"Conteúdo sexual");
    case 106:
      s=base(deck,"Onde a busca acerta e onde deixa passar","Dois casos do catálogo ajudam a interpretar os limites da triagem",
        "Exemplos verificáveis no corpus. O modelo agrupa pela semelhança entre letras.",
        ["Diário de um Detento, na versão de Seu Jorge, aciona criminalidade e está no grupo amplo da análise integral.",
         "Mulheres de Atenas, nas versões de Chico Buarque e Ney Matogrosso, está no ruído integral e passa sem acionar o marcador de violência."],
        [local,primary.chico]);
      split(s,[["Diário de um Detento","Na versão de Seu Jorge, aciona expressões ligadas à criminalidade. No método integral, entra no grupo amplo; no ensaio, fica no ruído."],
        ["Mulheres de Atenas","A leitura reconhece coerção. A busca de violência deixa a canção passar, e o método integral põe as versões de Chico e Ney no ruído.",C.clay]]);
      break;
    case 107: {
      s=base(deck,"A leitura conferiu 60 sinalizações","Contagem manual de casos na primeira e na última faixa",
        "As frações descrevem a amostra de candidatos. A busca não foi avaliada nas letras sem alerta.",
        ["A leitura mostrada é exploratória e restrita aos casos sinalizados. Controles por época e termos precisariam de uma amostra maior."]);
      const rows=Object.entries(d.triagem).flatMap(([cat,q])=>[1970,2020].map(a=>{
        const r=q.revisao[a];
        return [cat,decades[d.decadas.indexOf(a)],fmt(r.referencia_contextual??0),fmt(r.fora_do_sentido??0),fmt(r.ambiguo??0),fmt(volume(Object.values(r)))];
      }));
      table(s,["Categoria","Faixa","Contextual","Fora do sentido","Ambígua","Total"],rows,{y:178,widths:[302,145,153,210,144,155],dy:56});
      break;
    }
    case 108:
      s=base(deck,"O que fizemos com os casos no ruído","A revisão recuperou 41 letras para Fé e louvor na análise integral",
        "A busca por pistas foi seguida de leitura. Ao fim, 12.331 registros conservaram o código de ruído.",
        ["A revisão recuperou 41 casos do ruído para o tópico 1. Sem evidência textual de pertencimento, a música conservou o código −1.",
         "As 80 entradas em revisão de transcrição são registradas separadamente."]);
      split(s,[["Sinal do modelo","O HDBSCAN indicou letras sem grupo estável. Essa etapa mantém a informação de incerteza."],
        ["Leitura dos candidatos","A equipe conferiu a letra antes de recuperar casos específicos para Fé e louvor.",C.blue],
        ["Resultado da revisão","Quarenta e uma letras mudaram de grupo. As demais sinalizações preservaram sua situação documentada.",C.clay]]);
      break;
    case 109:
      s=base(deck,"O que cada fonte consegue medir","As letras, o mercado musical e os indicadores sociais têm unidades diferentes",
        "A justaposição dá contexto histórico. Qualquer explicação causal exigiria um desenho próprio.",
        ["O corpus pesa cada registro da base. Os dados de escuta pesam uso; as receitas pesam valores monetários. IBGE e Ipea usam população e registros administrativos."]);
      split(s,[["Catálogo de letras","Percentual de registros no grupo ou com um marcador dentro de cada faixa de ano."],
        ["Escuta e indústria","Dados de plataforma descrevem quem foi ouvido naquele ambiente. A receita mede dinheiro do setor.",C.blue],
        ["População e saúde","Censo conta moradores. O Atlas da Violência usa dados de mortalidade e estimativas.",C.clay]]);
      break;
    case 110:
      s=base(deck,"Como o público escuta música","O recorte internacional da IFPI inclui o Brasil entre os mercados pesquisados",
        "IFPI · Engaging with Music 2023 · pesquisa com pessoas conectadas de 16 a 64 anos.",
        ["As médias são internacionais. O Brasil integra os mercados pesquisados; o número de horas não é uma média exclusiva do Brasil."],
        [primary.ifpi]);
      metric(s,"Horas por semana","20,7 h","média internacional de escuta",72,203,350);
      metric(s,"Métodos de escuta","7 ou mais","média por pessoa pesquisada",451,203,350,C.blue);
      metric(s,"Participantes","43 mil+","pesquisa em 26 mercados",830,203,350,C.clay);
      tx(s,"Interpretação","Uma letra presente no nosso catálogo pode ter sido ouvida pouco ou muito. Para medir escuta, a unidade precisa vir de pesquisas com ouvintes ou dados de reprodução.",73,411,1088,152,22,{b:true});
      break;
    case 111:
      s=base(deck,"O mercado de música gravada cresceu em 2025","A Pró-Música Brasil reportou expansão nas receitas em relação a 2024",
        "Pró-Música Brasil, conforme reportagem da Agência Brasil publicada pela CNN Brasil.",
        ["O crescimento de 14,1% é o reportado pela fonte. O recorte é o mercado fonográfico brasileiro, incluindo modalidades de receita além do digital."],
        [primary.mercado]);
      metric(s,"Receita em 2025","R$ 3,958 bi","mercado fonográfico brasileiro",72,205,350);
      metric(s,"Variação anual","+14,1%","em relação a 2024",451,205,350,C.blue);
      metric(s,"Posição mundial","8º lugar","ranking da IFPI em 2025",830,205,350,C.clay);
      tx(s,"Interpretação","A expansão mede o ambiente comercial em que circula parte do repertório recente. A participação dos tópicos é calculada no acervo de letras.",73,410,1088,140,22,{b:true});
      break;
    case 112:
      s=base(deck,"O streaming concentra boa parte da receita","O mercado digital passou a ocupar o centro do setor de música gravada",
        "Pró-Música Brasil · balanço de 2023 e reportagem da Agência Brasil sobre 2025.",
        ["Os dois anos têm indicadores diferentes no slide: participação do streaming em 2023 e receita digital em 2025.",
         "Receita de streaming e participação de um tema textual medem fenômenos distintos."],
        [primary.mercado23,primary.mercado]);
      metric(s,"Streaming em 2023","87,1%","das receitas totais do setor",72,207,350);
      metric(s,"Digital em 2025","R$ 3,4 bi","arrecadação digital divulgada",451,207,350,C.blue);
      metric(s,"Digital em 2025","+13,2%","em comparação com 2024",830,207,350,C.clay);
      tx(s,"Interpretação","A circulação hoje passa fortemente por plataformas. As curvas do estudo dão o mesmo peso a cada registro, independentemente de reprodução.",73,407,1088,140,22,{b:true});
      break;
    case 113:
      s=base(deck,"A música brasileira tem presença no Top 50","O Spotify descreve seu próprio ranking diário no Brasil em 2024",
        "Spotify · relatório Loud & Clear. Alcance de uma plataforma.",
        ["Os 84% se referem ao Top 50 diário do Spotify Brasil em 2024. Os 25 milhões de horas por dia incluem escutas dentro e fora do Brasil."],
        [primary.alcance]);
      metric(s,"Top 50 diário","84%","presença de artistas brasileiros",72,207,532,C.teal);
      metric(s,"Escuta por dia","25 milhões+","de horas de música brasileira",641,207,532,C.blue);
      tx(s,"Interpretação","O ranking ajuda a escolher exemplos de grande circulação. A letra precisa passar pela conferência da sua presença no corpus e da sua atribuição ao grupo.",73,414,1088,141,22,{b:true});
      break;
    case 114:
      s=base(deck,"Um encontro entre o piseiro e o grupo Dança e festa","Um exemplo do catálogo e um indicador de circulação musical",
        "O resultado do tópico é do ensaio. A fonte externa é o ranking do Spotify no Brasil.",
        ["Vai Ter Piseiro, de Deavele Santos, é um exemplo real do grupo 5. O indicador do Spotify envolve outro artista, Os Barões da Pisadinha.",
         "A leitura lado a lado situa o estilo no período; estimar causa exigiria medir a exposição e o repertório comparável."],
        [local,primary.spotify]);
      split(s,[["A letra no corpus","Vai Ter Piseiro, de Deavele Santos, aparece em Dança e festa. É uma das 179 entradas do grupo em 2020–2026."],
        ["A circulação no Spotify","Os Barões da Pisadinha lideraram a lista brasileira de artistas mais escutados na plataforma em 2021.",C.blue]]);
      break;
    case 115: {
      const g=E.grupos["2"];
      s=base(deck,"Samba e roda no catálogo e no patrimônio","A participação no grupo recuou no ensaio. O samba de roda tem reconhecimento patrimonial",
        "O indicador do ensaio acompanha letras agrupadas. O Iphan documenta uma prática cultural.",
        ["O Samba de Roda foi registrado no Livro das Formas de Expressão em 2004. O grupo do nosso ensaio inclui repertório mais amplo."],
        [local,primary.iphan]);
      metric(s,"1970–1979",pct(g.serie[0][1]),fmt(g.serie[0][2])+" de "+fmt(g.serie[0][3])+" registros",72,207,350);
      metric(s,"2020–2026",pct(g.serie.at(-1)[1]),fmt(g.serie.at(-1)[2])+" de "+fmt(g.serie.at(-1)[3])+" registros",451,207,350,C.blue);
      metric(s,"Registro do Iphan","2004","Samba de Roda",830,207,350,C.clay);
      tx(s,"Interpretação","O número ajuda a falar da presença do vocabulário no acervo. A documentação do Iphan descreve a história e a continuidade da prática.",73,414,1088,141,22,{b:true});
      break;
    }
    case 116:
      s=base(deck,"Homicídios no Brasil no Atlas da Violência","Taxas por 100 mil habitantes, entre 2014 e 2024",
        "Ipea e FBSP · Atlas da Violência 2026 · registros da saúde e estimativas.",
        ["Em 2024 a saúde registrou 42.590 homicídios. A taxa estimada inclui parte das mortes violentas antes classificadas como causa indeterminada.",
         "O indicador se restringe à violência letal. A triagem de letras trata referências textuais a um conjunto de situações."],
        [primary.ipea]);
      line(s,[["Registrados",[30.2,29.3,30.8,32.1,28.2,22,23.9,22.8,22.1,21.7,20.1],C.blue],
        ["Estimados",[32,31.1,32.7,33.8,30.7,25.5,26.6,25.3,24.9,23.5,23.4],C.clay,"square"]],
        Array.from({length:11},(_,a)=>String(2014+a)),pos(69,185,805,412),{max:40,format:"0"});
      metric(s,"Registros em 2024","42.590","homicídios",883,200,303,C.blue);
      metric(s,"Taxa estimada","23,4","por 100 mil em 2024",883,359,303,C.clay);
      break;
    case 117:
      s=base(deck,"O Brasil se tornou mais urbano no período","O Censo situa a transformação dos domicílios ao longo da série",
        "IBGE, Censo Demográfico 2022, tabela 4. As categorias e datas seguem os censos.",
        ["Entre 1970 e 2022, a população residente passou de 93.139.037 para 203.080.756 e o grau de urbanização passou de 55,92% a 87,41%.",
         "O Censo é contexto para mudanças de repertório. Seria preciso dado geográfico de produção e escuta para testar um vínculo com o grupo Água e paisagens."],
        [primary.ibge]);
      line(s,[["Grau de urbanização",[.5592,.6759,.7559,.8125,.8436,.8741],C.teal]],
        ["1970","1980","1991","2000","2010","2022"],pos(66,179,785,417),{max:1,format:"0%"});
      metric(s,"Habitantes em 1970","93,1 milhões","55,92% em área urbana",871,205,326,C.teal);
      metric(s,"Habitantes em 2022","203,1 milhões","87,41% em área urbana",871,366,326,C.blue);
      break;
    case 118:
      s=base(deck,"Até onde os paralelos ajudam a explicar","Quatro aproximações entre achados do catálogo e fontes externas",
        "As fontes externas contextualizam o período. As unidades e a cobertura diferem.",
        ["Trate como hipóteses para uma etapa nova. Seriam necessários dados anuais de escuta, origem de artistas ou anotação humana ampla para sustentar explicações."],
        [local,primary.spotify,primary.ibge,primary.ipea,primary.religiao]);
      table(s,["Na letra","Indicador externo","Pergunta para testar"],[
        ["Dança e festa","Piseiro no Spotify","A escuta acompanha o vocabulário?"],
        ["Água e paisagens","Urbanização no Censo","A origem do repertório mudou?"],
        ["Menções a violência","Homicídios no Atlas","Que formas de violência a letra retrata?"],
        ["Fé e louvor","Religião declarada no Censo","Que repertório religioso circula no DF?"]
      ],{y:196,widths:[279,340,502],dy:69});
      break;
    case 119:
      s=base(deck,"O que o estudo permite afirmar","Um panorama de 34.528 registros entre 1970 e 2026",
        "Resultados descritivos do catálogo. As fontes e os denominadores acompanham as figuras.",
        ["O contraste dança e paisagens foi checado no MusicBrainz e por texto distinto. O comportamento de fé muda com a fonte usada.",
         "A busca lexical encontra uma alta de sinalizações sexuais; evidência insuficiente para a evolução temática de criminalidade e violência."],
        [local]);
      split(s,[["Dança e paisagens","A participação de Dança e festa subiu. Água e paisagens recuou. As duas direções persistiram nos recortes alternativos."],
        ["Grupos e ruído","Os grupos resumem padrões de linguagem. A rodada com trechos mostra um atlas mais diverso e deixa mais letras no ruído.",C.blue],
        ["Temas sensíveis","A triagem encontra mais sinais sexuais. Para criminalidade e violência, a leitura disponível é inconclusiva sobre a evolução.",C.clay]]);
      break;
    case 120:
      s=base(deck,"O caminho para a apresentação em sala","Da base de letras aos resultados que o catálogo sustenta",
        "O atlas e as notas mantêm as curvas, exemplos, fontes e verificações para a versão de trabalho.",
        ["Uma fala curta pode se apoiar na abertura e no método, no mapa geral, nas curvas de dança/paisagem, na triagem e no fechamento.",
         "Números e rótulos podem ser verificados nas tabelas do projeto. Use a discussão externa para abrir perguntas."],
        [local,design]);
      split(s,[["Mostrar como foi feito","Apresentar a base, a rede E5 e o mapa. Mostrar onde ficam os temas reconhecidos e onde fica o ruído."],
        ["Contar a mudança","Comparar Dança e festa com Água e paisagens. Usar a lista de cinco altas e cinco quedas para ampliar a leitura.",C.blue],
        ["Voltar aos exemplos","Ouvir o que as letras contam. Interpretar o que passa pela triagem e fechar com o que ainda precisa de evidência.",C.clay]]);
      break;
    default: throw Error("Posição de fechamento desconhecida "+i);
  }
  return s;
}

export function makeClosing({presentation,input}) {
  const list=[];
  for(let i=input.first;i<=input.last;i++){
    if([98,99,100,102].includes(i))continue;
    list.push([i,fechamento(presentation,input.data,i).id]);
  }
  return {list,total:presentation.slides.items.length};
}
