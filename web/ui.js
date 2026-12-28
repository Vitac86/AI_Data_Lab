'use strict';
const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)], data=JSON.parse($('#payload').textContent), C=data.ch, num=n=>String(n).padStart(2,'0');
const titles=['Языковые модели','Анализ данных','Локальный RAG','Агенты и проверка'];
const names=['Как работает модель','Эксперимент с промптами','API и структура JSON','Состав выборки','SQL и объединение таблиц','Мосбиржа и временные ряды','Поиск по документам','Векторы и гибридный поиск','Локальный RAG','Инструменты агента','Работа нескольких агентов','Оценка и надёжность'];
const libs=['basics','data_labs','rag','agents'], ico={
book:'M12 6C8 3 6 3 2 4v15c4-1 6-1 10 2 4-3 6-3 10-2V4c-4-1-6-1-10 2v15',
home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
arrow:'M3 12h17m-6-6 6 6-6 6',chev:'M9 5l7 7-7 7',close:'M5 5l14 14M19 5 5 19',menu:'M3 6h18M3 12h18M3 18h18',
folder:'M3 6V4h7l3 3h8v13H3z M3 10h18',file:'M5 2h10l4 4v16H5z M14 2v6h5 M9 13h6 M9 17h4',
library:'M4 3v18 M8 3v18 M12 5v16 M16 4l5 16',tools:'M4 4h16v16H4z M8 9l3 3-3 3m5 0h3',
note:'M17 11v9H4V5h9 M19 2l3 3-10 10-4 1 1-4z',
flag:'M5 22V3M5 4c5-5 8 4 15 0v10c-7 4-10-5-15 0',
print:'M6 9V3h12v6M6 17H2V9h20v8h-4M6 14h12v7H6z',
search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0M16 16l6 6',
sun:'M17 12a5 5 0 1 0-10 0 5 5 0 1 0 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
moon:'M20 14A9 9 0 0 1 10 3a9 9 0 1 0 10 11z',
clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
science:'M9 3h6m-5 0v7L3 20q0 1 2 1h14q2 0 2-1l-7-10V3M7 15h10',
bars:'M4 3v17h17M8 16v-4m5 4V6m5 10V9',
layers:'M12 2 2 7l10 5 10-5z M2 12l10 5 10-5M2 17l10 5 10-5',
nodes:'M3 3h6v6H3z M15 3h6v6h-6z M9 16h6v6H9z M6 9v3h12V9M12 12v4',
check:'M4 12l5 5L20 6',copy:'M8 8h13v13H8zM15 5V3H3v12h2',
out:'M6 18 19 5M7 5h12v12',type:'M2 19 8 4l6 15M4 14h8m3-2h6m-3 0v7',
upload:'M12 16V3L7 8M12 3l5 5M4 16v5h16v-5',back:'M20 12H4m6-6-6 6 6 6'};
const I=n=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ico[n]}"/></svg>`;
const esc=t=>String(t??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const key='ai-data-lab:2026:v1',iconBtn=(i,t,js,id='')=>`<button ${id?'id="'+id+'"':''} class="icon" title="${t}" aria-label="${t}" onclick="${js}">${I(i)}</button>`;
let state,saveable=true,tt,cur=0,mode='home',tab='',active,stored='';
function fresh(){return {format:1,intro:newIntroProgress(),tips:true,tasks:C.map(blankTask),items:Array.from({length:13},()=>({read:false,lab:false,answers:[-1,-1,-1],note:''})),last:1,scores:[0,0,0,0,0],project:false,night:false,size:17}}
function normalize(x){
 if(x?.format!==1||x.items?.length!==13||!Array.isArray(x.items)||!Array.isArray(x.scores)||x.scores.length!==5)throw Error('Файл другой версии');
 const t=fresh(); for(let k=0;k<13;k++){let e=x.items[k];if(typeof e.note!=='string'||e.note.length>45000||!Array.isArray(e.answers)||e.answers.length!==3||!e.answers.every(n=>Number.isInteger(n)&&n>=-1&&n<3))throw Error('Структура ответов повреждена');
 t.items[k]={read:e.read===true,lab:e.lab===true,note:e.note,answers:e.answers}}
 t.intro=loadIntroProgress(x.intro);t.tips=x.tips!==false;t.tasks=restoredTasks(x.tasks);t.night=x.night===true;t.project=x.project===true;t.size=[16,17,19,21].includes(x.size)?x.size:17;t.scores=x.scores.map((n,i)=>Number.isInteger(n)&&n>=0&&n<=rubric[i][1]?n:0);
 t.last=Number.isInteger(x.last)&&x.last>=1&&x.last<=12?x.last:1;
 return t
}
function save(){try{localStorage.setItem(key,JSON.stringify(state));saveable=true}catch{saveable=false}
 if($('#perm'))$('#perm').textContent=saveable?'':'Временная сессия. Экспортируйте записи.'}
function feedback(t){$('#toast').textContent=t;$('#toast').style.display='block';clearTimeout(tt);tt=setTimeout(()=>$('#toast').style.display='none',2600)}
function changeDisplay(){document.documentElement.dataset.theme=state.night?'night':'light';document.documentElement.style.setProperty('--reading',state.size+'px')}
function theme(){state.night=!state.night;save();changeDisplay();header()}
function size(){state.size=({16:17,17:19,19:21,21:16})[state.size];changeDisplay();save();feedback('Размер текста лекций и заданий · '+state.size+' px')}
function makeFile(name,body,type='text/plain;charset=utf-8'){let a=document.createElement('a'),u=URL.createObjectURL(new Blob([body],{type}));a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),8000)}
function kit(){makeFile('AI_Practice.zip',Uint8Array.from(atob(data.pack),x=>x.charCodeAt(0)),'application/zip')}
async function copyText(s,b){
 let done=false;try{await navigator.clipboard.writeText(s);done=true}catch{
 let a=document.createElement('textarea');a.value=s;a.style.cssText='position:fixed;top:0;left:-1000px';($('#modal').open?$('#modal'):document.body).append(a);a.select();try{done=document.execCommand('copy')}catch{}a.remove()}
 if(done){let old=b.innerHTML;b.innerHTML=I('check')+' Скопировано';setTimeout(()=>b.innerHTML=old,1650)}
 else {pop('Скопируйте текст вручную','<textarea id="cc" readonly>'+esc(s)+'</textarea>');$('#cc').select()}}
