"""Автономные проверки. Выполните python project/test_compare.py из корня практикума."""
import contextlib
import csv
from decimal import Decimal
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('project_compare', Path(__file__).with_name('compare.py'))
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.raw = list(compare.demo())
        self.cases = compare.validate(self.raw)
        self.rows = compare.select(self.cases)
        self.costs = compare.fees(*(Decimal(v) for v in (5, 1, 1)))

    def test_primary_metrics(self):
        a, b = [compare.score(self.rows, name, self.costs) for name in ('A', 'B')]
        self.assertEqual((a['loss'], b['loss']), (12, 10))
        self.assertEqual((a['coverage'], b['coverage']), (4/12, 11/12))
        self.assertEqual((a['risk'], b['risk']), (1/4, 2/11))
        self.assertEqual(a['counts'], dict(correct=3, wrong=1, miss=6, technical=1, refuse_ok=1))

    def test_no_answers(self):
        rows = [dict(r, A='technical', first_error_A='сеть') for r in self.raw]
        res = compare.score(compare.select(compare.validate(rows)), 'A', self.costs)
        self.assertEqual((res['coverage'], res['risk'], res['loss']), (0, None, 12))

    def test_paired(self):
        groups, changes = compare.paired(self.rows, self.costs)
        self.assertEqual([len(x) for x in groups.values()], [3, 1, 7, 1])
        self.assertEqual([k for k, d in changes.items() if d < 0], ['К03'])
        self.assertEqual(sum(changes.values()), 2)
        self.assertEqual(changes['К11'], 0)

    def test_double_and_tie(self):
        for penalty, result in [(5, 'B'), (7, 'ничья'), (10, 'A')]:
            _, changes = compare.paired(self.rows, compare.fees(Decimal(penalty), Decimal(1), Decimal(1)))
            self.assertEqual(compare.winner(sum(changes.values())), result)

    def test_repeated_replacement(self):
        cases = compare.validate(reversed(self.raw))
        for run, diff in [('1', 2), ('2', 7), ('3', 1)]:
            selected = compare.select(cases, run)
            self.assertEqual(len(selected), 12)
            self.assertEqual(len({r['case_id'] for r in selected}), 12)
            self.assertEqual(sum(compare.paired(selected, self.costs)[1].values()), diff)

    def test_bad_ids_and_runs(self):
        for field, value in [('case_id', ''), ('case_id', 'строка\nдва'), ('run_id', '0'),
                             ('run_id', '4'), ('answerable', 'true')]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                compare.validate([dict(self.raw[0], **{field:value}), *self.raw[1:]])
        with self.assertRaises(ValueError):
            compare.validate([*self.raw, self.raw[0]])

    def test_design_requirements(self):
        for rows in ([r for r in self.raw if r['case_id'] != 'К10'],
                     [r for r in self.raw if r['case_id'] != 'К01' or r['run_id'] == '1'],
                     self.raw[1:], self.raw[:-1],
                     [dict(r, answerable='1') if r['case_id'] == 'К11' else r for r in self.raw]):
            with self.assertRaises(ValueError):
                compare.validate(rows)

    def test_inconsistent_key(self):
        self.raw[1].update(answerable='0', A='refuse_ok', B='refuse_ok',
                           first_error_A='', first_error_B='')
        with self.assertRaisesRegex(ValueError, 'между прогонами'):
            compare.validate(self.raw)

    def test_verdict_and_error_stage(self):
        for index, fields in [(0, {'B':''}), (0, {'A':'refuse_ok'}), (-1, {'A':'correct'}),
                              (-1, {'B':'miss', 'first_error_B':'поиск'}), (0, {'B':'technical'}),
                              (0, {'first_error_A':'сбой'}), (0, {'A':'wrong'})]:
            rows = self.raw.copy()
            rows[index] = dict(rows[index], **fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                compare.validate(rows)

    def test_prices(self):
        self.assertEqual(compare.price('0,05'), Decimal('0.05'))
        self.assertEqual(compare.price('0'), Decimal(0))
        for x in ('NaN', 'inf', '-1', '1e500', '1.0000001', '0.1.1', ''):
            with self.assertRaises(compare.argparse.ArgumentTypeError):
                compare.price(x)

    def test_template_and_csv(self):
        template = Path(__file__).with_name('paired_template.csv')
        blank = list(compare.read_csv(template))
        self.assertEqual(len(blank), 18)
        with self.assertRaises(ValueError):
            compare.validate(blank)
        for row, ref in zip(blank, self.raw):
            for field in compare.FIELDS[3:]:
                row[field] = ref[field]
        self.assertEqual(compare.validate(blank), self.cases)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'ошибка.csv'
            for data in ('', 'case_id,A,B', ','.join(compare.FIELDS)+'\n1,2'):
                path.write_text(data, encoding='utf-8')
                with self.assertRaises(ValueError):
                    list(compare.read_csv(path))

    def test_cli_and_unicode_path(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'протокол испытаний.csv'
            with path.open('w', encoding='utf-8-sig', newline='') as dst:
                w = csv.DictWriter(dst, fieldnames=compare.FIELDS)
                w.writeheader()
                w.writerows(self.raw)
            for args in [['--file', str(path)], ['--demo']]:
                output = io.StringIO()
                with patch.object(sys, 'argv', ['compare.py', *args]), contextlib.redirect_stdout(output):
                    compare.main()
                self.assertIn('A=12 B=10', output.getvalue())
                self.assertIn('A=17 B=20', output.getvalue())
                self.assertIn('смена исхода 2/3', output.getvalue())


if __name__ == '__main__':
    unittest.main(verbosity=2)
