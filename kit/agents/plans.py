"""Лабораторная 10. Учебный API только на 127.0.0.1. Данные вымышлены."""
import argparse, re
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError

URL = "http://127.0.0.1:8765/plans"
CHAT = "http://127.0.0.1:11434/api/chat"
QUESTION = "Найдите самый дешёвый тариф учёта портфеля для 12 сделок в месяц с выгрузкой в CSV. Укажите название и плату за месяц."
PLANS = [
    dict(plan="Лён", limit=8, csv=True, rub=450),
    dict(plan="Маяк", limit=12, csv=False, rub=600),
    dict(plan="Ива", limit=12, csv=True, rub=850),
    dict(plan="Порт", limit=24, csv=True, rub=1350),
]
TOOL = {"type":"function", "function":{
    "name":"find_plans","description":"Поиск тарифов учёта портфеля. limit — максимум сделок за месяц, rub — фиксированная плата в рублях за месяц. Только чтение.",
    "parameters":{"type":"object","properties":{
        "trades":{"type":"integer","description":"Число сделок за месяц","minimum":1,"maximum":100},
        "csv":{"type":"boolean","description":"Обязательна ли выгрузка в CSV"}},
        "required":["trades","csv"],"additionalProperties":False}}}

def strict_json(data):
    def pairs(xs):
        if len(xs)!=len(dict(xs)):
            raise ValueError("Повторный ключ в JSON")
        return dict(xs)
    def invalid(x):
        raise ValueError("Недопустимая числовая константа")
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)

def search(args):
    if type(args) is not dict or set(args) != {"trades", "csv"}:
        raise ValueError("Нужны ровно trades и csv")
    if type(args["trades"]) is not int or not 1 <= args["trades"] <= 100:
        raise ValueError("trades — целое число от 1 до 100")
    if type(args["csv"]) is not bool:
        raise ValueError("csv — булево значение")
    return sorted([r for r in PLANS if r["limit"] >= args["trades"]
                   and (not args["csv"] or r["csv"])], key=lambda r:(r["rub"],r["plan"]))

def dispatch(call, via_http=False):
    if type(call) is not dict or call.get("name") != "find_plans":
        raise ValueError("Неизвестный инструмент")
    args = call.get("arguments")
    direct = search(args)
    if via_http:
        result = post(URL,args)
        if result != {"plans":direct}:
            raise ValueError("Учебный сервер вернул неожиданные данные")
    return {"plans":direct} if not via_http else result

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def post(url,body):
    req=Request(url,json.dumps(body,ensure_ascii=False).encode(),{"Content-Type":"application/json"})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req, timeout=120 if url==CHAT else 4) as res:
        raw=res.read(1000001)
        if len(raw)>1000000:
            raise ValueError("Превышен размер учебного ответа")
        return strict_json(raw)

class Service(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/plans":
            self.send_error(404)
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Ожидается application/json")
            n=int(self.headers.get("Content-Length",0))
            if not 0 < n <= 2048:
                raise ValueError("Размер сообщения от 1 до 2048 байт")
            body, status = {"plans":search(strict_json(self.rfile.read(n)))},200
        except ValueError as exc:
            body, status = {"error":str(exc)},400
        raw=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

def display(x):
    return json.dumps(x,ensure_ascii=False)

def agent(model,via_http=False,ask=post,question=QUESTION):
    if not re.fullmatch(r"[a-zA-Z0-9._/-]+(?::[a-zA-Z0-9._-]+)?",model) or "cloud" in model.lower():
        raise ValueError("Выберите установленную локальную модель")
    messages=[{"role":"system","content":"Один раз вызови find_plans для поиска. Затем коротко ответь на русском, опираясь на результаты. Подключение тарифов недоступно."},
              {"role":"user","content":question}]
    for step in range(2):
        payload={"model":model,"messages":messages,"stream":False,"options":{"temperature":0}}
        if step==0:
            payload["tools"]=[TOOL]
        reply=ask(CHAT,payload)
        if reply.get("done") is not True or reply.get("done_reason")=="length":
            raise ValueError("Модель не завершила ответ")
        msg=reply["message"]
        trades=msg.get("tool_calls") or []
        if step==0 and isinstance(trades,list) and len(trades)==1:
            fn=trades[0]["function"]
            print("Запрос модели",display(fn))
            result=dispatch(fn,via_http)
            print("Наблюдение",display(result))
            messages.extend([msg,{"role":"tool","tool_name":fn["name"],"content":display(result)}])
        elif step==1 and not trades and msg.get("content","").strip():
            return msg["content"]
        else:
            raise ValueError("Модель нарушила порядок вызовов. Сверьте поддержку tools и аргументы.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve",action="store_true",help="запустить локальный учебный сервер")
    parser.add_argument("--http",action="store_true",help="обратиться к запущенному серверу")
    parser.add_argument("--model",help="имя уже установленной локальной модели Ollama с tools")
    parser.add_argument("--question",default=QUESTION,help="вопрос для модели")
    parser.add_argument("--trades",type=int,default=12,help="число сделок за месяц для прямого вызова")
    parser.add_argument("--no-csv",action="store_true",help="разрешить тарифы без выгрузки в CSV")
    parser.add_argument("--manual",action="store_true",help="вставить вызов из чата одной строкой")
    a=parser.parse_args()
    if a.serve:
        with HTTPServer(("127.0.0.1",8765),Service) as server:
            print("Учебный POST",URL,"• остановка Ctrl+C",flush=True)
            server.serve_forever()
    elif a.model:
        print("Ответ модели",agent(a.model,a.http,question=a.question))
    else:
        call=(strict_json(input("Вставьте JSON с name и arguments > ")) if a.manual else
              {"name":"find_plans","arguments":{"trades":a.trades,"csv":not a.no_csv}})
        print("Передано вручную" if a.manual else "Прямой вызов без модели",display(call))
        print(display(dispatch(call,a.http)))

if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Сервер остановлен.")
    except (OSError,URLError,KeyError,ValueError,TypeError,AttributeError,IndexError) as e:
        raise SystemExit(f"Остановка. Проверьте аргументы, локальный сервер и модель. {e}")
