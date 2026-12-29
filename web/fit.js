// Same twenty invoices as the Python experiment. No answer key is used in training.
const invoiceRows=data.files['data_labs/invoices.csv'].trim().split(/\r?\n/).slice(1)
  .map(line=>line.split(',')).map(([split,day,y])=>({split,x:Number(day)-2,y:Number(y)}))
const logistic=(x,b,w)=>1/(1+Math.exp(-(b+x*w)))
function fitInvoices(steps,rate,threshold){
  const train=invoiceRows.filter(r=>r.split==='train'), check=invoiceRows.filter(r=>r.split==='validation')
  let b=0,w=0
  const path=[]
  const loss=rows=>rows.reduce((s,{x,y})=>s+Math.log1p(Math.exp((y?-1:1)*(b+w*x))),0)/rows.length
  for(let i=0;i<=steps;i++){
    path.push([loss(train),loss(check)])
    if(i===steps)break
    let db=0,dw=0
    for(const {x,y} of train){
      const error=logistic(x,b,w)-y
      db+=error; dw+=error*x
    }
    b-=rate*db/train.length
    w-=rate*dw/train.length
    if(Math.abs(b)<1e-14)b=0
  }
  const scores={tp:0,fp:0,fn:0,tn:0}
  for(const {x,y} of check){
    const signal=logistic(x,b,w)>=threshold
    scores[signal?(y?'tp':'fp'):(y?'fn':'tn')]++
  }
  return {b,w,train_loss:path[steps][0],validation_loss:path[steps][1],...scores,path}
}
function fitChart(history){
  const last=history.length-1, horizon=Math.max(10,Math.ceil(last/10)*10)
  const x=i=>48+460*i/horizon,y=v=>172-145*(v-.5)/.4
  const grid=[.5,.6,.7,.8,.9].map(v=>`<path d="M48 ${y(v)}H508" stroke="var(--line)"/><text x="39" text-anchor="end" y="${y(v)+5}">${String(v).replace('.',',')}</text>`).join('')
  const marks=Array.from({length:6},(_,i)=>i*horizon/5).map(v=>`<text text-anchor="middle" x="${x(v)}" y="195">${v}</text>`).join('')
  const series=['var(--accent)','var(--validation)'].map((stroke,j)=>{
    const points=history.map((p,i)=>x(i)+','+y(p[j])).join(' ')
    return `<polyline points="${points}" stroke="${stroke}" ${j?'stroke-dasharray="7 4"':''} fill="none" stroke-width="3" stroke-linejoin="round"/>
    <circle cx="${x(last)}" cy="${y(history[last][j])}" r="${j?3.5:5}" fill="${stroke}"/>`
  }).join('')
  return `<svg viewBox="0 0 536 225" role="img" aria-label="Средняя логарифмическая потеря на обучающей и проверочной выборках по шагам. Конечные значения приведены над графиком."><g fill="var(--soft)" font-size="16">${grid}${marks}<text x="278" y="220" text-anchor="middle">Шаг обучения</text></g>${series}</svg>`
}
function showFit(){
  const steps=+$('#fitSteps').value,rate=+$('#fitRate').value/10,threshold=+$('#fitCut').value/100
  const f=(v,k=4)=>v.toFixed(k).replace('.',',')
  const m=fitInvoices(steps,rate,threshold)
  $('#fitRate').setAttribute('aria-valuetext',f(rate,1))
  $('#fitCut').setAttribute('aria-valuetext',f(threshold,2))
  $('#fitStepName').textContent=steps
  $('#fitRateName').textContent=f(rate,1)
  $('#fitCutName').textContent=f(threshold,2)
  $('#fitTrain').textContent=f(m.train_loss)
  $('#fitVal').textContent=f(m.validation_loss)
  $('#lossPlot').innerHTML=fitChart(m.path)
  $('#fitWeights').textContent='b = '+f(m.b)+'   ·   w = '+f(m.w)
  $('#fitProbs').innerHTML=Array.from({length:5},(_,day)=>{
    const p=logistic(day-2,m.b,m.w),on=p>=threshold
    return `<div class="fitCell ${on?'signal':''}"><small>День ${day}</small><b>${f(p,3)}</b><span>${on?'Сигнал':'Тихо'}</span></div>`
  }).join('')
  $('#fitVerdict').textContent=`Из 10 проверочных счетов правильно отмечено расхождений — ${m.tp}, ложных тревог — ${m.fp}, пропусков — ${m.fn}, верных решений без тревоги — ${m.tn}. Штраф за решения равен ${m.fp} + 5 × ${m.fn} = ${m.fp+5*m.fn}.`
  $('#fitInfo').textContent=!steps?'Вес пока нулевой. Все прогнозы одинаковы.':
    m.validation_loss>m.path[0][1]?'По сравнению с началом потеря на обучающих счетах снизилась, а на проверочных выросла. Присмотритесь к двум счетам за четвёртый день.':
    'На этих настройках по сравнению с началом обе потери уменьшились. Проверьте, сохранится ли результат после следующего шага.'
  $('#fitCommand').textContent=`python data_labs/fit.py --steps ${steps} --rate ${rate} --threshold ${threshold}`
  $('#fitAdvance').disabled=steps>=100
}
function setFit(steps,reset=false){
  if(reset){$('#fitCut').value=50;$('#fitRate').value=10}
  $('#fitSteps').value=steps
  showFit()
}
function invoiceLab(){
  return `<section class="fitLab" id="training" aria-labelledby="fitTitle">
    <div class="kicker">Вычислительный опыт · 20 счетов</div>
    <h3 id="fitTitle">Когда остановить обучение?</h3>
    <p>Проверьте первый шаг при скорости 1. Сравните его с десятым. На каком шаге средняя логарифмическая потеря на проверочных счетах впервые начинает расти?</p>
    <div class="fitLegend"><span>Обучение <b id="fitTrain"></b></span><span>Проверка <b id="fitVal"></b></span></div>
    <div id="lossPlot"></div>
    <div class="fitParams">
      <label>Шагов <b id="fitStepName"></b><input type="range" min="0" max="100" step="1" value="0" id="fitSteps" oninput="showFit()"></label>
      <label>Скорость <b id="fitRateName"></b><input type="range" min="1" max="20" value="10" id="fitRate" oninput="showFit()"></label>
      <label>Порог <b id="fitCutName"></b><input type="range" min="0" max="100" value="50" id="fitCut" oninput="showFit()"></label>
    </div>
    <div class="line"><button class="btn" id="fitAdvance" onclick="setFit(+$('#fitSteps').value+1)">Шаг +1</button>
     <button class="btn alt" onclick="setFit(10)">10 шагов</button><button class="btn alt" onclick="setFit(0,true)">Сбросить</button></div>
    <div aria-live="polite"><p id="fitWeights"></p><div id="fitProbs"></div>
    <p>Сигнал возникает, если вероятность не ниже порога до округления. За ложную тревогу начисляется один балл, за пропуск — пять.</p>
    <p id="fitVerdict"></p><strong id="fitInfo"></strong></div>
    <details><summary>Посмотреть данные и повторить в Python</summary>
      <p>Две цифры в каждой ячейке обозначают метки двух разных счетов. При объединении двух выборок вопрос о проверке на новых данных потеряет смысл.</p>
      <table class="labTable"><thead><tr><th>День</th><th>Обучение</th><th>Проверка</th></tr></thead><tbody>
      ${Array.from({length:5},(_,d)=>`<tr><td>${d}</td>${['train','validation'].map(g=>'<td>'+invoiceRows.filter(row=>row.split===g&&row.x===d-2).map(row=>row.y).join(', ')+'</td>').join('')}</tr>`).join('')}</tbody></table>
      <p>Из папки с файлом check.py запустите команду для текущих настроек. Сравните вес, обе потери и четыре числа в матрице ошибок. Измените только порог. Что осталось прежним?</p>
      <pre><code id="fitCommand"></code></pre>
      ${showfiles(['data_labs/invoices.csv','data_labs/fit.py'])}
    </details>
  </section>`
}
