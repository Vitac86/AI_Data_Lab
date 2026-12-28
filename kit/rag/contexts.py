"""Три сопоставимых промпта по A9 для семинара 9. Нет запросов к серверу."""
import argparse
import sys
sys.dont_write_bytecode = True
if __package__:
    from . import lab
else:
    import lab


def prompts():
    """Меняется только контекст. Номера вариантов существуют лишь в выводе для человека."""
    passages = lab.paragraphs(lab.HERE / 'docs')
    cases = lab.decode_json((lab.HERE / 'cases.json').read_text(encoding='utf-8-sig'))
    lab.validate_cases(cases, passages)
    case = next((item for item in cases if item['id'] == 'A9'), None)
    if not case or len(case["gold"]) != 2:
        raise ValueError('Ожидается исходный вопрос A9 с двумя обязательными адресами.')
    question = case['q']
    one = lab.Search(passages).retrieve(question, k=1)
    if not one or one[0][1].ref not in case['gold']:
        raise ValueError('Условия опыта изменились. Проверьте комплект документов и ранжирование.')
    # Сохраним общий фрагмент на том же месте. Балл не передаётся модели.
    extra = [(0.0, p) for p in passages if p.ref in case['gold'] and p.ref != one[0][1].ref]
    return tuple(lab.SYSTEM + '\n' + lab.context(question, hits) for hits in ([], one, one + extra))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--variant', type=int, choices=(1, 2, 3), help='показать только один промпт')
    variant = args.parse_args().variant
    try:
        for i, prompt in enumerate(prompts(), 1):
            if variant is None:
                print(f'\n===== Вариант {i} =====')
            if variant in (None, i):
                print(prompt)
    except (OSError, ValueError) as error:
        sys.exit(f'Подготовка остановлена. {error}')
