// The optional introduction is independent of the twelve chapter IDs.
function newIntroProgress(){
  return {last:1,visited:false,answers:data.intro.map(l=>l.quiz.map(()=>-1))}
}
function loadIntroProgress(x){
  const progress=newIntroProgress()
  if(x===undefined)return progress
  if(!Array.isArray(x?.answers)||x.answers.length!==data.intro.length||
     x.answers.some((a,i)=>!Array.isArray(a)||a.length!==data.intro[i].quiz.length||
       a.some((k,j)=>!Number.isInteger(k)||k< -1||k>=data.intro[i].quiz[j][1].length)))
    throw Error('Проверьте ответы вводного раздела.')
  progress.last=Number.isInteger(x.last)&&x.last>=1&&x.last<=data.intro.length?x.last:1
  progress.answers=x.answers
  progress.visited=x.visited===true
  return progress
}
function introScore(i){
  return data.intro[i].quiz.filter((q,j)=>state.intro.answers[i][j]===q[2]).length
}
const introDone=i=>introScore(i)===data.intro[i].quiz.length
const introCount=()=>data.intro.filter((_,i)=>introDone(i)).length
function introResume(){
  const last=state.intro.last
  if(!introDone(last-1))return last
  let k=data.intro.findIndex((_,i)=>!introDone(i))
  return k<0?1:k+1
}
function introNav(i){
  return `<nav class="miniSteps" aria-label="Уроки введения">${data.intro.map((l,n)=>
    `<a href="#intro/${n+1}" ${i===n?'aria-current="step"':''} aria-label="Урок ${n+1}. ${l.title}${introDone(n)?'. Пройден':''}"><span>${introDone(n)?I('check'):n+1}</span>${l.short}</a>`).join('')}</nav>`
}
function intro(){
  const k=/^[1-6]$/.test(tab)?Number(tab):introResume(),i=k-1,l=data.intro[i]
  state.intro.last=k;state.intro.visited=true;save()
  const demo=[weightDemo,vectorDemo,matrixDemo,tokenDemo,attentionDemo,generationDemo][i]
  return `<div class="read startRead">
    ${head('Введение в ИИ · Урок '+k+' из 6',l.title,l.lead)}
    ${introNav(i)}
    ${termPanel(true)}
    <div class="prose learnText">${l.before}</div>
    ${demo()}
    <div class="prose learnText">${l.after}</div>
    <div id="introCheck">${introQuiz(i)}</div>
    <div class="end"><a href="#${i?'intro/'+i:'home'}">${i?'Назад':'Обзор курса'}</a>
    <a class="btn" href="#${k===6?'c1':'intro/'+(k+1)}">${k===6?'Перейти к главе 1':'Следующий урок'} ${I('arrow')}</a></div>
    <div class="small"><a href="#chat">Как заниматься с ChatGPT без платного API</a> · <a href="#notes">Сохранить прогресс</a></div>
  </div>`
}
function introQuiz(i){
  const a=state.intro.answers[i],l=data.intro[i]
  const questions=l.quiz.map(([question,options,key,why],j)=>
    `<section class="test"><div class="kicker">Вопрос ${j+1}</div><h3>${esc(question)}</h3>
      ${options.map((o,k)=>`<button class="opt ${k===a[j]?(k===key?'right':'wrong'):''}" aria-pressed="${k===a[j]}" id="ic${j}${k}" onclick="introAnswer(${i},${j},${k})"><b>${'АБВ'[k]}</b>${esc(o)}</button>`).join('')}
      ${a[j]===-1?'':`<div role="status" class="reason ${a[j]===key?'right':'wrong'}"><strong>${a[j]===key?'Верно.':'Попробуйте ещё раз.'}</strong> ${esc(why)}</div>`}
    </section>`).join('')
  return `<div class="split"><h2>Проверка · ${introScore(i)}/2</h2><button class="copy" onclick="introAnswer(${i},-1,-1)">Повторить</button></div>
    ${questions}<span class="small" role="status">${introCount()===6?'Введение пройдено. Можно приступать к первой главе.':'Уроков пройдено '+introCount()+' из 6. Для отметки нужны два верных ответа.'}</span>`
}
function introAnswer(i,j,k){
  if(j===-1)state.intro.answers[i]=[-1,-1]
  else state.intro.answers[i][j]=k
  save()
  sidebar();$('#introCheck').innerHTML=introQuiz(i);annotateTerms(['#introCheck .test'])
  $('.miniSteps').outerHTML=introNav(i)
  if(j>=0)$('#ic'+j+k).focus({preventScroll:true})
  else $('#introCheck .copy').focus({preventScroll:true})
}
const ruNum=(v,n=2)=>Number(v.toFixed(n)).toLocaleString('ru-RU')
const playBox=(id,label,title,html)=>`<section id="${id}" class="sheet tryIt"><div class="kicker">${label}</div><h3>${title}</h3>${html}</section>`
function weightOutput(w){
  let error=0
  let rows=[[2,6],[4,12]].map(([n,observed])=>{
    let diff=Math.abs(n*w-observed);error+=diff
    return `<div class="demoLine"><span>${n} × ${w} = <b>${n*w} мин</b></span><span>Факт ${observed} мин</span><span>Ошибка ${diff} мин</span></div>`
  }).join('')
  return rows+`<p class="calcSum">Общая ошибка · ${error} мин</p><p class="small">${error?(w>3?'Прогноз выше наблюдений. Попробуйте уменьшить параметр.':'Прогноз ниже наблюдений. Попробуйте увеличить параметр.'):'Оба прогноза совпали с наблюдениями. Сравните с новым днём ниже.'}</p>`
}
function weightDemo(){
  return playBox('tryWeight','Опыт · Обучение','Сколько минут занимает разбор обращения к брокеру?',
    `<label>Минут на вопрос о комиссии · <b id="weightLabel">2 мин</b>
    <input type="range" min="1" max="5" value="2" step="1" oninput="$('#weightLabel').textContent=this.value+' мин';$('#weightOut').innerHTML=weightOutput(+this.value)"></label>
    <div id="weightOut" aria-live="polite">${weightOutput(2)}</div>`)
}
function vectorDemo(){
  return playBox('tryVector','Опыт · Порядок координат','Что изменит перестановка X и Y?',
    `<label class="step"><input type="checkbox" id="flipPrice" onchange="showVector()">Поменять местами две цены</label>
    <label class="step"><input type="checkbox" id="flipQty" onchange="showVector()">Поменять местами два количества</label>
    <div id="vectorOut" aria-live="polite">${vectorOutput(false,false)}</div>`)
}
function showVector(){$('#vectorOut').innerHTML=vectorOutput($('#flipPrice').checked,$('#flipQty').checked)}
function vectorOutput(p,q){
  let price=p?[1,0,2]:[0,1,2],qty=q?[1,0,2]:[0,1,2],prices=[100,50,20],counts=[2,1,3],sum=0
  let html=qty.map((k,i)=>{
    const x=price[i],rub=counts[k]*prices[x];sum+=rub
    return `<div class="demoLine ${x===k?'':'invalidPair'}"><span>${'XYZ'[k]} · ${counts[k]} шт.</span><span>× ${'XYZ'[x]} · ${prices[x]} ₽</span><b>${rub} ₽</b></div>`
  }).join('')
  return html+`<p class="calcSum">Сумма · ${sum} ₽</p><p class="small">${p===q?'Все пары совпали по названию бумаги.':'Проверьте первые две пары. Цены подставлены от другой бумаги.'}</p>`
}
const demoTokens=[['Заявка',7,1,0],['␣принята',12,2,1],['␣отклонена',13,1,2]]
function demoOptions(labels,fn,selected){
  return `<div class="demoOptions">${labels.map((text,i)=>`<button aria-pressed="${i===selected}" onclick="${fn}(${i})">${esc(text)}</button>`).join('')}</div>`
}
function tokenOutput(i){
  const [word,n,x,y]=demoTokens[i]
  return `<div class="demoLine"><span>Номер <b>${n}</b></span><span>Строка <b>(${x}, ${y})</b></span><span>Выход <b>(${3*x+y}, ${x+4*y})</b></span></div>
    <p>${x} × 3 + ${y} × 1 = <strong>${3*x+y}</strong><br>${x} × 1 + ${y} × 4 = <strong>${x+4*y}</strong></p><p class="small">Множители в обоих столбцах остаются прежними. Меняется строка, найденная для выбранного токена.</p>`
}
function selectDemo(id,i,html){
  $$('#'+id+' .demoOptions button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k===i)))
  $('#'+id+' .demoOut').innerHTML=html
}
function pickToken(i){selectDemo('tryToken',i,tokenOutput(i))}
function tokenDemo(){
  return playBox('tryToken','Опыт · Учебный словарь','Выберите токен',
    `<p class="small">Знаком ␣ отмечен пробел перед словом. Номера и числа придуманы для этого опыта.</p>
    ${demoOptions(demoTokens.map(t=>t[0]),'pickToken',1)}
    <div class="demoOut" aria-live="polite">${tokenOutput(1)}</div>`)
}
function attentionOutput(i){
  const scores=[[2,0],[0,2],[0,0]][i]
  const exp=scores.map(x=>Math.exp(x)),weights=exp.map(x=>x/(exp[0]+exp[1]))
  return weights.map((x,j)=>`<div class="demoAttention"><div class="split"><b>${j?'Исполнено':'Заявлено'}</b><span>Балл ${scores[j]} · вес ${ruNum(x)}</span></div><div class="progress"><i style="width:${100*x}%"></i></div></div>`).join('')+
    `<p class="calcSum">Итоговый вектор · (${weights[0].toFixed(2)}, ${weights[1].toFixed(2)})</p><p class="small">${i===2?'Оценки равны. Обе позиции участвуют с одинаковым весом.':'При смене вопроса меняются заданные оценки. Вклад одной позиции растёт, другой уменьшается.'} Веса округлены до сотых.</p>`
}
function pickQuestion(i){selectDemo('tryAttention',i,attentionOutput(i))}
function attentionDemo(){
  return playBox('tryAttention','Опыт · Внимание','Какой объём нас интересует?',
    `<p class="small">Для каждого вопроса мы задали пару баллов вручную. Веса вычисляются по softmax. Здесь две позиции, без подключения к модели.</p>
    ${demoOptions(['Сколько заявили?','Сколько купили?','Равные баллы'],'pickQuestion',0)}
    <div class="demoOut" aria-live="polite">${attentionOutput(0)}</div>`)
}
const wordTree={
  '':[['принята',60],['исполнена',30],['отклонена',10]],
  'принята':[['брокером',70],['сегодня',30]],
  'исполнена':[['полностью',80],['частично',20]],
  'отклонена':[['брокером',55],['сегодня',45]]
}
function wordState(words){
  const key=words.join(' '), choices=wordTree[key]
  let output=`<div class="demoPhrase">Заявка ${words.map(esc).join(' ')}${choices?' …':'.'}</div>`
  if(choices){
    output+=`<p>Шаг ${words.length+1}. Выберите продолжение</p><div class="demoOptions">${choices.map(([word,p],i)=>`<button class="pickWord" onclick="nextWord(${i})">${word} · ${p}%</button>`).join('')}</div>`
  }else{
    const chance=wordTree[''].find(v=>v[0]===words[0])[1]*wordTree[words[0]].find(v=>v[0]===words[1])[1]/100
    output+=`<p>Вероятность пары при случайном выборе · ${wordTree[""].find(v=>v[0]===words[0])[1]}% × ${wordTree[words[0]].find(v=>v[0]===words[1])[1]}% = <b>${ruNum(chance)}%</b></p><p>${words[0]==='принята'?'Журнал подтверждает приём поручения. Для сведений о покупке нужен отдельный документ.':'В журнале есть только запись о приёме поручения. Выбранное продолжение не подтверждено.'}</p>`
  }
  return output
}
let demoWords=[]
function nextWord(k){
  if(k<0)demoWords=[]
  else demoWords.push(wordTree[demoWords.join(' ')][k][0])
  $('#wordOut').innerHTML=wordState(demoWords)
  const target=$('#wordOut button')||$('#wordAgain')
  target.focus({preventScroll:true})
}
function generationDemo(){
  demoWords=[]
  return playBox('tryWords','Опыт · Генерация','Соберите фразу за два шага',
    `<p class="small">В журнале за сегодня одна строка «Поручение принято брокером в 10:00». Здесь один токен соответствует одному слову. Все вероятности учебные, выбор делаете вы. После двух слов опыт заканчивается.</p>
    <div id="wordOut" aria-live="polite">${wordState([])}</div><button id="wordAgain" class="copy" onclick="nextWord(-1)">Начать заново</button>`)
}
