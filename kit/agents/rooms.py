"""Лабораторная 10. Учебный API только на 127.0.0.1. Данные вымышлены."""
import argparse, re
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError

URL = "http://127.0.0.1:8765/rooms"
CHAT = "http://127.0.0.1:11434/api/chat"
QUESTION = "Подберите самый дешёвый зал на час для 12 человек с экраном. Укажите цену и зал."
ROOMS = [
    dict(room="Лён", seats=8, screen=True, rub=450),
    dict(room="Маяк", seats=12, screen=False, rub=600),
    dict(room="Ива", seats=12, screen=True, rub=850),
    dict(room="Порт", seats=24, screen=True, rub=1350),
]
TOOL = {"type":"function", "function":{
    "name":"find_rooms","description":"Доступные залы с ценой в рублях за час. Только поиск.",
    "parameters":{"type":"object","properties":{
        "people":{"type":"integer","minimum":1,"maximum":100},
        "screen":{"type":"boolean","description":"Требуется ли экран"}},
        "required":["people","screen"],"additionalProperties":False}}}

def strict_json(data):
    def pairs(xs):
        if len(xs)!=len(dict(xs)):
            raise ValueError("Повторный ключ в JSON")
        return dict(xs)
    def invalid(x):
        raise ValueError("Недопустимая числовая константа")
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)

def search(args):
    if type(args) is not dict or set(args) != {"people", "screen"}:
        raise ValueError("Нужны ровно people и screen")
    if type(args["people"]) is not int or not 1 <= args["people"] <= 100:
        raise ValueError("people — целое число от 1 до 100")
    if type(args["screen"]) is not bool:
        raise ValueError("screen — булево значение")
    return sorted([r for r in ROOMS if r["seats"] >= args["people"]
                   and (not args["screen"] or r["screen"])], key=lambda r:(r["rub"],r["room"]))

def dispatch(call, via_http=False):
    if type(call) is not dict or call.get("name") != "find_rooms":
        raise ValueError("Неизвестный инструмент")
    args = call.get("arguments")
    direct = search(args)
    if via_http:
        result = post(URL,args)
        if result != {"rooms":direct}:
            raise ValueError("Учебный сервер вернул неожиданные данные")
    return {"rooms":direct} if not via_http else result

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
        if self.path != "/rooms":
            self.send_error(404)
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Ожидается application/json")
            n=int(self.headers.get("Content-Length",0))
            if not 0 < n <= 2048:
                raise ValueError("Размер сообщения от 1 до 2048 байт")
            body, status = {"rooms":search(strict_json(self.rfile.read(n)))},200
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
    messages=[{"role":"system","content":"Один раз вызови find_rooms для поиска. Затем коротко ответь на русском, опираясь на результаты. Бронь невозможна."},
              {"role":"user","content":question}]
    for step in range(2):
        payload={"model":model,"messages":messages,"stream":False,"options":{"temperature":0}}
        if step==0:
            payload["tools"]=[TOOL]
        reply=ask(CHAT,payload)
        if reply.get("done") is not True or reply.get("done_reason")=="length":
            raise ValueError("Модель не завершила ответ")
        msg=reply["message"]
        calls=msg.get("tool_calls") or []
        if step==0 and isinstance(calls,list) and len(calls)==1:
            fn=calls[0]["function"]
            print("Запрос модели",display(fn))
            result=dispatch(fn,via_http)
            print("Наблюдение",display(result))
            messages.extend([msg,{"role":"tool","tool_name":fn["name"],"content":display(result)}])
        elif step==1 and not calls and msg.get("content","").strip():
            return msg["content"]
        else:
            raise ValueError("Модель нарушила порядок вызовов. Сверьте поддержку tools и аргументы.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve",action="store_true",help="запустить локальный учебный сервер")
    parser.add_argument("--http",action="store_true",help="обратиться к запущенному серверу")
    parser.add_argument("--model",help="имя уже установленной локальной модели Ollama с tools")
    parser.add_argument("--question",default=QUESTION,help="вопрос для модели")
    parser.add_argument("--people",type=int,default=12,help="число мест для прямого вызова")
    parser.add_argument("--no-screen",action="store_true",help="разрешить залы без экрана")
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
              {"name":"find_rooms","arguments":{"people":a.people,"screen":not a.no_screen}})
        print("Передано вручную" if a.manual else "Прямой вызов без модели",display(call))
        print(display(dispatch(call,a.http)))

if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Сервер остановлен.")
    except (OSError,URLError,KeyError,ValueError,TypeError,AttributeError,IndexError) as e:
        raise SystemExit(f"Остановка. Проверьте аргументы, локальный сервер и модель. {e}")