const copyBtn=js=>`<button class="copy" onclick="copyText(${js},this)">${I('copy')} Копировать</button>`;
const status=n=>state.items[n].answers.reduce((v,a,j)=>v+Number(a===C[n-1].quiz[j].correct),0);
const done=n=>state.items[n].read&&state.items[n].lab&&status(n)===3;
const total=()=>C.filter(c=>done(c.id)).length;
const pct=()=>Math.round(100*C.reduce((v,c)=>v+Number(state.items[c.id].read)+Number(state.items[c.id].lab)+Number(status(c.id)===3),0)/36);
function closeNav(){document.body.classList.remove('opened')}
function sidebar(){
 const top=$('#side nav')?.scrollTop||0;
 const link=(h,k,t)=>`<a href="#${h}" class="nav ${mode===h?'on':''}">${I(k)}${t}</a>`;
 $('#side').innerHTML=`<div class="brand"><a class="row brand" style="padding:0" href="#home"><svg class="logo" fill="none" viewBox="0 0 40 40"><path fill="currentColor" d="M1 6Q10 5 18 12V36Q11 29 1 30Z M39 6Q30 5 22 12V36Q29 29 39 30Z"/><path d="M6 23V13m5 12V15m5 13v-9M26 26l4-8 5-4" stroke="var(--side)" stroke-width="1.6"/></svg><span>Практикум<small>ИИ и анализ данных</small></span></a><button aria-label="Скрыть меню" class="icon mobile" onclick="closeNav()">${I('close')}</button></div>
 <nav onclick="if(event.target.closest('a'))closeNav()">
 ${link('home','home','Обзор курса')}${link('intro','book','Введение в ИИ')}${link('chat','copy','ChatGPT без API')}${link('setup','tools','Подготовка')}${link('books','library','Библиотека')}${link('notes','note','Записи и прогресс')}
 ${titles.map((title,i)=>`<div class="label">${['I','II','III','IV'][i]} · ${title}</div>`+C.slice(3*i,3*i+3).map(c=>`<a class="nav ch ${cur===c.id?'on':''}" href="#c${c.id}"><span class="num">${done(c.id)?I('check'):num(c.id)}</span>${names[c.id-1]}</a>`).join('')).join('')}
 <div class="label">Завершение</div>${link('project','flag','Итоговый проект')}
 </nav><div class="sidefoot"><div class="split"><span>Пройдено глав <b>${total()} из 12</b></span><b>${pct()}%</b></div><div class="progress"><i style="width:${pct()}%"></i></div><div id="perm">${saveable?'':'Временная сессия. Экспортируйте записи.'}</div></div>`;
 $('#side nav').scrollTop=top
}
const labels={intro:'Введение в ИИ',chat:'ChatGPT без API',home:'Обзор курса',setup:'Подготовка',notes:'Записи и прогресс',books:'Библиотека',project:'Итоговый проект'};
function header(){
 const name=cur?('Глава '+num(cur)):labels[mode];
 document.title=(cur?active.title:name)+' · ИИ и анализ данных';
 $('#bar').innerHTML=`<div class="row crumb">${iconBtn('menu','Меню',"document.body.classList.add('opened')",'burger')}<a href="#home">Учебник</a>${I('chev')}<span>${name}</span></div><div class="row icons"><button class="tool" aria-label="Поиск по курсу" onclick="search()">${I('search')}<span>Поиск по курсу</span> <kbd>/</kbd></button>${iconBtn('type','Размер текста лекций','size()')}${iconBtn(state.night?'sun':'moon','Сменить тему','theme()')}${iconBtn('print','Печать текущей вкладки','window.print()','print')}</div>`
}
const download=()=>`<button class="btn alt" onclick="kit()">${I('download')} Скачать практикум</button>`;
function home(){
 let n=done(state.last)?C.find(c=>!done(c.id))?.id:state.last;
 const started=state.last!==1||pct()>0||C.some(c=>state.items[c.id].note);
 const begin=!started&&introCount()<data.intro.length;
 const next=begin?'intro/'+introResume():n?'c'+n+(!state.items[n].read?'':!state.items[n].lab?'/lab':'/quiz'):'project';
 return `<section class="hero">${data.mesh}<div class="kicker">Интерактивный учебник</div><h1>ИИ и анализ<br>данных</h1><p>От проверки первого ответа модели до&nbsp;собственной системы поиска по&nbsp;документам и&nbsp;агента с&nbsp;инструментами.</p><div class="heroFacts"><span class="row">${I('book')}12 глав</span><span class="row">${I('clock')}42 ч + проект</span><span class="row">${I('science')}12 лабораторных</span></div><div class="ctas"><a class="btn" href="#${next}">${begin?(state.intro.visited?'Продолжить введение':'Начать с нуля'):n?(started?'Продолжить · '+num(n):'К главе 1'):'К итоговому проекту'}${I('arrow')}</a>${download()}</div></section>
 <div class="covernote">${I('tools')}<span><a href="#intro/${introResume()}">Введение в ИИ</a> · ${introCount()}/6 уроков · 60–90 минут без установки программ. <a href="#c1">Сразу к главе 1</a></span></div>
 <div class="covernote">${I('copy')}<span><a href="#chat">Как пройти курс с ChatGPT и Python без платного API</a> · <a href="#setup">Подготовка</a></span></div>
 <div class="split section"><h2>Программа курса</h2><span class="small">${total()} из 12 глав завершено</span></div>
 <div class="grid">${titles.map((t,i)=>`<section class="unit"><div class="top"><div class="stamp">${I(['book','bars','layers','nodes'][i])}</div><div><div class="kicker">Раздел ${['I','II','III','IV'][i]} · ${C.slice(i*3,i*3+3).reduce((a,c)=>a+c.hours,0)} ч</div><h3>${t}</h3></div></div>${C.slice(i*3,i*3+3).map(c=>`<a class="lesson" href="#c${c.id}"><span class="num">${num(c.id)}</span>${names[c.id-1]}<small>${c.hours} ч</small>${I(done(c.id)?'check':'chev')}</a>`).join('')}</section>`).join('')}</div>
 <div class="panel split"><div><div class="kicker">8–12 часов</div><h3 style="margin:5px 0">Итоговый проект</h3><div class="small">Свяжите расчёты и документы. Защитите результат на новых данных.</div></div><a class="btn alt" href="#project">Выбрать тему ${I('arrow')}</a></div>
 <div class="section"><h2>Как проходить курс</h2></div><div class="prose"><p>Совмещаете учёбу с работой? Возьмите одну главу в неделю. Сначала сделайте прогноз сами, затем проверьте ответ модели и запишите первое расхождение. Часы включают практику и разбор ошибок.</p><p>После каждой лекции есть семинар с дополнительным разбором. В каждой главе три отметки. Первые две вы ставите после чтения и выполнения задания. Третья появляется за три верных ответа на тест. Повторять можно без ограничений. Отдельно решите 12 расчётных задач с обоснованием и защитите проект. Процент на боковой панели показывает прохождение глав. Для оценки подготовки откройте <a href="#setup">программу и критерии</a>.</p><p>Короткий маршрут к локальному поиску проходит через главы <a href="#c1">1</a>, <a href="#c3">3</a>, <a href="#c7">7</a>, <a href="#c8">8</a> и <a href="#c9">9</a>. Для работы с таблицами начните с <a href="#c4">раздела II</a>. Если нужен код, откройте вкладку «Файлы» или распакуйте практикум.</p></div>
 <p class="small" style="margin-top:30px">Авторская программа для самостоятельной работы · <button class="rev" onclick="viewFile(filekeys.indexOf('REVIEW.md'))">Что изменилось в редакции 1.2</button> · Декабрь 2026 г. · Учебные данные синтетические. <a href="#notes">Сохранить прогресс</a></p>`
}
function pop(title,s){
 const d=$('#modal'); d.innerHTML=`<div class="split"><h3>${esc(title)}</h3>${iconBtn('close','Закрыть',"document.querySelector('dialog').close()")}</div>`+s;
 if(!d.open)d.showModal();d.scrollTop=0;decorate(d)
}
function decorate(root){
 root.querySelectorAll('.prose pre').forEach(el=>{
 if(el.parentElement.classList.contains('snip'))return;
 const box=document.createElement('div');box.className='snip';el.replaceWith(box);box.innerHTML=copyBtn('this.nextElementSibling.textContent.trimEnd()');box.append(el)})
}
const showfiles=(arr)=>arr.map(k=>`<button class="fil" onclick="viewFile(${filekeys.indexOf(k)})">${I('file')} ${esc(k)} ${I('chev')}</button>`).join('');
const filekeys=Object.keys(data.files);
function viewFile(i){
 let k=filekeys[i];stored=k;
 pop(k,`<div class="row tools"><button class="btn alt" onclick="makeFile(stored.split('/').pop(),data.files[stored])">${I('download')} Скачать файл</button>${copyBtn('data.files[stored]')}</div>`+(data.md[k]?'<div class="prose">'+data.md[k]+'</div>':'<pre>'+esc(data.files[k])+'</pre>'))
}
function ref(r,j){return `<div class="ref"><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${Number.isInteger(j)?`[${j+1}] `:''}${esc(r.title)} ${I('out')}</a><p>${esc(r.note)}</p></div>`}
function details(title,x,open=false){return `<details ${open?'open':''}><summary>${title}</summary><div class="prose">${x}</div></details>`}
function memo(n,expand=false){
 const e=state.items[n];return `<div class="desk"><div class="split"><h3>${expand?(n?num(n)+' · '+names[n-1]:'Итоговый проект'):'Рабочая запись'}</h3>${expand?`<a class="small" href="#${n?'c'+n+'/lab':'project'}">Открыть →</a>`:`<a class="small" href="#notes">Все записи</a>`}</div><textarea maxlength="45000" aria-label="Заметки к главе ${n}" oninput="state.items[${n}].note=this.value;save();this.nextElementSibling.textContent=saveable?'Сохранено в этом браузере':'Временная запись. Выгрузите файл в разделе «Записи».'" placeholder="Мой прогноз, запрос и модель, полученный ответ, способ проверки, вывод…">${esc(e.note)}</textarea><span class="small">${saveable?'Автосохранение в этом браузере. Не вводите конфиденциальные данные.':'Временное хранение. Выгрузите записи.'}</span></div>`
}
function tabs(){
 return `<div class="tabs">${[['read','Лекция'],['lab','Практикум'],['quiz','Тест'],['task','Задача'],['refs','Литература'],['files','Файлы']].map(([k,t])=>`<a href="#c${cur}/${k}" class="${tab===k?'active':''}">${t}${(k==='quiz'?status(cur)===3:k==='task'?taskDone(cur):state.items[cur][k]===true)?I('check'):''}</a>`).join('')}</div>`}
