// Keep the learning position separate from the page being consulted.
const activities = {read:'Лекция',lab:'Практикум',quiz:'Тест',task:'Задача'}
const narrow = matchMedia('(max-width:920px)')
const sectionFor = n=>Math.floor((n-1)/3)
const isStudy = path=>typeof path==='string'&&/^(?:intro\/[1-6]|c(?:[1-9]|1[0-2])\/(?:read|lab|quiz|task|studies)|project)$/.test(path)
const questionDone = (n,k)=>k==='studies'?studyCount(n)===2:k==='task'?taskDone(n):k==='quiz'?status(n)===3:state.items[n][k]
const activityName=k=>k==='studies'?'Исследования':activities[k]
const activeStudy = ()=>cur && (tab==='studies'||Object.hasOwn(activities,tab))?'c'+cur+'/'+tab:
  mode==='intro'?'intro/'+state.intro.last:mode==='project'?'project':''
function firstStep(n){
  const k=Object.keys(activities).find(k=>!questionDone(n,k))
  return k?'c'+n+'/'+k:''
}
function nextStudy(){
  const last=state.study
  if(last==='project'&&!state.project)return 'project'
  if(last.startsWith('intro/')&&introCount()<6)return 'intro/'+introResume()
  if(!last&&state.last===1&&pct()===0&&!fullCount()&&!state.items[1].note&&introCount()<6)
    return 'intro/'+introResume()
  const n=state.last
  if(last.startsWith('c')){
    const k=last.split('/')[1]
    if(!questionDone(n,k))return last
    const next=Object.keys(activities).slice(Object.keys(activities).indexOf(k)+1).find(a=>!questionDone(n,a))
    if(next)return 'c'+n+'/'+next
  }
  for(let offset=0;offset<C.length;offset++){
    const step=firstStep((n+offset-1)%C.length+1)
    if(step)return step
  }
  return 'project'
}
function studyLabel(path){
  if(path==='project')return 'Итоговый проект'
  if(path.startsWith('intro/'))return 'Введение · Урок '+path.slice(-1)
  const [chapter,k]=path.split('/')
  return 'Глава '+num(+chapter.slice(1))+' · '+activityName(k)
}
function studyLink(back=false){
  const to=back&&state.study?state.study:nextStudy()
  const started=state.study||state.intro.visited||pct()||state.last!==1||to!=='intro/1'
  const label=started?(back?'К занятию · ':'Продолжить · ')+studyLabel(to):'Начать с нуля'
  return `<a class="btn continue" href="#${to}">${label} ${I('arrow')}</a>`
}
function returnLink(){
  if(!state.study)return ''
  return `<a class="backStudy" href="#${state.study}">${I('back')}<span>К занятию · ${studyLabel(state.study)}</span></a>`
}

