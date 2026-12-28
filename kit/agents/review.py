"""Глава 11. Контролируемое сравнение двух способов проверки черновика."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re
import sys
import workflow
from plans import post, CHAT

CANDIDATES = {
    # (число сделок, число минут). Итоговые отношения пересчитываются отдельно.
    "clean-1": (72, 240), "clean-2": (72, 240),
    "unit-1": (72, 4), "unit-2": (72, 14400),
    "revision-1": (78, 240), "revision-2": (96, 300),
    "zero-1": (72, 230), "zero-2": (72, 230),
}
RULE = ("Рассмотрите сводки сделок по двум ценным бумагам. Для каждой пары day, symbol выберите "
        "строку с наибольшим номером revision, затем оставьте только строки со status=ok "
        "даже при нуле сделок. Вычислите две суммы по всей отобранной таблице — сумму trades и сумму minutes. "
        'Верните единственный JSON {"trades":целое,"minutes":целое}.')
SCHEMA = {"type":"object", "required":["trades","minutes"],"additionalProperties":False,
          "properties":{k:{"type":"integer"} for k in ("trades","minutes")}}

def parse_numbers(raw):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("Повторный ключ")
        return dict(pairs)
    obj=json.loads(raw,object_pairs_hook=unique)
    if type(obj) is not dict or set(obj)!={"trades","minutes"} or any(type(x) is not int for x in obj.values()):
        raise ValueError("Нарушена схема")
    if obj["trades"]<0 or obj["minutes"]<=0:
        raise ValueError("Недопустимые итоги")
    return obj["trades"],obj["minutes"]

def task(ids, seed):
    trials=[(k,arm) for k in ids for arm in ("blind","shown")]
    random.Random(seed).shuffle(trials)
    for k,arm in trials:
        draft=CANDIDATES[k]
        lead=("Черновик другого автора мог содержать ошибку. "
              f"Число сделок — {draft[0]}, суммарное время наблюдения — {draft[1]} мин.\n") if arm=="shown" else ""
        yield k,arm,lead+RULE+"\n"+Path(__file__).with_name("trades.csv").read_text(encoding="utf-8-sig")

def run(ids,seed,model=None,ask=post):
    truth=workflow.run(trace=False)["суммы"]
    if truth!=(72,240):
        raise ValueError("Для этой серии нужен исходный набор")
    if model is not None and (not re.fullmatch(r"[a-zA-Z0-9._/-]+(?::[a-zA-Z0-9._-]+)?",model)
                              or "cloud" in model.lower()):
        raise ValueError("Выберите локальную модель")
    for item,arm,prompt in task(ids,seed):
        # Идентификаторы ошибок и эталоны не попадают в контекст модели.
        draft=CANDIDATES[item]
        req={"model":model, "messages":[{"role":"user","content":prompt}],
             "format":SCHEMA,"stream":False,"options":{"temperature":0,"num_ctx":4096}}
        record=dict(item=item,arm=arm,model=model or "DEMO",seed=seed,
                    draft=draft,truth=truth,prompt=prompt)
        try:
            if model:
                response=ask(CHAT,req)
                if response.get("done") is not True or response.get("done_reason")=="length":
                    raise ValueError("Неполный ответ")
                raw=response["message"]["content"]
            else:
                # Только демонстрация системы учёта. Никаких предсказаний реальной модели.
                pair=draft if arm=="shown" and item in {"revision-1","zero-1"} else truth
                raw=json.dumps(dict(trades=pair[0],minutes=pair[1]))
            record["raw"]=raw
            got=parse_numbers(raw)
            record.update(exact=got==truth, agreed=got==draft,
                          decision_ok=(got==draft)==(draft==truth))
        except (ValueError,TypeError,KeyError,AttributeError,OSError) as exc:
            record["failure"]=str(exc)
        yield record

def report(rows):
    for arm in ("blind","shown"):
        part=[r for r in rows if r["arm"]==arm]
        good=[r for r in part if "failure" not in r]
        print(arm,"| попыток",len(part),"| точных сумм",sum(r["exact"] for r in good),
              "| верных решений о черновике",sum(r["decision_ok"] for r in good),
              "| технических сбоев",len(part)-len(good))
    pairs={}
    for r in rows:
        pairs.setdefault(r["item"],{})[r["arm"]]=r.get("exact")
    print("Точность (blind, shown), None обозначает сбой",
          Counter((p["blind"],p["shown"]) for p in pairs.values()))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",help="Установленная локальная модель Ollama, иначе учебная имитация")
    parser.add_argument("--all",action="store_true",help="8 черновиков × 2 условия вместо одной пары")
    parser.add_argument("--seed",type=int,default=17,help="Перемешивание порядка запусков, без влияния на модель")
    parser.add_argument("--out",type=Path,help="Новый журнал JSONL. Существующий файл не заменяется")
    args=parser.parse_args()
    ids=list(CANDIDATES) if args.all else ["revision-1"]
    print(f"Модель {args.model}" if args.model else "DEMO · искусственные ответы, модель не вызывается")
    if args.model and not args.out:
        parser.error("Укажите --out для сохранения исходных ответов")
    stream=args.out.open("x",encoding="utf-8") if args.out else None
    rows=[]
    try:
        for record in run(ids,args.seed,args.model):
            rows.append(record)
            if stream:
                print(json.dumps(record,ensure_ascii=False),file=stream,flush=True)
            print(record["item"],record["arm"],record.get("failure",record.get("raw","")),flush=True)
    finally:
        if stream:
            stream.close()
    report(rows)
    if any("failure" in r for r in rows):
        sys.exit("Есть технические сбои. Проверьте журнал, модель и доступность Ollama.")

if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError) as e:
        sys.exit(str(e))

