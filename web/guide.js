// The standalone Markdown files remain available in the offline kit.
function guideHeader(){
  const pages=[['chat','ChatGPT без API'],['setup','Python и файлы'],['setup/plan','Программа']]
  const path=mode==='chat'?'chat':tab==='plan'?'setup/plan':'setup'
  return `<div class="c-head guideHead">${headingWithTerms('Материалы')}<h1>Подготовка к курсу</h1></div>
    <nav class="tabs guideTabs" aria-label="Подготовка к курсу">${pages.map(([h,label])=>
    `<a href="#${h}" ${path===h?'class="active" aria-current="page"':''}>${label}</a>`).join('')}</nav>`
}
function guideTopic(label,body,expanded=false){
  return `<details class="guideTopic" ${expanded?'open':''}><summary>${label}${I('chev')}</summary><div class="prose">${body}</div></details>`
}
function guideChapters(n){
  const closing=n===13
  const body=closing?chatParts.project:data.chatSteps[n-1]
  return `<div class="guideChoice"><label for="guideChapter">Задание</label>
    <select id="guideChapter" onchange="pickChapter(+this.value)">
      ${[...names,'Итоговый проект'].map((name,i)=>`<option value="${i+1}" ${i+1===n?'selected':''}>${i<12?num(i+1)+' · ':''}${name}</option>`).join('')}
    </select></div>
    <div id="guideBody" class="prose">${body}</div>
    <a class="btn alt" id="guideLab" href="#${closing?'project':'c'+n+'/lab'}">${closing?'Открыть проект':'Открыть практикум '+num(n)} ${I('arrow')}</a>`
}
function pickChapter(n){
  const box=$('#chapterGuide .choice')
  box.innerHTML=guideChapters(n)
  decorate(box)
  annotateTerms(['#guideBody'])
  $('#guideChapter').focus({preventScroll:true})
}
const chatSections=data.md['CHAT.md'].split(/<h2>[^<]+<\/h2>/)
const chatParts={intro:chatSections[0].replace(/^<h1>.*?<\/h1>/,''),windows:chatSections[1],
  method:chatSections[2],list:chatSections[3].split('<h3>')[0],project:chatSections[4],local:chatSections[5]}
function chat(){
  const focus=/^(?:[1-9]|1[0-3])$/.test(tab)
  const n=focus?Number(tab):state.study==='project'?13:state.last
  return `<div class="read guide">${guideHeader()}
    <p class="lead">Для введения хватит браузера. Все главы и проект можно пройти с ChatGPT и Python без платного программного интерфейса (API).</p>
    <div class="ctas">${studyLink(true)}${download()}</div>
    <article class="chatText">
      <h2>Как работать с чатом</h2>
      <ol class="guideSteps">
        <li><b>Откройте практикум.</b> Прочитайте задание и запишите свой прогноз.</li>
        <li><b>Скопируйте запрос в ChatGPT.</b> Передавайте только учебные данные. Текст, который вы вставите в чат, покинет компьютер.</li>
        <li><b>Проверьте ответ.</b> Сопоставьте его с документами, расчётом или результатом программы. Сохраните вывод в рабочей записи.</li>
      </ol>
      <aside class="guideRag"><b>Нужна ли Ollama для RAG?</b>
        RAG (Retrieval-Augmented Generation) — это ответ с опорой на найденные источники. Узнайте, почему в QUIK видны котировки, но нельзя подать заявку. Учебник найдёт описание роли прямо в браузере. Для ответа можно скопировать найденные абзацы в ChatGPT. Для полностью локального ответа в главе 9 используем Ollama и модель Qwen.
        <div class="line"><button onclick="tryRetrieval()">Попробовать без установки</button>
        <button onclick="revealGuide('ollamaHelp')">Сравнить режимы ↓</button></div></aside>
      <h2>Пошаговые инструкции</h2>
      <div class="guideList">
        ${guideTopic('Первый запуск на Windows',chatParts.windows)}
        ${guideTopic('Пример запроса и проверки ответа',chatParts.method)}
        <details id="chapterGuide" class="guideTopic" ${focus?'open':''}>
          <summary>Практикумы и итоговый проект${I('chev')}</summary>
          <div class="prose">${chatParts.list}</div><div class="choice">${guideChapters(n)}</div>
        </details>
        <div id="ollamaHelp">${guideTopic('Локальный RAG и установка Ollama',chatParts.local+'<button class="btn alt" onclick="viewFile(filekeys.indexOf(\'rag/README.md\'))">Инструкция по установке</button>')}</div>
        ${guideTopic('Подписка, API и передача данных',chatParts.intro)}
      </div>
    </article>
    ${termPanel(true)}
    <div class="end"><a href="#setup">Python и файлы</a>${studyLink(true)}</div>
  </div>`
}
function tryRetrieval(){
  pop('Проверка прав в QUIK',
    '<p class="small">Выберите вопрос или введите свой. Поиск работает здесь по вымышленным документам на 20 мая 2026 года. Скопируйте вопрос с найденными абзацами в ChatGPT. В ответе сверьте каждый факт с указанным документом.</p>'+widget(9))
  $('#modal #query').value=cases.find(x=>x.id==='A1').q
  $('#modal #s1').value='1'
  $('#modal .work h3').textContent='Выберите вопрос'
  $('#modal .work p').textContent='Ползунок задаёт, сколько абзацев попадёт в запрос. Начните с одного.'
  const examples=['Смена роли','Ошибка E-17','Заявка Z-42','Синонимы','Срок устранения']
  $$('#modal .work .tools button').forEach((el,i)=>el.textContent=examples[i])
  $('#modal .work > .copy').textContent='Скопировать запрос для ChatGPT'
  wire(9)
}
function revealGuide(id){
  const panel=$('#'+id+' details')
  panel.open=true;panel.querySelector('summary').focus({preventScroll:true});panel.scrollIntoView({block:'start'})
}
function setup(){
  const plan=tab==='plan'
  const freshDoc=key=>data.md[key].replace(/^<h1>.*?<\/h1>/,'')
  return `<div class="read guide">${guideHeader()}
    ${plan?'':`<p class="lead">Скачайте практикум, если у вас только HTML. В полном архиве курса файлы для Python уже есть.</p>
      <div class="ctas">${download()}${returnLink()}</div>`}
    <article class="prose">${freshDoc(plan?'SYLLABUS.md':'README.md')}</article>
    ${details("Практика на ПК · личный кабинет, база и биржа",freshDoc('CONNECTIONS.md'))}
    ${details("Что изменилось в редакции 1.7",data.md['REVIEW.md'])}
    <div class="panel"><h3>Справка по разделам</h3>${showfiles(["ABBREVIATIONS.md","CONNECTIONS.md","CHAT.md","SYLLABUS.md","REVIEW.md",...libs.map(k=>k+"/README.md"),"agents/FIELD_NOTES.md","project/PROTOCOL.md"])}</div>
    <div class="end"><a href="#chat">ChatGPT без API</a>${studyLink(true)}</div></div>`
}