// Only the selected unit is expanded. Opening a unit never navigates away.
let openUnit=-1
function openSection(i){
  openUnit=openUnit===i?-1:i
  $$('.unitToggle').forEach((el,j)=>{
    el.setAttribute('aria-expanded',String(j===openUnit))
    $('#unit'+j).hidden=j!==openUnit
  })
  if(openUnit!==-1)$('#unit'+i).lastElementChild.scrollIntoView({block:'nearest'})
}
function setDrawer(show=false){
  const side=$('#side'),open=show&&narrow.matches
  document.body.classList.toggle('opened',open)
  document.body.classList.toggle('reading',!narrow.matches&&state.reading)
  side.inert=narrow.matches?!open:state.reading
  $('#layout').inert=$('#skip').inert=open
  if(open){
    side.setAttribute('role','dialog')
    side.setAttribute('aria-modal','true')
  }else{
    side.removeAttribute('role')
    side.removeAttribute('aria-modal')
  }
  $('#burger')?.setAttribute('aria-expanded',String(!side.inert))
}
function openNav(){
  if(!narrow.matches){toggleReading();return}
  if(cur)openUnit=sectionFor(cur)
  sidebar()
  setDrawer(true)
  $('#side .mobile').focus({preventScroll:true})
  $('#side [aria-current="page"]')?.scrollIntoView({block:'nearest'})
}
function closeNav(restore=true){
  const prior=document.body.classList.contains('opened')
  setDrawer()
  if(prior&&restore)$('#burger')?.focus({preventScroll:true})
}
function toggleReading(){
  if(narrow.matches)return
  state.reading=!state.reading;save();header();setDrawer()
  $('#burger').focus({preventScroll:true})
}
function navigationEvents(){
  narrow.addEventListener('change',()=>{
    const inSide=$('#side').contains(document.activeElement)
    header();setDrawer()
    if(inSide&&$('#side').inert)$('#burger').focus({preventScroll:true})
  })
  $('#side').addEventListener('click',event=>{
    const a=event.target.closest('a')
    if(a&&narrow.matches){
      closeNav(false)
      if(a.hash===location.hash)$('#content').focus({preventScroll:true})
    }
  })
  document.addEventListener('keydown',e=>{
    if(!document.body.classList.contains('opened'))return
    if(e.key==='Escape'){e.preventDefault();closeNav()}
    if(e.key!=='Tab')return
    const nodes=$$('#side a,#side button').filter(e=>e.getClientRects().length)
    const first=nodes[0],last=nodes.at(-1)
    if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
    else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
  })
}
function sidebar(){
  const top=$('#side nav')?.scrollTop||0
  const here=on=>on?' aria-current="page"':''
  const item=(h,k,t,selected=mode===h)=>`<a class="nav" href="#${h}"${here(selected)}>${I(k)}<span>${t}</span></a>`
  const introOn=mode==='intro'||(!cur&&mode!=='project'&&(state.study.startsWith('intro/')||(!state.study&&state.intro.visited&&!pct())))
  const value=introOn?Math.round(introCount()/6*100):pct()
  const foot=introOn?'Введение · '+introCount()+' из 6 уроков':'Шаги курса · '+stepCount()+' из 36'
  const units=titles.map((title,i)=>{
    const selected=cur&&sectionFor(cur)===i
    const chapters=C.slice(i*3,i*3+3).map(c=>{
      const n=c.id,complete=done(n)
      return `<a class="nav ch" href="#c${n}"${here(cur===n)}>
       <span class="num">${num(n)}</span><span>${names[n-1]}</span>${complete?' <span class="tick" aria-label="Основные шаги пройдены">'+I('check')+'</span>':''}</a>`
    }).join('')
    return `<div class="railUnit${selected?' currentGroup':''}">
      <button class="nav unitToggle" aria-expanded="${i===openUnit}" aria-controls="unit${i}" onclick="openSection(${i})">
        <span class="roman">${['I','II','III','IV'][i]}</span><span>${title}</span>${I('chev')}
      </button><div class="chapters" id="unit${i}" ${i===openUnit?'':'hidden'}>${chapters}</div>
    </div>`
  }).join('')
  $('#side').innerHTML=`<div class="brand">
    <a class="row brand" href="#home"><svg class="logo" aria-hidden="true" fill="none" viewBox="0 0 40 40"><path fill="currentColor" d="M1 6Q10 5 18 12V36Q11 29 1 30Z M39 6Q30 5 22 12V36Q29 29 39 30Z"/><path d="M6 23V13m5 12V15m5 13v-9M26 26l4-8 5-4" stroke="var(--side)" stroke-width="1.6"/></svg><span>Учебник<small>ИИ и анализ данных</small></span></a>
    <button aria-label="Закрыть меню" class="icon mobile" onclick="closeNav()">${I('close')}</button>
  </div>
  <nav aria-label="Навигация по курсу">
    ${item('home','home','Обзор курса')}
    <section aria-labelledby="programLabel"><h2 class="navHeading" id="programLabel">Программа</h2>
      ${item('intro/'+introResume(),'book','Введение в ИИ',mode==='intro')}
      ${units}
      ${item('project','flag','Итоговый проект')}
    </section>
    <section aria-labelledby="helpLabel"><h2 class="navHeading" id="helpLabel">Материалы</h2>
      ${item('chat','tools','Подготовка',mode==='setup'||mode==='chat')}
      ${item('books','library','Библиотека')}
    </section>
  </nav>
  <div class="sidefoot">
    <a href="#notes"${here(mode==='notes')}>
      <span class="row">${I('note')} Записи и прогресс ${I('chev')}</span>
      <span class="split"><span>${foot}</span><b>${value}%</b></span>
      <span class="progress"><i style="width:${value}%"></i></span>
    </a>
    <div id="perm">${saveable?'':'Временная сессия. Экспортируйте записи.'}</div>
  </div>`
  $('#side nav').scrollTop=top
}
const labels={home:'Обзор курса',intro:'Введение в ИИ',chat:'Подготовка',setup:'Подготовка',books:'Библиотека',notes:'Записи и прогресс',project:'Итоговый проект'}
function header(){
  const name=cur?'Глава '+num(cur):labels[mode]
  const menu=narrow.matches?'Меню':state.reading?'Показать меню':'Скрыть меню'
  const section=cur?`<span class="unitName">${titles[sectionFor(cur)]}</span>${I('chev')}`:''
  document.title=(cur?active.title+' · '+(activityName(tab)|| (tab==='refs'?'Литература':'Файлы')):mode==='chat'?'ChatGPT без API':name)+' · ИИ и анализ данных'
  $('#bar').innerHTML=`<div class="row crumb">
    <button class="icon" aria-label="${menu}" title="${menu}" id="burger" aria-controls="side" aria-expanded="${!narrow.matches&&!state.reading}" onclick="openNav()">${I(narrow.matches?'menu':'panel')}</button>
    <a href="#home">Учебник</a>${I('chev')}${section}<span>${name}</span></div>
    <div class="row icons"><button class="tool" aria-label="Поиск по курсу" onclick="search()">${I('search')}<span>Поиск по курсу</span> <kbd>/</kbd></button>${iconBtn('type','Размер текста лекций','size()')}${iconBtn(state.night?'sun':'moon','Сменить тему','theme()')}${iconBtn('print','Печать текущей вкладки','window.print()','print')}</div>`
}

