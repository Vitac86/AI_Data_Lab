// В каждой строке A один портфель. В каждом столбце B один день.
const mxHoldings = [[2, 1, 3], [1, 4, 0]];
const mxPrices = [[100, 110], [50, 45], [20, 25]];
const mxSecurities = ['X', 'Y', 'Z'];

function mxPairs(i, j) {
  return mxHoldings[i].map((units, k) => ({
    name: mxSecurities[k], units, price: mxPrices[k][j], value: units * mxPrices[k][j]
  }));
}

function mxTotal(pairs) {
  return pairs.reduce((sum, pair) => sum + pair.value, 0);
}

function mxBreakdown(i, j) {
  const pairs = mxPairs(i, j);
  return `<h3>Портфель ${i+1} · День ${j+1}</h3>
    <p>Берём строку ${i+1} из A и столбец ${j+1} из B. Для каждой бумаги умножаем количество на цену.</p>
    <div class="mxPairs">${pairs.map(p => `
      <div class="mxPair">
        <b>${p.name}</b>
        <span><span class="mxQty">${p.units}</span> × <span class="mxPrice">${p.price}</span> = <strong>${p.value} ₽</strong></span>
      </div>`).join('')}
    </div>
    <p class="mxSum">Складываем три суммы</p>
    <div class="mxFormula">${pairs.map(p => p.value).join(' + ')} = <strong id="mxResult">${mxTotal(pairs)} ₽</strong></div>`;
}

function mxSelect(button) {
  const root = button.closest('#matrixDemo');
  const i = Number(button.dataset.mxRow);
  const j = Number(button.dataset.mxCol);
  root.querySelectorAll('[data-mx-qty]').forEach(row =>
    row.classList.toggle('mxOn', Number(row.dataset.mxQty) === i));
  root.querySelectorAll('[data-mx-price]').forEach(cell =>
    cell.classList.toggle('mxOn', Number(cell.dataset.mxPrice) === j));
  root.querySelectorAll('button[data-mx-row]').forEach(cell =>
    cell.setAttribute('aria-pressed', String(cell === button)));
  root.querySelector('.mxBreakdown').innerHTML = mxBreakdown(i, j);
}

function matrixDemo() {
  const days = mxPrices[0].map((_, j) => 'День ' + (j+1));
  const result = mxHoldings.map((row, i) => days.map((_, j) => mxTotal(mxPairs(i, j))));
  function table(letter, title, labels, columns, rows) {
    const isPrice = letter === 'B';
    const isResult = letter === 'C';
    const col = j => isPrice ? `data-mx-price="${j}" class="${j===0?'mxOn':''}"` : '';
    return `<table class="mxTable mx${letter}">
      <caption><b>${letter}</b> ${title}<small>${rows.length} × ${columns.length}</small></caption>
      <thead><tr><td></td>${columns.map((name, j) =>
        `<th scope="col" ${col(j)}>${name}</th>`).join('')}</tr></thead>
      <tbody>${rows.map((row, i) => `<tr ${letter === 'A' ? `data-mx-qty="${i}" class="${i===0?'mxOn':''}"` : ''}>
        <th scope="row">${labels[i]}</th>
        ${row.map((v, j) => `<td ${col(j)}>${isResult ?
          `<button type="button" data-mx-row="${i}" data-mx-col="${j}"
            aria-label="${labels[i]}, ${days[j]}, ${v} ₽. Показать расчёт"
            aria-pressed="${i===0 && j===0}" aria-controls="mxSteps"
            onclick="mxSelect(this)">${v}</button>` : v}</td>`).join('')}
      </tr>`).join('')}</tbody>
    </table>`;
  }
  const portfolios = mxHoldings.map((_, i) => 'Портфель ' + (i+1));
  return `<section class="mxLab" id="matrixDemo" aria-labelledby="mxTitle">
    <div class="kicker">Умножение матриц</div>
    <h3 id="mxTitle">Сколько стоит портфель?</h3>
    <p class="mxHint">Нажмите на любое число в матрице C. Подсветка покажет, из какой строки A и какого столбца B оно получено.</p>
    <div class="mxGrid">
      ${table('A', 'Количество, шт.', portfolios, mxSecurities, mxHoldings)}
      <span class="mxOp" aria-hidden="true">×</span>
      ${table('B', 'Цена, ₽ за шт.', mxSecurities, days, mxPrices)}
      <span class="mxOp" aria-hidden="true">=</span>
      ${table('C', 'Стоимость, ₽', portfolios, days, result)}
    </div>
    <div class="mxBreakdown" id="mxSteps" aria-live="polite" aria-atomic="true">${mxBreakdown(0, 0)}</div>
  </section>`;
}
