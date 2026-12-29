function blankTask(){
 return {values:['',''],proof:'',checked:false,first:null,marks:[false,false,false]}
}
function validTrial(a){
 return Array.isArray(a?.values)&&a.values.length===2&&a.values.every(s=>typeof s==='string'&&s.length<=42)&&typeof a.proof==='string'&&a.proof.length<=5500
}
function numeric(raw){
 let s=raw.trim().replace(',','.').replace('−','-')
 if(!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s)) return NaN
 return Number(s)
}
function filledTask(t){return t.proof.trim()!==''&&t.values.every(x=>Number.isFinite(numeric(x)))}
function restoredTasks(items){
 if(items===undefined)return C.map(blankTask)
 if(!Array.isArray(items)||items.length!==C.length)throw Error('Неполный комплект задач')
 return items.map(t=>{
  if(!validTrial(t)||!Array.isArray(t.marks)||t.marks.length!==3||!t.marks.every(s=>typeof s==='boolean')||!(t.first===null||validTrial(t.first)&&filledTask(t.first)))throw Error('Не удалось восстановить решения')
  const checked=t.checked===true&&filledTask(t)&&!!t.first
  return {values:t.values,proof:t.proof,checked,first:t.first?{values:t.first.values,proof:t.first.proof}:null,marks:checked?t.marks:[false,false,false]}
 })
}
function hitTask(n,a){return C[n-1].problem.fields.map(([,v],i)=>Math.abs(numeric(a.values[i])-v)<=.0050000001)}
function taskDone(n){const t=state.tasks[n-1];return t.checked&&hitTask(n,t).every(Boolean)&&t.marks.every(Boolean)}
function fullCount(){return C.filter(c=>taskDone(c.id)).length}
function taskPaper(n){
 const t=state.tasks[n-1];if(!t.first&&!t.proof&&!t.values.some(Boolean))return ''
 const trial=a=>a.values.join(' · ')+'\n\n'+a.proof
 return '\n\n### '+C[n-1].problem.title+'\n\n'+(t.first?'Первая попытка\n\n'+trial(t.first)+'\n\n':'')+'Текущая версия\n\n'+trial(t)+'\n\n'+(t.checked?'Вычисления '+hitTask(n,t).filter(Boolean).length+'/2. Самооценка обоснования '+t.marks.filter(Boolean).length+'/3.':'Пока без проверки.')
}
function task(c){
 const p=c.problem,t=state.tasks[c.id-1],n=c.id
 return `<section class="exercise"><div class="kicker">Самостоятельная работа · ${num(n)}</div><h2>${esc(p.title)}</h2><div class="prose"><p>${esc(p.q)}</p><p><strong>Обоснуйте ответ.</strong> ${esc(p.justify)}</p></div>
 <div class="sheet"><p class="small">Сначала решите без ИИ. Введите числа без единиц измерения. Округляйте в конце до сотых или точнее. Первая отправленная попытка останется в тетради.</p>
 <div class="taskgrid">${p.fields.map(([label],i)=>`<label>${esc(label)}<input type="text" autocomplete="off" maxlength="42" id="calc${i}" value="${esc(t.values[i])}" oninput="editTask(${i},this.value)"></label>`).join('')}</div>
 <label>Ход решения<textarea maxlength="5500" id="proof" placeholder="Формула, подстановка, предпосылки, вывод и контрпример…" oninput="editTask(2,this.value)">${esc(t.proof)}</textarea></label>
 <div class="line"><button class="btn" id="evaluate" onclick="evaluateTask()">Сверить решение ${I('arrow')}</button><span class="small" role="status" id="taskmsg"></span></div></div>
 <div id="analysis" aria-live="polite">${taskReport(n)}</div>
 <div class="end"><a href="#c${n}/quiz">К тесту</a><a href="#c${n}/studies">К исследованиям</a><a class="btn alt" href="#${n===12?'project':'c'+(n+1)}">${n===12?'Итоговый проект':'Следующая глава'} ${I('arrow')}</a></div>${memo(n)}</section>`
}
function editTask(i,v){
 let t=state.tasks[cur-1];if(i<2)t.values[i]=v;else t.proof=v
 if(t.checked){t.checked=false;t.marks=[false,false,false];$('#analysis').innerHTML=taskReport(cur);refreshTabs()}
 $('#taskmsg').textContent='';save()
}
function evaluateTask(){
 const t=state.tasks[cur-1]
 if(!filledTask(t)){$('#taskmsg').textContent='Нужны два числа и письменное обоснование.';return}
 if(!t.first)t.first={values:[...t.values],proof:t.proof}
 t.checked=true;refreshTabs();$('#analysis').innerHTML=taskReport(cur);annotateTerms(['#analysis .prose']);$('#analysis').scrollIntoView()
}
function markTask(i,on){
 state.tasks[cur-1].marks[i]=on;refreshTabs();$('#taskstate').textContent=taskStatus(cur)
}
function taskStatus(n){
 const t=state.tasks[n-1]
 if(taskDone(n))return 'Оба числа верны. По вашей оценке обоснование полное.'
 return 'Самооценка обоснования · '+t.marks.filter(Boolean).length+'/3. '+(hitTask(n,t).every(Boolean)?'Сверьте каждый пункт с собственным текстом.':'Исправьте вычисления и повторите проверку.')
}
function taskReport(n){
 const t=state.tasks[n-1],p=C[n-1].problem
 if(!t.first)return ''
 let result=details('Первая попытка · '+hitTask(n,t.first).filter(Boolean).length+'/2',`<p>${t.first.values.map(esc).join(' · ')}</p><p class="prooftext">${esc(t.first.proof)}</p>`)
 if(!t.checked)return result
 let hits=hitTask(n,t)
 return `<div class="sheet"><div class="kicker">Проверка чисел · ${hits.filter(Boolean).length}/2</div>
 ${hits.map((ok,i)=>`<div class="reason ${ok?'right':'wrong'}">${esc(p.fields[i][0])} · ${ok?'верно':'проверьте расчёт'}</div>`).join('')}
 <div class="prose"><h3>Разбор</h3><p>${esc(p.solution)}</p></div>
 <h3>Проверьте аргументацию</h3><p class="small">Отметьте только то, что есть в вашем решении. Программа проверяет числа. Текст оцениваете вы.</p>
 ${p.criteria.map((s,i)=>`<label class="step"><input type="checkbox" ${t.marks[i]?'checked':''} onchange="markTask(${i},this.checked)">${esc(s)}</label>`).join('')}
 <div class="small" id="taskstate">${taskStatus(n)}</div></div>`+result
}
function outline(c){
 let headings=[...c.theory.matchAll(/<h2>(.*?)<\/h2>/gs)].map(m=>plain(m[1]))
 return `<details class="contents"><summary>Цели и план лекции</summary><div class="goals"><b>Цели главы</b><ul>${c.goals.map(t=>'<li>'+esc(t)+'</li>').join('')}</ul></div>${headings.map((t,i)=>`<button onclick="let el=$$('main article h2')[${i}];el.tabIndex=-1;el.focus({preventScroll:true});el.scrollIntoView()">${i+1}. ${esc(t)}</button>`).join('')}</details>`
}