// Preserve work in this tab when a reader consults another page. No drafts in exports.
const workDrafts=new Map(), readingPlaces=new Map()
function keepPlace(){
  const host=$('#content'),path=host.dataset.study
  if(!path)return
  const expanded=$$('main details').map((el,i)=>el.open?i:-1).filter(i=>i>=0)
  readingPlaces.set(path,{y:window.scrollY,expanded})
  if(path==='c4/read')workDrafts.set(path,{fit:[$('#fitSteps').value,$('#fitRate').value,$('#fitCut').value]})
  if(!path.endsWith('/lab'))return
  if(path==='c10/lab'){
    workDrafts.set(path,{agent:{
      question:$('#agentCase').value,tool:$('#agentTool').value,key:$('#agentKey').value,
      steps:$$('#agentTrace li').map(el=>el.dataset.tool),feedback:$('#result').textContent
    }})
    return
  }
  const controls=$$('.work input,.work textarea').map(el=>[el.id,el.type==='checkbox'?el.checked:el.value])
  workDrafts.set(path,{controls,checked:!!$('#result').textContent})
}
function restorePlace(path,comingBack){
  $('#content').dataset.study=path
  const saved=readingPlaces.get(path),draft=workDrafts.get(path)
  if(draft?.fit){
    ;[$('#fitSteps').value,$('#fitRate').value,$('#fitCut').value]=draft.fit
    showFit()
  }else if(draft?.controls){
    for(const [id,value] of draft.controls){
      const control=document.getElementById(id)
      if(!control)continue
      if(typeof value==='boolean')control.checked=value
      else control.value=value
    }
    if(draft.checked)calculate(cur)
  }
  if(comingBack&&saved){
    const panels=$$('main details')
    saved.expanded.forEach(i=>{if(panels[i])panels[i].open=true})
    window.scrollTo(0,saved.y)
  }else window.scrollTo(0,0)
}
