const C = {bg:"#F6F5F0",ink:"#193047",muted:"#4B5B69",blue:"#2D4BBC",green:"#087976",clay:"#AF502D",gray:"#AAB8BD",grid:"#D9DFE0"};
const frame = (left,top,width,height) => ({left,top,width,height});
const invis = {style:"solid",fill:"none",width:0};
const grid = {style:"solid",fill:C.grid,width:1};
const cat = ["1970–79","1980–89","1990–99","2000–09","2010–19","2020–26"];
const FONT = "Arial";
const axis = {typeface:FONT,fontSize:"12pt",color:C.muted};

function textBox(slide,name,text,x,y,w,h,size,options={}) {
  const s=slide.shapes.add({name,geometry:"textbox",position:frame(x,y,w,h),fill:"none",line:invis});
  s.text=text;
  s.text.style={typeface:FONT,fontSize:`${size}pt`,color:options.color??C.ink,bold:options.bold??false,italic:options.italic??false,insets:0,verticalAlignment:"top",alignment:options.align??"left"};
  return s;
}

function body(deck,title,sub,footer) {
  const slide=deck.slides.add({width:1280,height:720});
  slide.background.fill=C.bg;
  textBox(slide,"Title",title,66,52,1148,61,32,{bold:true});
  textBox(slide,"Subtitle",sub,68,115,1140,46,16,{color:C.muted});
  textBox(slide,"Rodapé",footer,68,673,1140,34,10,{color:C.muted,italic:true});
  return slide;
}

function notas(slide,cues,sources) {
  slide.speakerNotes.text=[
    {runs:[{run:"Notas",style:{bold:true}}]},
    ...cues.map(c=>({bulletCharacter:"•",runs:[c]})),
    {runs:[]},{runs:[]},
    {runs:[{run:"Fontes",style:{bold:true}}]},
    ...sources.map(c=>({bulletCharacter:"•",runs:[c]})),
  ];
}

function tituloApoio(slide,t,x,y,w) {
  textBox(slide,"Panel heading",t,x,y,w,38,19,{bold:true});
}

function frase(slide,n,t,x,y,w,h) {
  textBox(slide,n,t,x,y,w,h,17,{color:C.muted});
}

function line(slide,series,max,pos) {
  return slide.charts.add("line",{
    position:pos,categories:cat,hasLegend:true,legend:{position:"top",overlay:false,textStyle:axis},
    series:series.map(([name,values,color,symbol])=>({name,values,valuesFormatCode:"0.00%",line:{style:"solid",fill:color,width:3},marker:{symbol,size:6,fill:color}})),
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{textStyle:axis,line:grid},
    yAxis:{textStyle:axis,numberFormatCode:"0%",min:0,max,majorUnit:.01,majorGridlines:grid,line:invis},
  });
}

function mapa(slide,groups,foco) {
  const serie=(name,points,color,symbol,size)=>({name,xValues:points.map(p=>p[0]),values:points.map(p=>p[1]),marker:{symbol,size,fill:color},line:invis});
  return slide.charts.add("scatter",{
    position:frame(64,176,732,455),series:[
      serie("Outras letras",groups.outros.concat(groups[foco === "amplo" ? "paz" : "amplo"]),C.gray,"circle",3),
      serie("Ruído",groups.ruido,"#7D8D98","x",4),
      serie("Em destaque",groups[foco],C.blue,"circle",5),
    ],scatterOptions:{style:"marker"},hasLegend:true,legend:{position:"top",overlay:false,textStyle:axis},
    chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{title:{text:"UMAP 1",textStyle:axis},textStyle:axis,majorGridlines:grid},
    yAxis:{title:{text:"UMAP 2",textStyle:axis},textStyle:axis,majorGridlines:grid},
  });
}

