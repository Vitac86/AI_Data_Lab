from pathlib import Path
from playwright.sync_api import sync_playwright
import json, os, sys, zipfile, subprocess

os.chdir(Path(__file__).resolve().parents[1])
Path("build").mkdir(exist_ok=True)
url = Path("output/AI_Data_Lab.html").resolve().as_uri()
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
    page = br.new_page(viewport={"width": 1380, "height": 920}, accept_downloads=True)
    bad = []
    page.on("pageerror", lambda e: bad.append(("error", str(e))))
    page.on(
        "console",
        lambda msg: bad.append(("console", msg.text)) if msg.type == "error" else None,
    )
    page.on(
        "request",
        lambda r: (
            bad.append(("request", r.url[:100])) if r.url.startswith("http") else None
        ),
    )
    page.set_default_timeout(8000)
    page.goto(url)
    page.wait_for_selector(".hero")

    def go(s):
        page.evaluate("m=>{history.replaceState(null,'','#'+m);route()}", s)

    def test(s):
        assert page.evaluate(s), s

    page.locator(".hero a.btn").click()
    page.wait_for_selector("#tryWeight")
    test("mode==='intro' && introCount()===0 && pct()===0")
    page.locator("#tryWeight input").focus()
    page.keyboard.press("ArrowRight")
    test("$('#weightOut').innerText.includes('Общая ошибка · 0 мин')")
    go("intro/2")
    page.locator("#flipPrice").check()
    test("$('#vectorOut').textContent.includes('260 ₽')")
    page.locator("#flipQty").check()
    test("$('#vectorOut').textContent.includes('310 ₽')")
    go("intro/3")
    for j, val in enumerate([310, 340, 300, 290]):
        page.locator("#matrixDemo button[data-mx-row]").nth(j).click()
        assert page.locator("#mxResult").inner_text() == f"{val} ₽"
        test(
            f"$('#matrixDemo tr.mxOn').dataset.mxQty==='{j//2}' && $$('#matrixDemo td.mxOn').every(c=>c.dataset.mxPrice==='{j%2}')"
        )
    go("intro/4")
    page.locator("#tryToken button").last.click()
    test("$('#tryToken .demoOut').textContent.includes('(5, 9)')")
    go("intro/5")
    page.locator("#tryAttention button").nth(1).click()
    test("$('#tryAttention .demoOut').textContent.includes('(0.12, 0.88)')")
    go("intro/6")
    page.locator(".pickWord").nth(1).click()
    page.locator(".pickWord").first.click()
    test(
        "$('#wordOut').textContent.includes('24%') && $('#wordOut').textContent.includes('не подтверждено')"
    )
    page.locator("#wordAgain").click()
    test("$$('.pickWord').length===3")
    for n, keys in enumerate([[1, 2], [0, 1], [2, 0], [1, 2], [1, 0], [2, 0]], 1):
        go(f"intro/{n}")
        for j, k in enumerate(keys):
            page.locator(f"#ic{j}{k}").click()
        test("introDone(state.intro.last-1)")
    page.reload()
    page.wait_for_selector("#introCheck")
    test("introCount()===6 && pct()===0")
    page.locator(".end .btn").click()
    page.wait_for_selector(".goals")
    for term, unit in [("Авторегрессионная модель", 6), ("Трансформер", 5)]:
        page.locator(f'article [data-term^="{term}"]').first.click()
        page.wait_for_selector("dialog[open] .dictionaryCard")
        assert (
            page.locator(".dictionaryCard a").get_attribute("href") == f"#intro/{unit}"
        )
        page.keyboard.press("Escape")
    text = page.locator("main article").text_content()
    page.locator(".termHelp input").uncheck()
    test("!state.tips && !$('.termWord')")
    page.locator(".termHelp input").check()
    test("state.tips && !!$('.termWord')")
    assert text == page.locator("main article").text_content()
    page.locator(".end .step input").check()
    page.locator(".tabs a").nth(1).click()
    page.locator(".chatHelp summary").click()
    test("$('.chatHelp .prose').textContent.includes('basics/facts_A.txt')")
    page.locator("#facts").fill("ДН?Д?Н")
    page.locator(".work button").click()
    assert "Все шесть" in page.locator("#result").inner_text()
    page.locator(".desk textarea").fill("Проверка <script> страшно?")
    page.locator(".end .step input").check()
    page.locator(".end a").click()
    page.wait_for_selector("#quiz")
    page.locator("#q0a0").click()
    page.evaluate("active.quiz.forEach((q,i)=>answer(i,q.correct))")
    test("done(1) && total()===1")
    page.reload()
    page.wait_for_selector("#quiz")
    test("done(1) && state.items[1].note.includes('<script>')")
    go("home")
    with page.expect_download() as e:
        page.locator(".hero button").click()
    e.value.save_as("build/download.zip")
    with zipfile.ZipFile("build/download.zip") as ar:
        assert ar.testzip() == None
        ar.extractall("build/unpack")
    page.locator(".tool").click()
    page.locator("#find").fill("RRF")
    assert page.locator("#hits a").count() > 0
    # Wait until the search result has rendered before simulating the next route.
    hit = page.locator("#hits a").first
    target = hit.get_attribute("href")
    page.evaluate(
        "window.addEventListener('hashchange',()=>window.searchComplete=true,{once:true})"
    )
    hit.click()
    page.wait_for_function(
        "h => window.searchComplete && location.hash === h", arg=target
    )
    go("c3/lab")
    page.locator("#jsonDemo").fill(
        Path("kit/basics/expected_A.json").read_text(encoding="utf-8")
    )
    page.locator(".work button").click()
    result = page.locator("#result").inner_text()
    assert "Четыре поля" in result, result
    for wrong in [
        '{"units":25,'
        + Path("kit/basics/expected_A.json").read_text(encoding="utf-8").strip()[1:],
        '{"request_id":"K-00","units":7.0,"contact":null,"event_date":null}',
        '{"request_id":"K-34","units":9,"contact":null,"event_date":"0000-03-19"}',
    ]:
        page.locator("#jsonDemo").fill(wrong)
        page.locator(".work button").click()
        test("$('#result').textContent.includes('нарушена')")
    go("c7/lab")
    page.locator(".work .copy").nth(3).click()
    test("$('#retrieved').children.length===0")
    page.locator(".work .copy").first.click()
    test("contextOut.includes('pickup.md#1')&&contextOut.includes('\\n')")
    page.locator(".work .copy").last.click()
    page.locator(".sheet .copy").click()
    go("c4/files")
    page.locator(".fil").first.click()
    page.wait_for_selector("dialog[open]")
    page.keyboard.press("Escape")
    page.locator('button[title="Сменить тему"]').click()
    test("state.night")
    page.locator('button[title="Размер текста лекций"]').click()
    test("state.size===19")
    go("c1/read")
    page.locator(".contents summary").click()
    page.locator(".contents button").last.click()
    page.locator(".jumpbar button").click()
    test("!!$('main article + details').open")
    page.locator(".tabs a").nth(3).click()
    page.wait_for_selector("#proof")
    page.locator("#evaluate").click()
    test("!!$('#taskmsg').textContent")
    page.locator("#calc0").fill("10")
    page.locator("#calc1").fill("410")
    page.locator("#proof").fill("Тест <img onerror=alert()> б")
    page.locator("#evaluate").click()
    test("hitTask(1,state.tasks[0].first).join(',')==='true,false'")
    page.locator("#calc1").fill("400,00")
    page.locator("#evaluate").click()
    for j in range(3):
        page.locator("#analysis input").nth(j).check()
    page.reload()
    page.wait_for_selector("#analysis")
    test(
        "taskDone(1)&&fullCount()===1&&state.tasks[0].first.values[1]==='410'&&!$('#analysis img')"
    )
    test(
        "normalize({...state,tasks:undefined}).items[1].lab && !normalize({...state,tasks:undefined}).tasks[0].checked"
    )
    go("notes")
    test(
        "normalize({...state,intro:undefined,tips:undefined}).intro.answers[0][0]===-1 && normalize({...state,intro:undefined,tips:undefined}).tips"
    )
    with page.expect_download() as e:
        page.locator(".panel .btn").first.click()
    e.value.save_as("build/progress.json")
    page.evaluate("state=fresh();save();route()")
    page.on("dialog", lambda d: d.accept())
    old = json.loads(Path("build/progress.json").read_text(encoding="utf-8"))
    del old["intro"], old["tips"]
    page.locator("#importer").set_input_files(
        {
            "name": "progress-1.1.json",
            "mimeType": "application/json",
            "buffer": json.dumps(old).encode("utf-8"),
        }
    )
    page.wait_for_function("done(1)")
    test(
        "introCount()===0 && state.tips && taskDone(1) && state.items[1].note.includes('<script>')"
    )
    page.locator("#importer").set_input_files("build/progress.json")
    page.wait_for_function("done(1) && introCount()===6")
    test("introCount()===6 && state.tips")
    test("taskDone(1)&&state.tasks[0].first.values[1]==='410'")
    with page.expect_download() as e:
        page.locator(".panel .btn").nth(2).click()
    e.value.save_as("build/notes.md")
    assert "410" in Path("build/notes.md").read_text(encoding="utf-8")
    answers = [
        [10, 400],
        [69.23, 18],
        [1560, 4.68],
        [60, 65],
        [2100, 1200],
        [184, -8],
        [66.67, 0.5],
        [0.53, 0.58],
        [50, 66.67],
        [80, 63],
        [18, 14],
        [3.13, 2.33],
    ]
    for j, xy in enumerate(answers, 1):
        go("c" + str(j) + "/task")
        page.evaluate(
            'xy=>{editTask(0,String(xy[0]).replace(".",","));editTask(1,String(xy[1]));editTask(2,"Вычисления и объяснение");evaluateTask();for(let i=0;i<3;i++)markTask(i,true);route()}',
            xy,
        )
        test("taskDone(cur)")
    test("fullCount()===12")
    go("project")
    test("$('#finished').disabled")
    for i, v in enumerate([15, 20, 20, 25, 20]):
        page.locator(".rub input").nth(i).fill(str(v))
    page.locator("#finished").check()
    test("state.project&&$('#points').innerText.includes('100 / 100')")
    go("books/terms")
    page.locator(".search").fill("аналогичного_слова_нет")
    test("!$('#missing').hidden")
    for w in [1380, 390, 320]:
        page.set_viewport_size(dict(width=w, height=810))
        for section in [
            "home",
            "setup",
            "chat",
            *[f"intro/{i}" for i in range(1, 7)],
            "books",
            "books/external",
            "books/terms",
            "notes",
            "project",
        ] + [
            "c" + str(i) + "/" + tab
            for i in range(1, 13)
            for tab in ["read", "lab", "refs", "quiz", "task", "files"]
        ]:
            go(section)
            if section.endswith("/read"):
                test("!!$('main article .termWord')")
                test(
                    "active.refs.every((r,i)=>$$('main a.source').some(a=>a.textContent==='['+(i+1)+']'&&a.getAttribute('href')===r.url))"
                )
                test(
                    "$$('main article h2').length===$$('.contents button').length&&$$('.contents button').length>0"
                )
            if section.endswith("/refs"):
                test(
                    "active.refs.every((r,i)=>$$('main .ref a')[i].textContent.startsWith('['+(i+1)+']'))"
                )
            if section.endswith("/task"):
                test("taskDone(cur)&&$$('#analysis .reason.right').length===2")
            if section.endswith("/lab"):
                test("!!$('.chatHelp .prose')")
                page.locator(".chatHelp summary").click()
                test("!!$('#result')")
                page.evaluate("calculate(cur)")
            if section.endswith("/quiz"):
                page.evaluate("active.quiz.forEach((q,i)=>answer(i,q.correct))")
                test("status(cur)===3")
            if w == 390 and section in ["c2/quiz", "project", "c8/lab", "c1/task"]:
                page.screenshot(path="build/x" + section.replace("/", "_") + ".png")
            if page.evaluate(
                "document.documentElement.scrollWidth>window.innerWidth+2"
            ):
                bad.append(("overflow", section, w))
            if page.evaluate("!!document.querySelector('main script,main iframe')"):
                bad.append(("bad markup", section))
        print("checked", w, flush=True)
    if bad:
        print(str(bad)[:1600])
    assert not bad
    print("UI OK", flush=True)
    br.close()
subprocess.run(
    [sys.executable, "-X", "utf8", "build/unpack/AI_Practice/check.py"], check=True
)
