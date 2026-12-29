// Use whole words and prefer longer phrases, e.g. «матрица ошибок» before «матрица».
const termIndex=new Map()
data.gloss.forEach(([,title],i)=>{
  data.aliases[title].forEach(a=>termIndex.set(a.toLowerCase(),i))
})
const termPattern=new RegExp(String.raw`(?<![\p{L}\p{N}_])(?:`+
  [...termIndex.keys()].sort((a,b)=>b.length-a.length).map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+
  String.raw`)(?![\p{L}\p{N}_])`,'giu')
// The abbreviation list stays reachable even when inline hints are disabled.
const shortEntries=data.gloss.flatMap(([chapter,title,description],id)=>{
  const entry=data.abbreviations[title]
  return entry?[{id,chapter,title,description,code:entry[0],full:entry[1]}]:[]
})
function headingWithTerms(label){
  return `<div class="headingTools"><div class="kicker">${label}</div><button type="button" class="shortHelp" aria-haspopup="dialog" onclick="openShortcuts()">${I('book')} Сокращения</button></div>`
}
function openShortcuts(){
  // Inspect study text only. Never include a student's notebooks or quiz answers.
  const text=cur?plain([active.title,active.case,active.bridge,active.synthesis,JSON.stringify(active.studies),active.intro,active.theory,active.seminar,active.lab,
    active.prompt,active.hint,active.answer,active.transfer,JSON.stringify(active.quiz),
    JSON.stringify(active.problem),data.chatSteps[cur-1],...active.refs.map(r=>r.note)].join(' ')):
    $$('main .learnText,main .guide article,main article.prose,main .c-head').map(e=>e.textContent).join(' ')
  const here=new Set()
  for(const [word] of text.matchAll(termPattern)){
    const id=termIndex.get(word.toLowerCase())
    if(id!==undefined && (word.toLowerCase()!=='по'||word==='ПО'))here.add(id)
  }
  const order=[...here]
  const local=e=>here.has(e.id)
  const group=(title,list)=>list.length?`<section><h4 class="kicker">${title}</h4>${list.map(e=>
    `<div class="shortEntry" data-id="${e.id}"><h4>${esc(e.code)} <span>${esc(e.full)}</span></h4>
    <p>${esc(e.description.slice(e.full.length+2))}</p></div>`).join('')}</section>`:''
  const first=mode==='books'?[]:shortEntries.filter(local).sort((a,b)=>order.indexOf(a.id)-order.indexOf(b.id))
  const rest=shortEntries.filter(e=>!first.includes(e)).sort((a,b)=>a.code.localeCompare(b.code,'ru'))
  pop('Сокращения и обозначения',`<input class="search" id="shortQuery" type="search" autocomplete="off" placeholder="Например, FP или роль" aria-label="Поиск по сокращениям и объяснениям">
    <div id="shortItems" tabindex="0" role="region" aria-label="Объяснения">${group(cur?'Глава '+num(cur):'В этом разделе',first)}${group(first.length?'Другие обозначения':'По всему курсу',rest)}</div>
    <p id="noShort" role="status" hidden>Ничего не найдено. Попробуйте часть слова.</p>`)
  $('#shortQuery').addEventListener('keydown',e=>{
    if(e.key==='Escape'){e.preventDefault();$('#modal').close()}
  })
  $('#shortQuery').addEventListener('input',e=>{
    const token=e.target.value.trim().toLowerCase().replace(/ё/g,'е')
    const match=shortEntries.find(entry=>entry.id===termIndex.get(token))?.id
    $$('#shortItems .shortEntry').forEach(el=>{
      const id=+el.dataset.id
      el.hidden=match!==undefined?match!==id:!el.textContent.toLowerCase().replace(/ё/g,'е').includes(token)
    })
    $$('#shortItems section').forEach(el=>el.hidden=!el.querySelector('.shortEntry:not([hidden])'))
    $('#shortItems').scrollTop=0
    $('#noShort').hidden=!!$('#shortItems section:not([hidden])')
  })
}
function termPanel(short=false){
  return `<div class="termHelp"><span>${short?'':'<a href="#intro/1">Введение в ИИ с нуля</a> · '}<span class="termHint">Нажмите на термин с пунктиром, чтобы увидеть пояснение.</span></span><label class="step"><input type="checkbox" ${state.tips?'checked':''} onchange="toggleTerms(this.checked)">Подсказки</label></div>`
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
  const expansion=data.abbreviations[title]?.[1]
  const meaning=expansion?`<p class="fullName">${esc(expansion)}</p><p>${esc(description.slice(expansion.length+2))}</p>`:`<p>${esc(description)}</p>`
  pop(title,`<div class="dictionaryCard"><div class="prose">${meaning}</div>
    ${same?'':`<p><a href="#${destination}" onclick="$('#modal').close()">${esc(linkLabel)} →</a></p>`}
    <button class="btn alt" onclick="$('#modal').close()">Вернуться к тексту</button></div>`)
}
function annotateTerms(scopes){
  $$('.termHint').forEach(el=>el.hidden=!state.tips)
  if(!state.tips)return
  const targets=scopes??(
    mode==='intro'?['.learnText','#introCheck .test']:
    cur&&tab==='read'?['main article.prose','.summaryProse','main article.prose + details .prose']:
    cur&&tab==='studies'?['.studyBlock > .prose','.studyJournal details[id] .prose']:
    cur&&tab==='lab'?['main article.prose','main details .prose:not(.prose .prose)','main .tint .prose']:
    cur&&tab==='task'?['.exercise > .prose','#analysis .prose']:
    cur&&tab==='quiz'?['#quiz .test']:
    mode==='chat'?['main article .prose:not(.prose .prose)','main .guideRag']:
    mode==='setup'||mode==='project'?['main article.prose','main details > .prose:not(.prose .prose)']:[])
  for(const scope of targets){
    for(const root of $$(scope)){
      const used=new Set()
      const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT)
      const nodes=[]
      for(let node=walker.nextNode();node;node=walker.nextNode()){
        if(!node.parentElement.closest('a,button,pre,code,h1,h2,h3:not(.test h3),h4,label,textarea,summary,kbd,.ref,.prooftext,select,script,svg'))nodes.push(node)
      }
      for(const node of nodes){
        const source=node.nodeValue,frag=document.createDocumentFragment()
        let offset=0
        for(const m of source.matchAll(termPattern)){
          const id=termIndex.get(m[0].toLowerCase())
          if(id===undefined||used.has(id)||m[0].toLowerCase()==='по'&&m[0]!=='ПО')continue
          const title=data.gloss[id][1]
          if(root.matches('.test')&&!data.abbreviations[title])continue
          if((cur===7&&title==='Внимание')||([4,7,9].includes(cur)&&title==='Покрытие'))continue
          used.add(id)
          frag.append(source.slice(offset,m.index))
          const button=document.createElement('button')
          button.type='button';button.className='termWord'
          button.setAttribute('aria-haspopup','dialog')
          button.title=data.abbreviations[title]?.join(' · ')||'Пояснение · '+title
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
function chatHelp(n){
  return `<details class="chatHelp"><summary>Через ChatGPT без платного API</summary><div class="prose">${data.chatSteps[n-1]}<p class="small"><a href="#chat/${n}">Инструкции ко всем главам и проекту →</a></p></div></details>`
}
