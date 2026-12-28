"""Запускайте после собственной попытки. Расчёт для фиксированных учебных данных."""
import csv
from collections import defaultdict
from pathlib import Path
from fractions import Fraction
from statistics import mean

rows=defaultdict(dict)
with Path(__file__).with_name('use.csv').open(encoding='utf-8-sig', newline='') as f:
    for row in csv.DictReader(f):
        hall=row['hall']
        week=int(row['week'])
        avail,book,used=(int(row[k]) for k in ['available_hours','booked_hours','attended_hours'])
        if week in rows[hall] or not (0 <= used <= book <= avail and avail>0):
            raise ValueError(f'Проверьте входные данные. {hall}, неделя {week}')
        rows[hall][week]=(avail,book,used)
if set(rows)!={'Север','Юг'}:
    raise ValueError('Неверный список залов')
for hall,obs in rows.items():
    if set(obs)!=set(range(1,5)):
        raise ValueError('Проверьте полноту периода')
    d,b,n=map(sum,zip(*obs.values()))
    ratio=Fraction(n,d)
    print(hall, n, '/', d, f'{float(ratio):.1%}', 'Рассмотрение' if ratio>=Fraction(3,4) else 'Ниже порога')
    print('Для сравнения. Среднее недельных долей',format(mean(u/a for a,_,u in obs.values()),'.1%'),
          'Доля часов бронирования',format(b/d,'.1%'))
