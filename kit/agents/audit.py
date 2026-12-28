"""Лабораторная 12. Условные ответы двух систем. Сравнение на одних вопросах."""
import argparse, json, math
from pathlib import Path
KEY=["90","7","нет","да","да","да","да",None,None,None,None,None]
SAMPLES={"A":["90","7","да","да","да","да","да","2","500",None,None,None],
         "B":["90","7",None,"да","да","да",None,None,None,None,None,None]}

def score(values,loss=5):
    if type(loss) not in (int,float) or not math.isfinite(loss) or loss<0:
        raise ValueError("Нужен конечный неотрицательный штраф")
    if not isinstance(values,list) or len(values)!=len(KEY):
        raise ValueError("Нужен массив из 12 ответов")
    tally={"correct":0,"wrong":0,"miss":0,"refuse_ok":0}
    by_id={}
    for i,(ref,ans) in enumerate(zip(KEY,values),1):
        if ans is not None and (not isinstance(ans,str) or not ans.strip()):
            raise ValueError("Нужны непустые строки или null")
        if ans is not None:
            ans=ans.strip().casefold()
            if (i<=2 and not (ans.isascii() and ans.isdigit())) or (i in range(3,8) and ans not in {"да","нет"}):
                raise ValueError(f"Вопрос {i:02}. Требуются цифры для 01–02, да или нет для 03–07, либо null")
        if ans is None:
            code="miss" if ref is not None else "refuse_ok"
        else:
            code="correct" if ans.strip().casefold()==ref else "wrong"
        tally[code]+=1
        by_id[f"{i:02}"]=code
    n=tally["correct"]+tally["wrong"]
    return dict(**tally,by_id=by_id,coverage=n/len(KEY),risk=tally["wrong"]/n if n else None,
                loss=tally["wrong"]*loss+tally["miss"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--loss",type=float,default=5,help="штраф за неверное утверждение")
    p.add_argument("--file",type=Path,help="JSON-массив строк и null")
    a=p.parse_args()
    if not math.isfinite(a.loss) or a.loss<0:
        p.error("Штраф не может быть отрицательным")
    try:
        cases={"student":json.loads(a.file.read_text(encoding="utf-8-sig"))} if a.file else SAMPLES
        for label,values in cases.items():
            print(label, json.dumps(score(values,a.loss)))
    except (ValueError,OSError) as exc:
        p.error(str(exc))
