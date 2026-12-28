// Use whole words and prefer longer phrases, e.g. «матрица ошибок» before «матрица».
const termIndex=new Map()
data.gloss.forEach(([,title],i)=>{
  data.aliases[title].forEach(a=>termIndex.set(a.toLowerCase(),i))
})
const termPattern=new RegExp(String.raw`(?<![\p{L}\p{N}_])(?:`+
  [...termIndex.keys()].sort((a,b)=>b.length-a.length).map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+
  String.raw`)(?![\p{L}\p{N}_])`,'giu')
function termPanel(short=false){
  return `<div class="termHelp"><span>${short?'':'<a href="#intro/1">Введение в ИИ с нуля</a> · '}<span class="termHint">Нажмите на слово с пунктирным подчёркиванием, чтобы открыть пояснение.</span></span><label class="step"><input type="checkbox" ${state.tips?'checked':''} onchange="toggleTerms(this.checked)">Подсказки</label></div>`
}
function toggleTerms(on){
  state.tips=on;save()
  if(on)annotateTerms()
  else{
    $$('.termWord').forEach(b=>b.replaceWith(document.createTextNode(b.textContent)))
    $('#content').normalize()
  }
  $$('.termHint').forEach(el=>el.hidden=!on)
}
function showTerm(i){
  const [chapter,title,description]=data.gloss[i]
  let unit=0
  if(/обучение|интеллект|нейронная|параметры модели|инференс/i.test(title))unit=1
  if(/вектор|скалярное/i.test(title)&&chapter==='01')unit=2
  if(['Умножение матриц','Матрица'].includes(title))unit=3
  if(/токен|эмбеддинг/i.test(title))unit=4
  if(/внимание|трансформер|причинная маска|архитектура модели|взвешенная сумма/i.test(title))unit=5
  if(/авторегресс|языковая модель|логит|softmax|^вероятность$/i.test(title))unit=6
  const destination=unit?'intro/'+unit:'c'+Number(chapter)
  const linkLabel=unit?'Введение · '+data.intro[unit-1].title:'Перейти к главе '+Number(chapter)
  const same=unit?mode==='intro'&&state.intro.last===unit:cur===Number(chapter)
  pop(title,`<div class="dictionaryCard"><div class="prose"><p>${esc(description)}</p></div>
    ${same?'':`<p><a href="#${destination}" onclick="$('#modal').close()">${esc(linkLabel)} →</a></p>`}
    <button class="btn alt" onclick="$('#modal').close()">Вернуться к тексту</button></div>`)
}
function annotateTerms(){
  $$('.termHint').forEach(el=>el.hidden=!state.tips)
  if(!state.tips)return
  const targets=mode==='intro'?['.learnText']:cur&&tab==='read'?['main article.prose','main article.prose + details .prose']:
    cur&&tab==='lab'?['main article.prose','main details .prose']:mode==='chat'?['main article.prose']:[]
  for(const scope of targets){
    const used=new Set()
    for(const root of $$(scope)){
      const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT)
      const nodes=[]
      for(let node=walker.nextNode();node;node=walker.nextNode()){
        if(!node.parentElement.closest('a,button,pre,code,h1,h2,h3,h4,label,textarea,summary,kbd,.ref'))nodes.push(node)
      }
      for(const node of nodes){
        const source=node.nodeValue,frag=document.createDocumentFragment()
        let offset=0
        for(const m of source.matchAll(termPattern)){
          const id=termIndex.get(m[0].toLowerCase())
          if(id===undefined||used.has(id))continue
          const title=data.gloss[id][1]
          if((cur===6&&title==='Температура')||(cur===7&&title==='Внимание')||([4,7,9].includes(cur)&&title==='Покрытие'))continue
          used.add(id)
          frag.append(source.slice(offset,m.index))
          const button=document.createElement('button')
          button.type='button';button.className='termWord'
          button.setAttribute('aria-haspopup','dialog')
          button.title='Пояснение · '+title
          button.dataset.term=title
          button.textContent=m[0]
          button.addEventListener('click',()=>showTerm(id))
          frag.append(button);offset=m.index+m[0].length
        }
        if(offset){frag.append(source.slice(offset));node.replaceWith(frag)}
      }
    }
  }
}
function chat(){
  return `<div class="read"><div class="kicker">Маршрут без платного API</div>
  <div class="ctas">${download()}<a class="btn" href="#intro/1">Введение в ИИ ${I('arrow')}</a></div>
  ${termPanel(true)}<article class="prose chatText">${data.md['CHAT.md']}</article>
  <div class="end"><a href="#setup">Подготовка</a><a href="#c1" class="btn">К главе 1 ${I('arrow')}</a></div></div>`
}
function chatHelp(n){
  return `<details class="chatHelp"><summary>Через ChatGPT без платного API</summary><div class="prose">${data.chatSteps[n-1]}<p class="small"><a href="#chat">Все 12 глав и итоговый проект →</a></p></div></details>`
}