function refreshTabs(){let x=$('.tabs');if(x)x.outerHTML=tabs();sidebar();save()}
function mark(n,f,b){state.items[n][f]=b;refreshTabs()}
function end(c,field,label,next,text){
 return `<div class="end"><label class="step"><input type="checkbox" ${state.items[c.id][field]?'checked':''} onchange="mark(${c.id},'${field}',this.checked)">${label}</label><a class="btn" href="#c${c.id}/${next}">${text} ${I('arrow')}</a></div>`
}
function lesson(){
 let c=active,n=c.id,i=Math.floor((n-1)/3),s=`<div class="read"><div class="c-head"><div class="kicker">${titles[i]} · ${c.hours} ч</div><h1>${c.title}</h1><p class="lead">${c.intro}</p></div>${tabs()}`;
 if(tab==='read')s+=`${termPanel()}<div class="goals"><div class="kicker">Цели главы</div><ul>${c.goals.map(t=>'<li>'+esc(t)+'</li>').join('')}</ul></div>${outline(c)}<div class="jumpbar"><button onclick="let x=$('main article + details');x.open=true;x.scrollIntoView()">Семинар · ${esc(c.seminarTitle)} ↓</button></div><article class="prose">${c.theory}</article>${details('Семинар · '+c.seminarTitle,c.seminar)}${details('Термины главы',defs(data.gloss.filter(x=>+x[0]===n)))}${end(c,'read','Лекция прочитана','lab','К практикуму')}${memo(n)}`;
 if(tab==='lab')s+=`${chatHelp(n)}<div class="jumpbar"><button onclick="$('.work').scrollIntoView()">К опыту в браузере ↓</button><button onclick="$('.desk').scrollIntoView()">К записи и разбору ↓</button></div><div class="line tools">${download()}<a class="btn alt" href="#c${n}/files">${I('folder')} Файлы главы</a><a href="#setup" class="small">Подготовка</a></div>
 <div class="sheet"><div class="split"><h3>Запрос для ИИ</h3>${copyBtn('active.prompt')}</div><div class="small" style="margin-top:8px">Сначала прочитайте задание. Скопируйте текст в выбранный чат. При необходимости приложите учебные данные.</div><pre class="prompt">${esc(c.prompt)}</pre></div>
 <article class="prose">${c.lab}</article>${widget(n)}
 ${memo(n)}${details('Подсказка',c.hint)}${details('Разбор после самостоятельной попытки',c.answer)}
 <div class="tint"><div class="kicker">Перенос навыка</div><div class="prose">${c.transfer}</div></div>${end(c,'lab','Задание выполнено','quiz','Проверить знания')}`;
 if(tab==='quiz')s+='<div id="quiz">'+quiz()+'</div>';
 if(tab==='task')s+=task(c);
 if(tab==='refs')s+=`<p class="small">Ссылки на первоисточники и документацию открываются в новой вкладке. Для этого понадобится интернет.</p>${c.refs.map(ref).join('')}<a class="btn alt" href="#books">Вся библиотека ${I('arrow')}</a>`;
 if(tab==='files')s+=`<div class="line tools">${download()}<a class="btn alt" href="#c${n}/lab">К заданию</a></div><p class="small">Здесь можно прочитать или скопировать отдельные файлы всего раздела. Для запуска в VS Code распакуйте практикум целиком. Команды вводите там, где лежит check.py.</p><div class="panel">${showfiles(filekeys.filter(k=>k.startsWith(libs[i]+'/')))}</div>`;
 return s+'</div>'
}
function quiz(){
 const c=active,n=cur,v=status(n);
 return `<div class="split"><h3>Верно · ${v} из 3</h3><button class="copy" onclick="answer(-1)">Повторить тест</button></div>`+c.quiz.map((q,j)=>{
 let a=state.items[n].answers[j],ok=a===q.correct;
 return `<section class="test"><div class="kicker">Вопрос ${j+1}</div><h3>${esc(q.q)}</h3>${q.options.map((o,k)=>`<button id="q${j}a${k}" class="opt ${k===a?(ok?'right':'wrong'):''}" aria-pressed="${k===a}" onclick="answer(${j},${k})"><b>${'АБВГ'[k]}</b>${esc(o)}</button>`).join('')}${a<0?'':`<div class="reason ${ok?'right':'wrong'}"><strong>${ok?'Верно.':'Попробуйте ещё раз.'}</strong> ${esc(q.why)}</div>`}</section>`
 }).join('')+`<div class="small" aria-live="polite">${done(n)?'Глава завершена.':v===3?'Тест пройден. Проверьте отметки в конце лекции и практикума.':'Ответ можно изменить. Отметка за тест появится при трёх верных ответах.'}</div><div class="end"><a href="#c${n}/lab">К практике</a><a class="btn" href="#c${n}/task">Решить задачу ${I('arrow')}</a></div>`
}
function answer(j,k){if(j<0)state.items[cur].answers=[-1,-1,-1];else state.items[cur].answers[j]=k;refreshTabs();$('#quiz').innerHTML=quiz();if(j>=0)$('#q'+j+'a'+k).focus({preventScroll:true})}