export async function blocoUm({presentation,input}) {
  let s=body(presentation,"Dança e festa ganhou participação no ensaio","O grupo de água e paisagens recuou entre 1970–1979 e 2020–2026",
             "Ensaio com trechos limpos. A base tem 34.528 registros e o ensaio deixou 78,91% no ruído.");
  line(s,[["Dança e festa",input.danca,C.green,"circle"],["Água e paisagens",input.agua,C.blue,"square"]],.05,frame(58,190,752,415));
  tituloApoio(s,"Dança e festa",855,205,350);
  textBox(s,"Pontas da dança","0,99% a 3,90%",855,251,350,61,29,{bold:true,color:C.green});
  frase(s,"Exemplo de dança","Vai Ter Piseiro, de Deavele Santos",855,318,340,66);
  tituloApoio(s,"Água e paisagens",855,417,350);
  textBox(s,"Pontas da paisagem","3,98% a 0,92%",855,462,350,61,29,{bold:true,color:C.blue});
  frase(s,"Exemplo de paisagens","Memória das Águas, na voz de Maria Bethânia",855,527,355,75);
  notas(s,["O denominador de cada ponto inclui o ruído. Os anos de 2020 a 2026 formam uma faixa de sete anos.","As direções também aparecem no MusicBrainz. Na faixa final, dança e festa fica em 2,54% e água e paisagens em 1,72%.","O GIF avulso acompanha os seis períodos e pode abrir a fala sobre as curvas."],["LRCLIB, MusicBrainz e Kaggle. Ensaio UMAP Loreane, por_decada.csv e por_decada_fonte.csv, tópicos 4 e 5."]);

  s=body(presentation,"Cinco grupos sobem e cinco recuam","Variação entre as duas pontas do recorte, em pontos percentuais",
         "Ensaio com trechos limpos. As variações são descritivas e os rótulos vêm da leitura de exemplos.");
  const ranks=input.ranks;
  s.charts.add("bar",{
    position:frame(65,172,1137,470),categories:ranks.map(r=>r[0]),hasLegend:false,
    series:[{name:"Variação (p.p.)",values:ranks.map(r=>r[1]),valuesFormatCode:"+0.00;-0.00;0.00",points:ranks.map((r,idx)=>({idx,fill:r[1]>=0?C.green:C.clay}))}],
    barOptions:{direction:"bar",grouping:"clustered",gapWidth:63},chartFill:C.bg,chartLine:invis,plotAreaFill:C.bg,plotAreaLine:invis,
    xAxis:{min:-3.6,max:3.6,majorUnit:1,majorGridlines:grid,textStyle:axis},
    yAxis:{tickLabelPosition:"low",textStyle:{...axis,fontSize:"13pt"},line:invis},
    dataLabels:{showValue:true,position:"outEnd",numberFormatCode:"+0.00;-0.00;0.00",numberFormatSourceLinked:false,textStyle:{...axis,bold:true}},
  });
  notas(s,["Ler diferenças em pontos percentuais. O gráfico não compara o tamanho dos temas nem estima a mudança no conjunto da música nacional.","O Samba de Roda é reconhecido pelo Iphan como patrimônio cultural. Essa referência contextualiza o assunto, medido aqui apenas pela participação no catálogo estudado."],["Ensaio UMAP Loreane, por_decada.csv, diferença 2020–26 menos 1970–79.","Iphan, Samba de Roda do Estado da Bahia. https://bcr.iphan.gov.br/bens-culturais/samba-de-roda-do-reconcavo-baiano/"]);
  return {total:presentation.slides.items.length};
}

