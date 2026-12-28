"""Учебные проверки с подменой HTTP-клиента. Запустите python basics/test_lab.py."""
import contextlib
import importlib.util
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('basics_lab', Path(__file__).with_name('lab.py'))
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class Checks(unittest.TestCase):
    def setUp(self):
        self.ok = lab.parse(lab.read(lab.ROOT / 'expected_A.json'))
        self.buf = io.StringIO()

    def test_labels(self):
        with contextlib.redirect_stdout(self.buf):
            lab.check_facts('Д н ? Д ? Н')
        self.assertIn('6 из 6', self.buf.getvalue())
        with self.assertRaises(ValueError):
            lab.check_facts('ДН')

    def test_triage(self):
        for flags in itertools.product('ДН?', repeat=3):
            decision, note = lab.triage(' '.join(flags).lower())
            self.assertEqual(decision, int(all(f == 'Д' for f in flags)))
            if '?' in flags:
                self.assertIn('Уточнить', note)
        for bad in ('ДД', 'ДА?', 'DDD', 'Д?Д?'):
            with self.assertRaises(ValueError):
                lab.triage(bad)

    def test_scores(self):
        for split, labels in lab.GOLD.items():
            items = lab.parse(lab.read(lab.ROOT / f'{split}.json'))
            self.assertEqual(items.keys(), labels.keys())
            self.assertEqual(lab.score(labels, split)['F1'], 1)
        for tag, loss, f1 in [('A', 9, 0.4444), ('B', 1, 0.8571)]:
            pred = lab.parse(lab.read(lab.ROOT / f'sample_{tag}.json'))
            metrics = lab.score(pred, 'holdout')
            self.assertEqual((metrics['loss'], metrics['F1']), (loss, f1))
        metrics = lab.score(dict.fromkeys(lab.GOLD['holdout'], 0), 'holdout')
        self.assertEqual((metrics['loss'], metrics['precision']), (15, 0))
        # Полный перебор 64 и 4096 бинарных прогнозов. Независимо вычисляем
        # F1 через пересечение множеств, а стоимость — по разностям множеств.
        for split, labels in lab.GOLD.items():
            positive = {k for k, v in labels.items() if v}
            for bits in itertools.product((0, 1), repeat=len(labels)):
                pred = dict(zip(labels, bits))
                alarm = {k for k, v in pred.items() if v}
                metrics = lab.score(pred, split)
                self.assertEqual(sum(metrics[x] for x in ('TP','FP','FN','TN')), len(labels))
                cost = len(alarm - positive) + 5 * len(positive - alarm)
                self.assertEqual(metrics['loss'], cost)
                self.assertEqual(lab.paired(pred, labels, split)['delta_loss'], cost)
                f1 = 2 * len(positive & alarm) / (len(positive) + len(alarm))
                self.assertEqual(metrics['F1'], round(f1, 4))

    def test_paired(self):
        a, b = [lab.parse(lab.read(lab.ROOT / f'sample_{v}.json')) for v in ('A','B')]
        pair = lab.paired(a, b, 'holdout')
        self.assertEqual(pair['delta_loss'], 8)
        self.assertEqual(pair['mean_delta'], 0.6667)
        self.assertEqual(pair['only_second'], ['t01', 't03', 't10', 't11'])
        self.assertEqual(pair['only_first'], [])
        self.assertEqual(pair['both_wrong'], ['t04'])
        self.assertEqual(len(pair['both_correct']), 7)
        self.assertEqual(pair['delta_by_id']['t10'], 5)
        self.assertEqual(lab.paired(b, a, 'holdout')['delta_loss'], -8)
        with self.assertRaises(ValueError):
            lab.paired(a, {}, 'holdout')

    def test_ablation(self):
        for split in lab.GOLD:
            full = lab.make_prompt('B', split).splitlines()
            reduced = lab.make_prompt('R', split).splitlines()
            self.assertTrue(full[1].startswith('Примеры.'))
            self.assertEqual(reduced, full[:1] + full[2:])

    def test_malformed_predictions(self):
        for obj in ({}, {'d1': 0}, [], {**lab.GOLD['dev'], 'd1': True}, {**lab.GOLD['dev'], 'd1': 1.0}):
            with self.assertRaises(ValueError):
                lab.score(obj, 'dev')

    def test_bad_json(self):
        for text in ('{"a":1,"a":0}', '{"v":NaN}', '{"v":Infinity}', 'ответ {}',
                     '{"v":1e309}', '{"v":-1e309}', '{"x":{"a":1,"a":0}}'):
            with self.assertRaises(ValueError):
                lab.parse(text)
        self.assertEqual(lab.parse('1.5e2'), 150.0)

    def test_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'data.json'
            path.write_bytes(b' ' * (lab.LIMIT + 1))
            with self.assertRaises(ValueError):
                lab.read(path)
            path.write_bytes(b'\xef\xbb\xbf{}')
            self.assertEqual(lab.read(path), '{}')
            path.write_bytes('\u00a0{}'.encode('utf-8'))
            with self.assertRaises(ValueError):
                lab.parse(lab.read(path))

    def test_schema_and_value(self):
        for patch_fields in [
            {'amount_rub': True}, {'amount_rub': 0}, {'amount_rub': 1.0}, {'amount_rub': '5'}, {'amount_rub': 1000001},
            {'request_id': 'K-1'}, {'submitted_on': '2027-02-29'}, {'submitted_on': '20270404'},
            {'account_code': ' '}, {'extra': 1}
        ]:
            with self.assertRaises(ValueError):
                lab.validate({**self.ok, **patch_fields})
        with self.assertRaises(ValueError):
            lab.validate({k:v for k,v in self.ok.items() if k != 'account_code'})
        with contextlib.redirect_stdout(self.buf):
            for case in ('A','B'):
                gold = lab.parse(lab.read(lab.ROOT / f'expected_{case}.json'))
                lab.compare(gold, case)
                schema, messages = lab.messages(case)
                self.assertEqual(set(schema['required']), set(gold))
                note = messages[1]['content']
                self.assertEqual(note, lab.read(lab.ROOT / f'withdrawal_{case}.txt'))
                self.assertIn(gold['request_id'], note)
                self.assertIn(f"{gold['amount_rub']} рублей", note)
            bad = lab.parse(lab.read(lab.ROOT / 'bad.json'))
            lab.validate(bad)
            self.assertEqual(bad, {**self.ok, 'amount_rub': 15000})
            with self.assertRaisesRegex(ValueError, 'amount_rub'):
                lab.compare(bad, 'A')

    def test_mock_http(self):
        with patch.object(lab.http.client, 'HTTPConnection') as fake, contextlib.redirect_stdout(self.buf):
            conn = fake.return_value
            response = conn.getresponse.return_value
            response.status = 200
            envelope = {'message': {'content': json.dumps(self.ok)}, 'done': True,
                        'prompt_eval_count': 123, 'eval_count': 20}
            response.read.return_value = json.dumps(envelope).encode('utf-8')
            self.assertEqual(lab.infer('A', 'qwen2.5:3b'), self.ok)
            fake.assert_called_once_with('127.0.0.1', 11434, timeout=120)
            method, route, body, headers = conn.request.call_args.args
            self.assertEqual((method, route, headers['Content-Type']), ('POST','/api/chat','application/json'))
            request = json.loads(body)
            self.assertIs(request['stream'], False)
            self.assertEqual(request['format'], lab.messages('A')[0])
            self.assertIn('123', self.buf.getvalue())
            self.assertTrue(conn.close.called)
            for fields in ({'done_reason':'length'}, {'done_reason':'error'},
                           {'error':'upstream error'}, {'done':1},
                           {'message':{'content':'{"v":1,"v":0}'}}):
                response.read.return_value = json.dumps({**envelope, **fields}).encode('utf-8')
                with self.assertRaises(ValueError):
                    lab.infer('A', 'qwen2.5:3b')
            for status, body in [(404, b'{}'), (200, b'{"done":false}'), (200, b'{"done":true}'),
                                 (200, b'{"done":true,"done_reason":"length"}'),
                                 (200, b'{}' * lab.LIMIT)]:
                response.status = status
                response.read.return_value = body
                with self.assertRaises(ValueError):
                    lab.infer('B', 'qwen2.5:3b')

    def test_no_cloud_tag(self):
        with patch.object(lab.http.client, 'HTTPConnection') as fake, self.assertRaises(ValueError):
            lab.infer('A', 'example:cloud')
        fake.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
