// Separate from the original three required steps and marked numerical task.
function blankStudies(){
  return C.map(c=>c.studies.map(()=>({draft:'',reflection:'',first:null,done:false})))
}
function restoreStudies(raw){
  if(raw===undefined)return blankStudies()
  const valid=s=>typeof s==='string'&&s.length<=6000
  if(!Array.isArray(raw)||raw.length!==C.length)throw Error('Неполный список исследований')
  return raw.map((pair,n)=>{
    if(!Array.isArray(pair)||pair.length!==C[n].studies.length)throw Error('Проверьте исследования')
    return pair.map(r=>{
      if(!valid(r?.draft)||!valid(r?.reflection)||!(r.first===null||valid(r.first)&&r.first.trim())||typeof r.done!=='boolean')throw Error('Проверьте журнал исследования')
      return {draft:r.draft,reflection:r.reflection,first:r.first,done:!!(r.done&&r.first&&r.draft.trim()&&r.reflection.trim())}
    })
  })
}
const studyTotal=()=>state.studies.flat().filter(x=>x.done).length
const studyCount=n=>state.studies[n-1].filter(x=>x.done).length
function researchPaper(n){
  return state.studies[n-1].map((r,i)=>{
    const task=C[n-1].studies[i]
    if(!r.first&&!r.draft&&!r.reflection)return ''
    return '\n\n### '+task.title+(r.done?' · проверено самостоятельно':' · в работе')+
      (r.first?'\n\nПервая версия\n\n'+r.first:'')+
      (r.draft!==r.first?'\n\nТекущая версия\n\n'+r.draft:'')+
      (r.reflection?'\n\nПосле проверки\n\n'+r.reflection:'')
  }).join('')
}
function researchOverview(){
  return `<details id="researchLog"><summary>Исследования · ${studyTotal()} из 24</summary>
   <p class="small">Эти отметки учитываются отдельно от 36 основных шагов. В резервную копию входят все записи, включая первую версию до разбора.</p>
   ${C.map(c=>`<a href="#c${c.id}/studies" class="researchRow"><span>${num(c.id)} · ${names[c.id-1]}</span><b>${studyCount(c.id)}/2</b></a>`).join('')}</details>`
}
function researchBlock(c,i){
  const item=c.studies[i], r=state.studies[c.id-1][i]
  return `<section class="studyBlock" id="study${i}" aria-labelledby="studyTitle${i}">
    <div class="kicker">${i?'02 · Опыт с ИИ':'01 · Самостоятельный расчёт'}</div>
    <h2 id="studyTitle${i}">${esc(item.title)}</h2>
    <div class="prose">${item.task}</div>
    <div class="studyJournal">
      <label for="draft${i}">Моё решение</label>
      <textarea id="draft${i}" maxlength="6000" oninput="studyEdit(${i},'draft',this.value)" placeholder="${i?'Что меняю, что сохраняю, как оценю ответ. Затем добавлю модель, результаты и примеры ошибок.':'Предположение, ход расчёта, проверка и границы вывода…'}">${esc(r.draft)}</textarea>
      <p class="small" id="savedStudy${i}">${studySaveText()}</p>
      <div class="line"><button class="btn" id="snapshot${i}" onclick="studyFirst(${i})" ${r.first?'hidden':''}>Зафиксировать и сверить ${I('arrow')}</button>
      <span class="small" id="statusStudy${i}" role="status">${r.first?'Первая версия сохранена в тетради.':'Сохраните свою версию до просмотра разбора.'}</span></div>
      <div id="prior${i}">${studyPrior(r)}</div>
      <details id="keyStudy${i}" ${r.first?"":"hidden"}><summary>Разбор и критерии проверки</summary><div class="prose">${item.solution}</div></details>
      <label for="reflection${i}">После проверки</label>
      <textarea id="reflection${i}" maxlength="6000" oninput="studyEdit(${i},'reflection',this.value)" placeholder="Что подтвердилось, где ошибка и какое наблюдение изменило бы мой вывод?">${esc(r.reflection)}</textarea>
      <label class="step"><input id="markStudy${i}" type="checkbox" ${r.done?'checked':''} ${studyReady(r)?'':'disabled'} onchange="studyMark(${i},this.checked)">Проверил решение и объяснил результат</label>
      <p class="small" id="progressStudy${i}">${studyStatus(r)}</p>
    </div></section>`
}
function studySaveText(){return saveable?'Записи хранятся в этом браузере. Не вводите закрытые данные.':'Временная запись. Экспортируйте резервную копию перед выходом.'}
function studyPrior(r){
  return r.first?details('Первая версия',`<p class="prooftext">${esc(r.first)}</p>`):''
}
function studyReady(r){return !!(r.first&&r.draft.trim()&&r.reflection.trim())}
function studyStatus(r){
  return r.done?'Отмечено по самооценке. При редактировании отметка снимется.':
    studyReady(r)?'После сверки отметьте выполнение самостоятельно.':
    'Для отметки зафиксируйте решение и запишите вывод после проверки.'
}
function studyEdit(i,k,val){
  const r=state.studies[cur-1][i]
  r[k]=val
  if(r.done)studyMark(i,false)
  else save()
  $('#savedStudy'+i).textContent=studySaveText()
  $('#markStudy'+i).disabled=!studyReady(r)
  $('#progressStudy'+i).textContent=studyStatus(r)
}
function studyFirst(i){
  const r=state.studies[cur-1][i],status=$('#statusStudy'+i)
  if(r.first)return
  if(!r.draft.trim()){status.textContent='Сначала запишите своё решение.';$('#draft'+i).focus();return}
  r.first=r.draft
  $('#snapshot'+i).hidden=true
  $('#prior'+i).innerHTML=studyPrior(r)
  status.textContent='Первая версия сохранена в тетради.'
  studyEdit(i,'draft',r.draft)
  const key=$('#keyStudy'+i)
  key.hidden=false;key.open=true
  key.querySelector('summary').focus({preventScroll:true})
  key.scrollIntoView({block:'start'})
}
function studyMark(i,value){
  const r=state.studies[cur-1][i]
  r.done=studyReady(r)&&value
  $('#markStudy'+i).checked=r.done
  $('#progressStudy'+i).textContent=studyStatus(r)
  $('#studyCount').textContent=studyCount(cur)+' из 2'
  refreshTabs()
}
function investigations(c){
  return `<div class="split"><span class="kicker">Исследования · 90 мин</span><strong id="studyCount">${studyCount(c.id)} из 2</strong></div>
    <p class="small">Сначала зафиксируйте собственное решение. После сверки опишите, на чём основан вывод. У модели может получиться другой ответ. Отметки ставите вы, программа сохраняет ваши записи.</p>
    <div class="jumpbar"><button onclick="jumpTo('#study0')">К расчёту ↓</button><button onclick="jumpTo('#study1')">К опыту с ИИ ↓</button><a href="#notes">Тетрадь</a></div>
    ${researchBlock(c,0)}${researchBlock(c,1)}
    <div class="end"><a href="#c${c.id}/task">Расчётная задача</a><a class="btn alt" href="#${c.id===12?'project':'c'+(c.id+1)}">${c.id===12?'Итоговый проект':'Следующая глава'} ${I('arrow')}</a></div>`
}