export async function blocoDois({presentation,input}) {
  let s=body(presentation,"Por que o grupo afetivo é amplo?","O grupo reúne 19.527 registros e mistura histórias com assuntos diferentes",
             "Análise integral revisada. Cada ponto do mapa mostra uma letra distinta da amostra em duas coordenadas UMAP.");
  mapa(s,input.mapa,"amplo");
  tituloApoio(s,"Sozinho",841,225,350);
  frase(s,"Sozinho","Na voz de Caetano Veloso. Dúvida e solidão num relacionamento.",841,271,345,83);
  tituloApoio(s,"Construção",841,386,350);
  frase(s,"Construção","De Chico Buarque. Uma narrativa sobre trabalho e morte na cidade.",841,432,345,90);
  frase(s,"Leitura do grupo","O grupo cresce de 47,74% para 64,00% no catálogo.",841,550,360,70);
  notas(s,["As duas gravações estão no grupo amplo do ajuste integral. Use o contraste entre as histórias para explicar o limite de interpretar o grupo como um indicador de amor.","O mapa é uma projeção feita para leitura, com amostra por grupo. A proporção de pontos na tela depende dessa amostra."],["Atribuições da análise integral revisada, grupo 0. Mapa E5/UMAP calculado com as letras integrais selecionadas.","Discografia oficial de Chico Buarque, Construção. https://www.chicobuarque.com.br/obra/album/12","Ecad, Sozinho na gravação de Caetano Veloso. https://www4.ecad.org.br/noticias/ecad-presenteia-participantes-da-promocao-cd-de-ouro/"]);

  s=body(presentation,"Paz e relações mistura dois repertórios","Os 97 registros incluem canções sobre paz coletiva e sobre vínculos afetivos",
         "Análise integral revisada. O mapa usa a mesma projeção da página anterior, com novo destaque.");
  mapa(s,input.mapa,"paz");
  tituloApoio(s,"A Paz",841,225,350);
  frase(s,"A Paz","Roupa Nova. Versão de Heal the World, com apelo à paz coletiva.",841,271,345,83);
  tituloApoio(s,"Faltando um Pedaço",841,386,376);
  frase(s,"Faltando um Pedaço","Djavan. A letra fala de amor e da dor ligada à relação.",841,432,345,90);
  frase(s,"Leitura do grupo","O recorte tem 9 registros nas duas pontas. A proporção cai de 0,29% para 0,20%.",841,550,368,103);
  notas(s,["O título A Paz também existe na obra de Gilberto Gil, com outra composição. A gravação do Gil está no ruído da rodada integral. Cite a do Roupa Nova como exemplo do grupo.","Versões da mesma obra podem ficar próximas. Cheque os exemplos antes de interpretar a curva como um assunto único."],["Atribuições da análise integral revisada, grupo 4, por_decada.csv.","Djavan, Seduzir. https://djavan.com.br/en/discography/seduzir/","A Paz (Heal the World), gravação com Roupa Nova. https://www.youtube.com/watch?v=Ft3VDIoEa80"]);
  return {total:presentation.slides.items.length};
}

export async function blocoTres({presentation,input}) {
  let s=body(presentation,"A busca encontrou mais referências sexuais","A triagem conta expressões das letras. A leitura de 60 casos mostrou diferenças de sentido",
             "Triagem lexical nos 34.528 registros. As categorias podem se sobrepor. A revisão cobre sinalizados das duas pontas.");
  line(s,[["Conteúdo sexual",input.triagem.sexo,C.green,"circle"],["Criminalidade",input.triagem.crime,C.blue,"square"],["Violência",input.triagem.violencia,C.clay,"diamond"]],.035,frame(58,185,754,422));
  tituloApoio(s,"Conteúdo sexual",846,210,355);
  frase(s,"Expressões sexuais","As ocorrências passam de 0,57% para 2,94%. No MusicBrainz, a última faixa tem 1,49%.",846,259,363,126);
  tituloApoio(s,"Violência e criminalidade",846,411,366);
  frase(s,"Limite da triagem","A busca deixou passar a agressão descrita em Mulheres de Atenas e marcou metáforas de assalto.",846,461,367,150);
  notas(s,["Na leitura dos sinalizados, conteúdo sexual deu 5 de 15 identificáveis nos anos 1970 e 15 de 15 na faixa final. Períodos têm amostras pequenas e podem incluir versões.","Metáforas e gírias mudam por época. A leitura dos sinalizados avalia o contexto desse conjunto e não mede a sensibilidade nos textos que o filtro deixou de sinalizar.","As curvas de criminalidade e violência não sustentam uma generalização sobre os assuntos."],["Triagem lexical por década e leitura de 60 sinalizados, em resultados_topicos/exploracao_visual.","Chico Buarque e Augusto Boal, Mulheres de Atenas. https://www.chicobuarque.com.br/obra/cancao/155"]);

  s=body(presentation,"Os pontos ajudam a conferir cada grupo","O destaque muda por assunto e as outras letras dão contexto ao mapa",
         "Projeções por amostragem. A análise integral e o ensaio com trechos usam mapas distintos.");
  s.images.add({path:input.gif,contentType:"image/gif",fit:"contain",alt:"GIF com os mapas de tópicos e ruído, em sequência",position:frame(66,163,808,474)});
  tituloApoio(s,"O que olhar",913,226,296);
  frase(s,"Foco","Compare uma região concentrada, como a de um repertório comum, com um grupo que aparece espalhado pelo mapa.",913,283,295,176);
  notas(s,["Mostre a alternância entre grupos no GIF. O mapa pode aproximar textos por tema, estilo de transcrição ou repetição de versos.","Os mapas individuais e o GIF também estão disponíveis fora da apresentação."],["Projeções UMAP em 2D a partir dos vetores E5. Mapas estratificados por grupo, arquivo mapas_dos_topicos.gif."]);
  return {total:presentation.slides.items.length};
}
