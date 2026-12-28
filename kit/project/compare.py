"""Сравнение двух вариантов по ручной разметке закрытого набора. См. PROTOCOL.md."""
import argparse
import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re

FIELDS = ['case_id', 'run_id', 'answerable', 'A', 'B', 'first_error_A', 'first_error_B']
OUTCOMES = ('correct', 'wrong', 'miss', 'refuse_ok', 'technical')
GOOD = {'correct', 'refuse_ok'}
ALLOWED = {'1': {'correct', 'wrong', 'miss', 'technical'},
           '0': {'refuse_ok', 'wrong', 'technical'}}


def read_csv(path):
    with Path(path).open('r', newline='', encoding='utf-8-sig') as source:
        reader = csv.reader(source, strict=True)
        if next(reader, None) != FIELDS:
            raise ValueError('Ожидался заголовок ' + ','.join(FIELDS))
        for row in reader:
            if not row:
                continue
            if len(row) != len(FIELDS):
                raise ValueError(f'Строка {reader.line_num}. Число столбцов должно быть {len(FIELDS)}.')
            yield dict(zip(FIELDS, map(str.strip, row)))


def validate(rows):
    """Индексируем по ID и номеру прогона, не полагаясь на порядок строк."""
    cases = {}
    seen = {}
    for row in rows:
        key, run, known = row['case_id'], row['run_id'], row['answerable']
        prefix = f'{key!r}, прогон {run!r}. '
        if not key or any(not c.isprintable() for c in key):
            raise ValueError(prefix + 'Нужен непустой ID без управляющих символов.')
        if run not in ('1', '2', '3') or known not in ALLOWED:
            raise ValueError(prefix + 'Ожидались run_id из 1, 2, 3 и answerable из 0, 1.')
        if seen.setdefault(key, known) != known:
            raise ValueError(prefix + 'Доступность ответа меняется между прогонами.')
        runs = cases.setdefault(key, {})
        if run in runs:
            raise ValueError(prefix + 'Дублируется пара case_id и run_id.')
        for name in ('A', 'B'):
            code = row[name]
            if code not in ALLOWED[known]:
                raise ValueError(prefix + f'Недопустимый исход {name}={code!r} при answerable={known}.')
            if bool(row['first_error_' + name]) != (code not in GOOD):
                raise ValueError(prefix + f'Для {name} первый сбой нужен только при wrong, miss или technical.')
        runs[run] = row
    if len(cases) < 12:
        raise ValueError('Нужно хотя бы 12 разных контрольных заданий.')
    if list(seen.values()).count('0') < 2:
        raise ValueError('Нужно хотя бы два разных задания без ответа.')
    for key, runs in cases.items():
        if set(runs) not in ({'1'}, {'1', '2', '3'}):
            raise ValueError(f'{key!r}. Нужен основной прогон 1 или полный комплект 1, 2, 3.')
    if sum(len(runs) == 3 for runs in cases.values()) < 3:
        raise ValueError('Нужно хотя бы три задания с двумя дополнительными парными повторами.')
    return cases


def demo():
    """Вымышленные вердикты для проверки арифметики. Реальных запусков моделей нет."""
    main = [('correct', 'correct'), ('miss', 'correct'), ('correct', 'wrong'),
            ('miss', 'correct'), ('miss', 'correct'), ('miss', 'correct'),
            ('miss', 'correct'), ('technical', 'correct'), ('miss', 'correct'),
            ('correct', 'correct'), ('wrong', 'wrong'), ('refuse_ok', 'refuse_ok')]
    repeats = {1: [('wrong', 'correct'), ('correct', 'correct')],
               3: [('correct', 'correct'), ('correct', 'wrong')],
               12: [('refuse_ok', 'wrong'), ('refuse_ok', 'technical')]}
    errors = {'miss': 'поиск', 'wrong': 'обоснование', 'technical': 'соединение'}
    for idx, pair in enumerate(main, 1):
        for run, (a, b) in enumerate([pair, *repeats.get(idx, [])], 1):
            values = [f'К{idx:02}', str(run), str(int(idx <= 10)), a, b,
                      errors.get(a, ''), errors.get(b, '')]
            yield dict(zip(FIELDS, values))


def price(text):
    text = text.strip().replace(',', '.')
    if not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,6})?', text):
        raise argparse.ArgumentTypeError('Нужна неотрицательная цена до 12 цифр и до 6 знаков после запятой.')
    return Decimal(text)