function head(k,t,p){return `<div class="c-head"><div class="kicker">${k}</div><h1>${t}</h1><p class="lead">${p}</p></div>`}
const defs=arr=>arr.map(([n,t,d])=>`<div class="ref"><a href="#c${+n}">${esc(t)}<small>${n}</small></a><p>${esc(d)}</p></div>`).join('');
function books(){
 const gl=tab==='terms',extra=tab==='external';
 const items=gl?defs(data.gloss):extra?data.extras.map(([title,url,note])=>ref({title,url,note})).join(''):C.map(c=>`<section><div class="line section"><a class="kicker" href="#c${c.id}">Глава ${num(c.id)}</a><h3>${c.title}</h3></div>${c.refs.map(ref).join('')}</section>`).join('');
 return `<div class="read">${head('Справочные материалы','Библиотека','Документация, исследования и открытые курсы. У каждого источника есть рекомендация, что изучить. Словарь доступен без интернета.')}<div class="tabs"><a class="${!gl&&!extra?'active':''}" href="#books">По главам</a><a class="${gl?'active':''}" href="#books/terms">Словарь · ${data.gloss.length}</a><a class="${extra?'active':''}" href="#books/external">Для углубления</a></div><input type="search" class="search" placeholder="Фильтр по названию или описанию" aria-label="Фильтр библиотеки" oninput="filterBooks(this.value)"><div id="refs">${items}</div><div hidden id="missing">Совпадений нет.</div></div>`
}
function filterBooks(s){
 let f=s.trim().toLowerCase();$$('#refs .ref').forEach(e=>e.hidden=!e.textContent.toLowerCase().includes(f));$$('#refs section').forEach(e=>e.hidden=!e.querySelector('.ref:not([hidden])'));$('#missing').hidden=!!$('#refs .ref:not([hidden])')
}
function backup(){makeFile('AI_progress_'+new Date().toISOString().slice(0,10)+'.json',JSON.stringify(state,null,2),'application/json')}
function saveNotes(){
 const n=[...C.map(c=>c.id),0].map(i=>'## '+(i?num(i)+' · '+C[i-1].title:'Проект')+'\n\n'+(i?`Лекция ${state.items[i].read?'✓':'—'} · Практика ${state.items[i].lab?'✓':'—'} · Тест ${status(i)}/3\n\n`:'')+state.items[i].note+(i?taskPaper(i):''));
 makeFile('AI_notes.md','# ИИ и анализ данных\n\n'+'## Введение в ИИ\n\n'+data.intro.map((l,i)=>l.title+' · '+introScore(i)+'/2').join('\n\n')+'\n\n'+n.join('\n\n')+'\n\nБаллы за проект '+state.scores.reduce((a,b)=>a+b,0)+'/100')
}
async function recover(input){
 try{let file=input.files[0];if(!file)return;if(file.size>5000000)throw Error('Файл слишком большой');const next=normalize(JSON.parse(await file.text()));if(confirm('Заменить текущие ответы и записи данными из файла? Вы можете сначала отменить импорт и сохранить копию.')){state=next;save();route();feedback('Записи восстановлены')}}catch(e){feedback('Не удалось прочитать файл. '+e.message)}finally{input.value=''}
}
function notes(){
 return `<div class="read">${head('Личная тетрадь','Записи и прогресс','Изменения остаются в текущем браузере. До переноса учебника или очистки данных браузера сохраните копию JSON. В Markdown выгружаются записи для чтения в VS Code.')}
 <div class="panel"><div class="split"><h3>Завершено ${total()} из 12 глав</h3><b>${pct()}%</b></div><div class="progress"><i style="width:${pct()}%"></i></div><p class="small" style="margin:15px 0">Одна треть главы за чтение, одна за практику и одна за тест 3/3. Расчётные задачи и проект учитываются отдельно. ${state.project?'Проект отмечен завершённым.':''}</p>
 <div class="line"><button class="btn" onclick="backup()">${I('download')} Экспорт JSON</button><button class="btn alt" onclick="$('#importer').click()">${I('upload')} Импорт</button><button class="btn alt" onclick="saveNotes()">${I('note')} Заметки в Markdown</button></div></div>
 <div class="panel"><div class="split"><h3>Введение в ИИ · ${introCount()}/6</h3><a href="#intro/${introResume()}">Открыть</a></div>
 <p class="small">Введение учитывается отдельно от 12 глав. Ответы включены в резервную копию JSON.</p>
 ${introNav(-1)}</div>
 <div class="panel"><h3>Задачи с обоснованием · ${fullCount()}/12</h3><p class="small">Зачёт за задачу требует двух верных чисел и трёх отметок самооценки аргументации. Первые попытки сохраняются в экспорте.</p>${C.map(c=>`<div class="split" style="padding:8px 0"><a href="#c${c.id}" style="font-size:14px">${num(c.id)} · ${names[c.id-1]}</a><div class="line small"><a href="#c${c.id}">${state.items[c.id].read?'✓ ':''}Лекция</a><a href="#c${c.id}/lab">${state.items[c.id].lab?'✓ ':''}Практика</a><a href="#c${c.id}/quiz">${status(c.id)}/3</a><a href="#c${c.id}/task">${taskDone(c.id)?'✓ ':''}Задача</a></div></div>`).join('')}</div>
 <h2 class="section">Записная книжка</h2>${C.map(c=>memo(c.id,true)).join('')}${memo(0,true)}</div>`
}
const rubric=[['Исследовательский вопрос и данные',15,'Указаны пользователь, источник, версия, единицы, доступ и критерий успеха.'],['Воспроизводимый расчёт',20,'Есть команда запуска, ручная сверка числа и отрицательный тест.'],['Поиск и обоснование',20,'Проверены адреса фрагментов, ограничения версии и случай отсутствия ответа.'],['Сравнительный эксперимент',25,'Не менее 12 отложенных задач, две версии, описание регрессий, цены ошибок и повторов.'],['Границы применения и защита',20,'Показаны отказ, контроль прав, перенос на другую область и ограничения вывода.']];
function updateRubric(){
 let t=state.scores.reduce((a,b)=>a+b,0);
 $('#points').textContent=t+' / 100 · '+(t>=70?'Числовой порог пройден. Проверьте обязательные условия.':'Порог зачёта — 70 баллов.');
 if(t<70){state.project=false;$('#finished').checked=false}$('#finished').disabled=t<70;save()
}
function project(){
 return `<div class="read"><div class="kicker">Самостоятельное исследование · 8–12 ч</div><div class="ctas" style="margin:15px 0 25px">${download()}<button class="btn alt" onclick="viewFile(filekeys.indexOf('project/review.md'))">Шаблон отчёта</button></div>
 <article class="prose">${data.md['project/brief.md']}</article>
 <div class="panel"><h3>Материалы проекта</h3>${showfiles(filekeys.filter(t=>t.startsWith('project/')&&!/solution|reference|brief/.test(t)))}</div>
 ${details("Протокол парного сравнения",data.md["project/PROTOCOL.md"])}${details("Как выставлять баллы",data.md["project/RUBRIC.md"])}${details('Сверка после собственной попытки',data.md['project/solution.md'])}
 <div class="sheet"><div class="split"><h3>Запрос рецензенту</h3>${copyBtn("$('#review').textContent")}</div><p id="review" class="prompt">Я защищаю проект. Попросите меня прислать обезличенный отчёт и критерии оценки. Затем задавайте по одному вопросу о происхождении данных, независимости проверки, ошибке поиска, сравнении со стартовым вариантом и переносе. Требуйте показательного контрпримера и проверяемого расчёта. Выделите неверные утверждения и пробелы в доказательствах отдельно. Не выдумывайте отсутствующие результаты и не пишите решение за меня.</p></div>
 <div class="panel"><h3>Лист самооценки</h3><p class="small">В разделе «Как выставлять баллы» описаны 20 проверяемых требований по 5 баллов каждое. Для каждого выполненного требования укажите основание в рабочей записи. Порог не отменяет обязательных условий.</p>
 ${rubric.map(([name,max,ex],i)=>`<label class="rub"><div><b>${name} · ${max}</b><div class="small">${ex}</div></div><input aria-label="${name}" type="number" min="0" step="5" max="${max}" value="${state.scores[i]}" oninput="state.scores[${i}]=Math.max(0,Math.min(${max},Math.floor(+this.value||0)));updateRubric()" onchange="this.value=state.scores[${i}]=5*Math.floor(state.scores[${i}]/5);updateRubric()"></label>`).join('')}<div class="score" id="points"></div>
 <label class="step" style="margin-top:15px"><input type="checkbox" id="finished" ${state.project?'checked':''} onchange="state.project=this.checked;save()">Обязательные условия соблюдены. Проект защищён.</label></div>${memo(0)}</div>`
}
function setup(){return `<div class="read"><div class="kicker">Рабочая среда</div><div class="ctas" style="margin:15px 0 24px">${download()}<a class="btn alt" href="#intro/1">Введение в ИИ</a><a class="btn alt" href="#chat">ChatGPT без API</a><a href="#c1" class="btn">Открыть главу 1 ${I('arrow')}</a></div>${details("Программа и критерии освоения",data.md["SYLLABUS.md"],true)}<article class="prose">${data.md['README.md']}</article>${details("Что изменилось в редакции 1.2",data.md["REVIEW.md"])}<div class="panel"><h3>Справка по разделам</h3>${showfiles(["CHAT.md","SYLLABUS.md","REVIEW.md",...libs.map(k=>k+"/README.md"),"agents/FIELD_NOTES.md","project/PROTOCOL.md"])}</div></div>`}
function search(){pop('Поиск по курсу','<input class="search" type="search" aria-label="Поиск" placeholder="Например, косинус, JOIN, промпт…" oninput="results(this.value)" id="find"><div id="hits"></div>');results('');$('#find').focus()}
const plain=s=>{let e=document.createElement('div');e.innerHTML=s;return e.textContent.trim().replace(/\s+/g,' ')};
const index=data.intro.map((l,i)=>['Введение · '+l.title,'intro/'+(i+1),plain(l.before)+' '+plain(l.after)]).concat([['ChatGPT без платного API','chat',plain(data.md['CHAT.md'])]],C.flatMap(c=>[[c.title,'c'+c.id,plain(c.theory)+' '+c.seminarTitle+' '+plain(c.seminar)],[names[c.id-1]+' · Практикум','c'+c.id+'/lab',plain(c.lab)+' '+c.prompt],[c.problem.title,'c'+c.id+'/task',c.problem.q+' '+c.problem.justify],[names[c.id-1]+' · Литература','c'+c.id+'/refs',c.refs.map(r=>r.title+' '+r.note).join(' ')]]),data.gloss.map(([n,t,d],i)=>[t,'books/terms/'+i,d]),[['Подготовка','setup',plain(data.md['README.md'])+' '+plain(data.md['SYLLABUS.md'])],['Проект','project',plain(data.md['project/brief.md'])]]);
function results(s){
 const str=s.trim().toLowerCase(),a=(str?index.filter(([t,h,b])=>(t+' '+b).toLowerCase().includes(str)):index.filter(([t,h])=>/^c\d+$/.test(h))).slice(0,36);
 $('#hits').innerHTML=a.map(([t,h,b])=>{let i=Math.max(0,b.toLowerCase().indexOf(str)-50);return `<a class="jump" href="#${h}" onclick="$('#modal').close()">${esc(t)}<small>${i?'…':''}${esc(b.slice(i,i+150))}…</small></a>`}).join('')||'<p class="small">Ничего не найдено. Попробуйте часть слова.</p>'
}
function route(){
 closeNav();$('#modal').close();changeDisplay();
 let [m,t]=location.hash.slice(1).split('/');cur=/^c([1-9]|1[0-2])$/.test(m)?+m.slice(1):0;mode=cur?'lesson':Object.hasOwn(labels,m)?m:'home';tab=cur?(['lab','quiz','task','files','refs'].includes(t)?t:'read'):t;
 if(cur){active=C[cur-1];state.last=cur;save()}
 sidebar();header();let on=$('#side nav .on');if(on&&window.innerWidth>920)on.scrollIntoView({block:'nearest'});
 $('#content').innerHTML=({home,intro,chat,setup,lesson,books,notes,project})[mode]();
 decorate($('#content'));annotateTerms();
 if(mode==='books'&&tab==='terms'){
  const pos=location.hash.split('/')[2]
  if(/^\d+$/.test(pos)&&data.gloss[pos]){const field=$('#refs').previousElementSibling;field.value=data.gloss[pos][1];filterBooks(field.value)}
 }
 if(mode==='project')updateRubric();if(cur&&tab==='lab')wire(cur);
 let tabAnchor=$('.tabs .active');if(tabAnchor){tabAnchor.parentElement.scrollLeft=Math.max(0,tabAnchor.offsetLeft-tabAnchor.parentElement.offsetLeft-30)}
 window.scrollTo(0,0);$('#content').focus({preventScroll:true})
}
function boot(){try{state=normalize(JSON.parse(localStorage.getItem(key))||fresh())}catch{state=fresh()}
 save();route();window.addEventListener('hashchange',route);
 $('#importer').addEventListener('change',e=>recover(e.target));$('#modal').addEventListener('click',e=>{if(e.target===$('#modal')&&e.target.getBoundingClientRect().top>e.clientY)e.target.close()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeNav();if(e.key==='/'&&!$('#modal').open&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)){e.preventDefault();search()}})
}

