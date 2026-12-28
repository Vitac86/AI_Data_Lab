"""Запускайте после собственной попытки. Расчёт для фиксированных учебных данных."""
import csv
from collections import defaultdict
from pathlib import Path
from fractions import Fraction
from statistics import mean

rows=defaultdict(dict)
with Path(__file__).with_name('use.csv').open(encoding='utf-8-sig', newline='') as f:
    for row in csv.DictReader(f):
        portfolio=row['portfolio']
        week=int(row['week'])
        limit,ordered,executed=(int(row[k]) for k in ['limit_k_rub','ordered_k_rub','executed_k_rub'])
        if week in rows[portfolio] or not (0 <= executed <= ordered <= limit and limit>0):
            raise ValueError(f'Проверьте входные данные. {portfolio}, неделя {week}')
        rows[portfolio][week]=(limit,ordered,executed)
if set(rows)!={'Север','Юг'}:
    raise ValueError('Неверный список портфелей')
for portfolio,obs in rows.items():
    if set(obs)!=set(range(1,5)):
        raise ValueError('Проверьте полноту периода')
    d,b,n=map(sum,zip(*obs.values()))
    ratio=Fraction(n,d)
    print(portfolio, n, '/', d, 'тыс. ₽', f'{float(ratio):.1%}', 'Рассмотрение' if ratio>=Fraction(3,4) else 'Ниже порога')
    print('Среднее недельных долей',format(mean(u/a for a,_,u in obs.values()),'.2%'),
          'Сумма поданных заявок / сумма лимитов',format(b/d,'.1%'))
