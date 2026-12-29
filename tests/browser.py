from pathlib import Path
from playwright.sync_api import sync_playwright
import json, os, sys, zipfile, subprocess, tempfile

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

    # Fresh start, navigating across sections with no progress.
    test("$$('#side .ch').every(a=>a.hidden||!a.offsetWidth)")
    test(
        "$$('#side [aria-current=page]').length===1 && $('#side a[href=\"#home\"][aria-current]')!==null"
    )
    page.locator(".unitToggle").nth(2).click()
    test("$$('#side .ch').filter(a=>a.offsetWidth).length===3 && !$('#unit2').hidden")
    page.locator(".unitToggle").first.click()
    test("$('#unit2').hidden && !$('#unit0').hidden")
    page.locator("#unit0 a").first.click()
    page.wait_for_selector(".chapterTabs")
    test("state.study==='c1/read' && nextStudy()==='c1/read'")
    page.locator(".end .btn").click()
    page.wait_for_selector("#facts")
    test("state.items[1].read && !state.items[1].lab && stepCount()===1")
    page.locator(".end .btn").click()
    page.wait_for_selector("#quiz")
    test("state.items[1].lab && !done(1) && stepCount()===2")
    page.locator("#burger").click()
    test("$('#side').inert && state.reading && $('#layout').offsetWidth===innerWidth")
    page.reload()
    page.wait_for_selector("#quiz")
    test("$('#side').inert && state.reading")
    page.locator("#burger").click()
    test("!$('#side').inert && !state.reading")
    go("c3/lab")
    page.locator(".chatHelp summary").click()
    page.locator("#jsonDemo").fill("Сохранить при чтении справки")
    page.locator("#jsonDemo").evaluate("e=>e.scrollIntoView({block:'center'})")
    y = page.evaluate("window.scrollY")
    page.locator("#side a[href='#chat']").click()
    page.wait_for_selector(".guide")
    test("state.study==='c3/lab' && $('#side [aria-current=page]').hash==='#chat'")
    page.locator(".guideRag .line button").first.click()
    page.wait_for_selector("dialog[open] .work")
    test("contextOut.includes('sync.md#1') && $$('#retrieved .rhit').length===1")
    page.locator("dialog .work .tools button").nth(1).click()
    test("contextOut.includes('trading.txt#1') && $('#query').value.includes('E-17')")
    page.keyboard.press("Escape")
    test("state.study==='c3/lab' && !$('#modal').open")
    page.locator(".guideRag .line button").last.click()
    test(
        "$('#ollamaHelp details').open && $('#ollamaHelp').innerText.includes('qwen2.5:3b')"
    )
    page.locator("#ollamaHelp .btn").click()
    page.wait_for_selector("dialog[open]")
    test("$('#dialogTitle').textContent==='rag/README.md'")
    page.keyboard.press("Escape")
    page.locator(".ctas .continue").click()
    page.wait_for_selector("#jsonDemo")
    assert page.locator("#jsonDemo").input_value() == "Сохранить при чтении справки"
    test("$('.chatHelp').open")
    assert abs(page.evaluate("window.scrollY") - y) < 3
    page.locator(".chatHelp a[href='#chat/3']").click()
    page.wait_for_selector("#guideChapter")
    for n in range(1, 14):
        page.locator("#guideChapter").select_option(str(n))
        expected = "#project" if n == 13 else f"#c{n}/lab"
        assert page.locator("#guideLab").get_attribute("href") == expected
        test("$('#guideBody').innerText.trim().length>80")
    go("c9/refs")
    go("c4/files")
    go("setup/plan")
    test("nextStudy()==='c3/lab' && state.last===3")
    go("intro/4")
    go("chat")
    test("$('.ctas .continue').hash==='#intro/4'")
    go("c5/task")
    page.locator("#proof").fill("Ход решения")
    go("home")
    test("$('.hero .continue').hash==='#c5/task'")
    go("notes")
    test("$('#noteSelect').value==='5' && $$('.desk textarea').length===1")
    page.locator("#noteSlot textarea").fill("Первая заметка")
    page.locator("#noteSelect").select_option("0")
    page.locator("#noteSlot textarea").fill("Проект")
    page.locator("#noteSelect").select_option("5")
    test(
        "$('#noteSlot textarea').value==='Первая заметка' && state.items[0].note==='Проект'"
    )
    # Drawer, keyboard boundaries, return focus and orientation changes.
    page.set_viewport_size(dict(width=390, height=807))
    go("c8/lab")
    test("$('#side').inert && !$('#layout').inert")
    page.locator("#burger").click()
    test(
        "!$('#side').inert && $('#layout').inert && document.activeElement.matches('#side .mobile')"
    )
    page.locator(".sidefoot a").focus()
    page.keyboard.press("Tab")
    test("document.activeElement.matches('#side a.brand')")
    page.keyboard.press("Shift+Tab")
    test("document.activeElement.matches('.sidefoot a')")
    page.keyboard.press("Escape")
    test(
        "$('#side').inert && document.activeElement.id==='burger' && !$('#layout').inert"
    )
    page.locator("#burger").click()
    page.locator(".unitToggle").last.click()
    page.locator("#unit3 a").last.click()
    page.wait_for_selector('#layout:not([inert]) .chapterTabs[aria-label="Глава 12"]')
    page.locator("#burger").click()
    page.set_viewport_size(dict(width=1366, height=768))
    page.wait_for_selector("#side:not([inert]) + #layout:not([inert])")
    for i in range(1, 13):
        go(f"c{i}")
        test("$('#side nav').scrollHeight<=$('#side nav').clientHeight+1")
    page.set_viewport_size(dict(width=1380, height=920))
    go("home")
    page.evaluate(
        "state=fresh();save();readingPlaces.clear();workDrafts.clear();route()"
    )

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
    page.wait_for_selector(".chapterTabs")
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
    test("done(1) && total()===1 && nextStudy()==='c1/task'")
    page.reload()
    page.wait_for_selector("#quiz")
    test("done(1) && state.items[1].note.includes('<script>')")
    go("home")
    with page.expect_download() as e:
        page.locator(".hero button").click()
    e.value.save_as("build/download.zip")
    with zipfile.ZipFile(
        "build/download.zip"
    ) as ar, tempfile.TemporaryDirectory() as temp:
        assert ar.testzip() is None
        expected = (
            Path("content/kit-files.txt").read_text(encoding="utf-8").splitlines()
        )
        assert sorted(ar.namelist()) == sorted(
            "AI_Practice/" + rel for rel in [*expected, "ABBREVIATIONS.md"]
        )
        reference = ar.read("AI_Practice/ABBREVIATIONS.md").decode("utf-8")
        assert (
            "True Positive" in reference
            and "Retrieval-Augmented Generation" in reference
        )
        for rel in expected:
            assert ar.read("AI_Practice/" + rel).decode("utf-8") == (
                Path("kit") / rel
            ).read_text(encoding="utf-8-sig"), rel
        ar.extractall(temp)
        subprocess.run(
            [sys.executable, "-X", "utf8", "check.py"],
            cwd=Path(temp) / "AI_Practice",
            check=True,
        )
    page.locator(".tool").click()
    page.locator("#find").fill("RRF")
    assert page.locator("#hits a").count() > 0
    # Wait until the search result has rendered before simulating the next route.
    hit = page.locator("#hits a").first
    target = hit.get_attribute("href")
    hit.click()
    page.wait_for_url(url + target)
    page.wait_for_selector(
        "main .chapterTabs, main .guide, main #refs, main #introCheck"
    )
    go("c3/lab")
    page.locator("#jsonDemo").fill(
        Path("kit/basics/expected_A.json").read_text(encoding="utf-8")
    )
    page.locator(".work button").click()
    result = page.locator("#result").inner_text()
    assert "Четыре поля" in result, result
    for wrong in [
        '{"amount_rub":25,'
        + Path("kit/basics/expected_A.json").read_text(encoding="utf-8").strip()[1:],
        '{"request_id":"LK-1000","amount_rub":7.0,"account_code":null,"submitted_on":null}',
        '{"request_id":"LK-1034","amount_rub":9,"account_code":null,"submitted_on":"0000-03-19"}',
    ]:
        page.locator("#jsonDemo").fill(wrong)
        page.locator(".work button").click()
        test("$('#result').textContent.includes('нарушена')")
    # Start directly from a chapter. Definitions must not rely on having read chapter 1.
    go("c2/read")
    for code, full in [
        ("TP", "True Positive"),
        ("FP", "False Positive"),
        ("FN", "False Negative"),
        ("TN", "True Negative"),
        ("FPR", "False Positive Rate"),
    ]:
        trigger = page.locator(f'main article button[data-term^="{code} ·"]').first
        assert full in trigger.get_attribute("title")
        trigger.click()
        assert page.locator(".dictionaryCard .fullName").inner_text() == full
        page.keyboard.press("Escape")
    assert (
        "TP = 3"
        in page.locator("main article table").filter(has_text="FN = 1").inner_text()
    )
    page.locator(".termHelp input").uncheck()
    page.locator(".shortHelp").click()
    test(
        "!$('.termWord') && $('#shortItems section h4').innerText.toLowerCase().includes('02')"
    )
    for term, expected in [
        ("TP", "True Positive"),
        ("false negative", "FN"),
        ("исс", "Information Statistics Server"),
        ("RRF", "Reciprocal Rank Fusion"),
        ("КПУР", "Клиент с повышенным уровнем риска"),
        ("QORT", "ARQA Technologies"),
        ("MCP", "Model Context Protocol"),
        ("BGE-M3", "BAAI General Embedding"),
    ]:
        page.locator("#shortQuery").fill(term)
        assert expected in page.locator(".shortEntry:visible").inner_text()
    page.locator("#shortQuery").fill("____неизвестно____")
    test("!$('#noShort').hidden")
    page.keyboard.press("Escape")
    page.locator(".termHelp input").check()
    go("c2/lab")
    test(
        "$('.sheet .prompt').textContent===active.prompt && !$('.sheet .prompt button')"
    )
    test(
        "$('#result').textContent.includes('0,667') && $('#result').textContent.includes('= 7.')"
    )
    go("c2/task")
    test("!!$('.exercise .prose .termWord')")
    go("c4/lab")
    page.locator("#s1").fill("70")
    test(
        "$('#compare').innerText.includes('Команда A · 81%') && $('#compare').innerText.includes('Команда B · 71%')"
    )
    go("c5/lab")
    test(
        "$('.sheet .prompt').innerText.includes('n_orders') && $('.chatHelp .prose').textContent.includes('withdrawals.py')"
    )
    test(
        "$('main article h2').textContent.includes('первый запрос') && $('main article').textContent.includes('Расследование вывода денег в QORT')"
    )
    page.get_by_role("button", name="Подключения и разбор ошибок").click()
    test("$('#dialogTitle').textContent==='CONNECTIONS.md'")
    page.keyboard.press("Escape")

    def ledger():
        return page.locator("#ledger td").evaluate_all(
            "cells => cells.map(c => Number(c.textContent.replaceAll(/\\s/g,'')))"
        )

    assert ledger() == [40000, 10000, 12000, 6000, 28000, 4000]
    page.locator("#s2").fill("1")
    assert ledger() == [20000, 10000, 6000, 3000, 14000, 7000]
    page.locator("#s2").fill("0")
    assert ledger() == [20000, 10000, 0, 0, 20000, 10000]
    page.locator("#s1").fill("1")
    assert ledger() == [10000, 10000, 0, 0, 10000, 10000]
    go("c6/lab")
    test("$('#result').textContent.includes('15 %') && $$('#rates tr').length===4")
    page.locator("#s1").fill("7")
    test("$('#result').textContent.includes('16 %')")
    page.locator("#noRate").check()
    test("$('#result').textContent.includes('Недостаточно данных')")
    page.locator("#noRate").uncheck()
    page.locator("#middleRisk").check()
    test("$('#result').textContent.includes('18 %')")
    page.locator("#s1").fill("0")
    test("$('#result').textContent.includes('нет подходящей строки')")
    go("c9/lab")
    test("contextOut.includes('roles.md#1') && contextOut.includes('ticket.md#1')")
    page.locator("#s1").fill("1")
    test("!contextOut.includes('roles.md#1') && contextOut.includes('ticket.md#1')")
    go("c10/lab")
    page.locator(".otherCase > summary").click()
    page.locator(".otherCase details summary").click()
    test("$('.otherCase details').innerText.includes('80 000')")

    def step(tool, key, expected):
        page.select_option("#agentTool", tool)
        page.select_option("#agentKey", label=key)
        page.click("#agentRun")
        assert expected in page.inner_text("#result"), page.inner_text("#result")

    step("cabinet", "LK-1043", "Отказ до вызова")
    test("!$('#agentTrace').children.length")
    step("cabinet", "LK-1042", "часть сведений")
    step("cabinet", "LK-1042", "Повтор отклонён")
    step("ledger", "LK-1042", "4 000")
    test("$('#agentRun').disabled && $('#agentTrace').children.length===2")
    page.select_option("#agentCase", "bank")
    step("ledger", "LK-1042", "часть сведений")
    step("cabinet", "LK-1042", "Передать человеку")
    page.select_option("#agentCase", "access")
    step("permissions", "Обзор", "Сначала")
    step("ticket", "Z-42", "часть сведений")
    go("c10/studies")
    go("c10/lab")
    test(
        "$('#agentCase').value==='access' && $('#agentTrace').children.length===1 && $('#agentTool').value==='ticket'"
    )
    step("permissions", "Обзор", "нельзя")
    page.click("#agentReset")
    test("!$('#agentRun').disabled && !$('#agentTrace').children.length")
    go("c7/lab")
    page.locator(".work .copy").nth(3).click()
    test("$('#retrieved').children.length===0")
    page.locator(".work .copy").first.click()
    test("contextOut.includes('sync.md#1')&&contextOut.includes('\\n')")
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
    del old["intro"], old["tips"], old["study"], old["reading"], old["studies"]
    page.locator("#importer").set_input_files(
        {
            "name": "progress-1.1.json",
            "mimeType": "application/json",
            "buffer": json.dumps(old).encode("utf-8"),
        }
    )
    page.get_by_text("Завершено 1 из 12 глав", exact=True).wait_for()
    test(
        "introCount()===0 && state.tips && taskDone(1) && state.items[1].note.includes('<script>')"
    )
    page.locator("#importer").set_input_files("build/progress.json")
    page.get_by_text("Введение в ИИ · 6/6", exact=True).wait_for()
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
        [3000, 500],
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
    # The same experiment runs in Python and in standalone HTML.
    go("c4/read")
    page.locator(".lectureTools .jumpbar button").first.click()
    test(
        "document.activeElement.id==='training' && $('#fitTrain').textContent==='0,6931'"
    )
    page.click("#fitAdvance")
    test("$('#fitWeights').textContent.includes('0,4000')")
    sys.path.insert(0, str(Path("kit").resolve()))
    from data_labs.fit import result as fit_result

    for args in [
        (0, 1, 0.5),
        (1, 1, 0.5),
        (10, 1, 0.5),
        (20, 0.2, 0.3),
        (100, 2, 0.8),
        (17, 0.1, 0),
        (23, 1.5, 1),
    ]:
        measured = page.evaluate("a=>fitInvoices(...a)", list(args))
        assert all(
            abs(measured[key] - value) < 1e-10
            for key, value in fit_result(*args).items()
        )
    page.locator("#fitSteps").fill("10")
    test(
        "$('#fitTrain').textContent==='0,5148' && $('#fitVal').textContent==='0,8085' && $('#fitVerdict').textContent.includes('= 8.')"
    )
    page.locator("#fitCut").fill("100")
    test(
        "$('#fitVerdict').textContent.includes('= 20.') && $('#fitTrain').textContent==='0,5148'"
    )
    go("c4/refs")
    page.locator(".readingPlan button").click()
    test("document.activeElement.id==='ref8'")
    go("c4/read")
    test(
        "$('#fitSteps').value==='10' && $('#fitCut').value==='100' && $('#fitVerdict').textContent.includes('= 20.')"
    )

    # Optional investigations retain the first answer and don't change grades.
    previous_steps = page.evaluate("stepCount()")
    go("c4/studies")
    test("!studyTotal() && $('#keyStudy0').hidden && $('#markStudy0').disabled")
    page.click("#snapshot0")
    test("$('#keyStudy0').hidden && document.activeElement.id==='draft0'")
    page.fill("#draft0", "Мой первый расчёт <img src=x>")
    page.click("#snapshot0")
    test("$('#keyStudy0').open && !$('#prior0 img') && $('#markStudy0').disabled")
    page.fill("#reflection0", "Нужна новая выборка")
    page.check("#markStudy0")
    test("studyTotal()===1 && fullCount()===12")
    assert previous_steps == page.evaluate("stepCount()")
    page.fill("#draft0", "Исправлено")
    test(
        "!studyTotal() && state.studies[3][0].first.startsWith('Мой первый') && !$('#markStudy0').checked"
    )
    page.check("#markStudy0")
    page.reload()
    page.wait_for_selector("#draft0")
    test(
        "studyTotal()===1 && nextStudy()==='c4/studies' && $('#draft0').value==='Исправлено' && !$('#prior0 img')"
    )
    test(
        "['Мой первый', 'Исправлено','Нужна новая'].every(s=>researchPaper(4).includes(s))"
    )
    test(
        "normalize({...state,studies:undefined}).studies.flat().every(s=>!s.first&&!s.done) && normalize({...state,studies:undefined}).project"
    )
    test(
        "(()=>{try{normalize({...state,studies:[{}]});return false}catch{return true}})()"
    )
    go("notes")
    test("$('#researchLog summary').textContent.includes('1 из 24')")
    with page.expect_download() as e:
        page.evaluate("backup()")
    e.value.save_as("build/research.json")
    with page.expect_download() as e:
        page.evaluate("saveNotes()")
    e.value.save_as("build/research.md")
    assert all(
        term in Path("build/research.md").read_text(encoding="utf-8")
        for term in ("Мой первый", "Исправлено", "Нужна новая")
    )
    page.evaluate("state=fresh();save();route()")
    page.locator("#importer").set_input_files("build/research.json")
    page.wait_for_function("studyTotal()===1 && fullCount()===12")
    test(
        "state.studies[3][0].first.startsWith('Мой первый') && state.studies[3][0].draft==='Исправлено'"
    )
    for w in [1380, 390, 320]:
        page.set_viewport_size(dict(width=w, height=810))
        for section in [
            "home",
            "setup",
            "chat",
            "chat/9",
            "chat/ollama",
            "setup/plan",
            *[f"intro/{i}" for i in range(1, 7)],
            "books",
            "books/external",
            "books/terms",
            "notes",
            "project",
        ] + [
            "c" + str(i) + "/" + tab
            for i in range(1, 13)
            for tab in ["read", "lab", "refs", "quiz", "task", "studies", "files"]
        ]:
            go(section)
            test("$$('#side [aria-current=page]').length===1")
            test(
                "$$('.tabs a').every(e=>e.getBoundingClientRect().right<=innerWidth+1&&e.getBoundingClientRect().left>=0)"
            )
            if section.startswith("c") and section[1:2].isdigit():
                test(
                    "!!$('.shortHelp') && !$$('.termWord').some(e=>e.textContent==='по'||e.parentElement.closest('button,pre,code,textarea,label'))"
                )
            if section.endswith("/read"):
                test("!!$('main article .termWord')")
                test(
                    "active.refs.every((r,i)=>$$('main a.source').some(a=>a.textContent==='['+(i+1)+']'&&a.getAttribute('href')===r.url))"
                )
                test(
                    "$$('main article h2').length===$$('.contents button').length&&$$('.contents button').length>0"
                )
            if section.endswith("/studies"):
                test(
                    "$$('.studyBlock').length===2 && $$('.studyJournal textarea').length===4"
                )
                page.evaluate(
                    "for(const el of $$('.studyBlock details')){el.hidden=false;el.open=true}"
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