def fees(wrong, miss, technical):
    return {'correct': Decimal(0), 'refuse_ok': Decimal(0), 'wrong': wrong,
            'miss': miss, 'technical': technical}


def select(cases, run='1'):
    """Заменяем повторяемые строки по одному разу, сохраняя исходный размер набора."""
    return [runs.get(run, runs['1']) for runs in cases.values()]


def score(rows, name, costs):
    tally = Counter(row[name] for row in rows)
    given = tally['correct'] + tally['wrong']
    return dict(counts={k: tally[k] for k in OUTCOMES},
                coverage=given / len(rows), risk=tally['wrong'] / given if given else None,
                loss=sum(costs[row[name]] for row in rows))


def paired(rows, costs):
    labels = {(True, True): 'Оба успешны', (True, False): 'Успех только A',
              (False, True): 'Успех только B', (False, False): 'Оба неуспешны'}
    groups = {label: [] for label in labels.values()}
    changes = {}
    for row in rows:
        a, b = row['A'], row['B']
        key = row['case_id']
        group = labels[a in GOOD, b in GOOD]
        groups[group].append(key)
        changes[key] = costs[a] - costs[b]
    return groups, changes


def ids(keys):
    return ', '.join(keys) or '—'


def winner(delta):
    return 'B' if delta > 0 else 'A' if delta < 0 else 'ничья'


def report(cases, costs):
    main = select(cases)
    repeats = {key: runs for key, runs in cases.items() if len(runs) == 3}
    print('Основных пар', len(main), '• без ответа', sum(r['answerable'] == '0' for r in main),
          '• заданий с повторами', len(repeats))
    for name in ('A', 'B'):
        stats = score(main, name, costs)
        risk = 'не определён' if stats['risk'] is None else f"{stats['risk']:.2%}"
        print(name, ' '.join(f'{k}={v}' for k, v in stats['counts'].items()),
              f"• покрытие {stats['coverage']:.2%} • условный риск {risk}")
    groups, _ = paired(main, costs)
    for title, keys in groups.items():
        print(title, len(keys), '•', ids(keys))
    print('Пары с ошибкой. В скобках указан первый сбой.')
    for row in main:
        if row['A'] in GOOD and row['B'] in GOOD:
            continue
        print(row['case_id'], *(f"{v}={row[v]} ({row['first_error_'+v] or '—'})" for v in ('A','B')))
    print('Повторные прогоны 1 → 2 → 3')
    for key, runs in repeats.items():
        print(key, *(v + ' ' + ' → '.join(runs[r][v] for r in '123') for v in ('A', 'B')))
    for name in ('A', 'B'):
        changed = [key for key, runs in repeats.items() if len({r[name] for r in runs.values()}) > 1]
        print(name, 'смена исхода', f'{len(changed)}/{len(repeats)}', '•', ids(changed))
    for factor in (1, 2):
        schedule = {**costs, 'wrong': factor * costs['wrong']}
        print('\nШтрафы', *(f'{k}={schedule[k]}' for k in ('wrong','miss','technical')))
        _, changes = paired(main, schedule)
        print('Регрессии B по потерям', ids(k for k, d in changes.items() if d < 0))
        print('Улучшения B по потерям', ids(k for k, d in changes.items() if d > 0))
        print('Ненулевые разности A−B', ids(f'{k} ({d:+})' for k, d in changes.items() if d))
        for run in '123':
            rows = select(cases, run)
            a, b = [score(rows, v, schedule)['loss'] for v in ('A', 'B')]
            label = 'Основной прогон' if run == '1' else f'Замена на прогон {run}'
            print(f'{label} • потери A={a} B={b} • A−B={a-b} • выбор {winner(a-b)}')
    print('\nСравнение описывает выбранные вопросы. Повторы не увеличивают число заданий.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--demo', action='store_true', help='проверить расчёт на вымышленных исходах')
    source.add_argument('--file', type=Path, help='сводная таблица по образцу paired_template.csv')
    for name, value in [('wrong', 5), ('miss', 1), ('technical', 1)]:
        parser.add_argument('--' + name, type=price, default=Decimal(value),
                            help=f'цена {name}, по умолчанию {value}')
    args = parser.parse_args()
    try:
        cases = validate(demo() if args.demo else read_csv(args.file))
        print('Учебная демонстрация на вымышленных исходах.' if args.demo else f'Файл {args.file}')
        report(cases, fees(args.wrong, args.miss, args.technical))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
