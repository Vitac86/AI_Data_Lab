"""Лабораторная 11. Учебные данные о сделках с двумя вымышленными бумагами."""
import argparse, csv
from pathlib import Path
from graphlib import TopologicalSorter

def load():
    with Path(__file__).with_name("trades.csv").open(encoding="utf-8-sig",newline="") as f:
        return [{**r, **{k:int(r[k]) for k in ("day","minutes","trades","revision")}} for r in csv.DictReader(f)]

def clean(rows):
    latest={}
    seen=set()
    for r in rows:
        key=r["day"],r["symbol"]
        if r["status"] not in {"ok","invalid"} or r["revision"]<1 or r["day"]<1 or not r["symbol"].strip():
            raise ValueError("Неверные статус, ключ или номер версии")
        if (key,r["revision"]) in seen:
            raise ValueError("Совпали номера версий")
        seen.add((key,r["revision"]))
        if key not in latest or latest[key]["revision"]<r["revision"]:
            latest[key]=r
    return [r for r in latest.values() if r["status"]=="ok"]

def metrics(rows):
    if not rows or any(r["minutes"]<=0 or r["trades"]<0 for r in rows):
        raise ValueError("Нужны положительные интервалы и неотрицательные счётчики")
    return sum(r["trades"] for r in rows),sum(r["minutes"] for r in rows)

def verify(summary, rows):
    # Для фиксированного учебного набора числа сверены отдельно по бумагам.
    controls={"A":(36,120),"B":(36,120)}
    observed={k:metrics([r for r in rows if r["symbol"]==k])
              for k in {r["symbol"] for r in rows}}
    if summary!=(36+36,120+120) or observed!=controls:
        raise ValueError("Контрольный итог не сошёлся с ручной сверкой по бумагам")
    return True

def run(fault="", trace=True):
    jobs={
        "загрузка":((), load),
        "отбор":(("загрузка",),lambda rows: rows if fault=="raw" else clean(rows)),
        "суммы":(("отбор",),metrics),
        "проверка":(("суммы","отбор"),verify),
        "качество":(("загрузка","отбор"),lambda src,rows:f"Использовано {len(rows)} из {len(src)} строк."),
        "вывод":(("суммы","проверка","качество"),lambda m,ok,q:
                  f"{q} Число сделок — {m[0]}. Время наблюдения по обеим бумагам в сумме — {m[1]} мин. "
                  f"Среднее число сделок за час наблюдения за одной бумагой — {60*m[0]/m[1]:.2f}.")}
    if fault=="cycle":
        jobs["загрузка"]=(("вывод",),load)
    result={}
    for name in TopologicalSorter({k:v[0] for k,v in jobs.items()}).static_order():
        deps,fn=jobs[name]
        result[name]=fn(*(result[d] for d in deps))
        if trace:
            output=result[name] if not isinstance(result[name],list) else f"{len(result[name])} строк"
            print(f"{name:10} | {output}")
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault",choices=["raw","cycle"],default="")
    try:
        run(parser.parse_args().fault)
    except ValueError as e:
        raise SystemExit(f"Публикация заблокирована. {e}")
