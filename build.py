"""Build the standalone HTML and student archive from the checked-in sources."""

import base64
import html
import io
import json
import math
import re
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
root = BASE / "kit"
content = BASE / "content"
web = BASE / "web"
out = BASE / "output"
out.mkdir(exist_ok=True)
sys.path.insert(0, str(root / "rag"))
from lab import paragraphs, STOP

dumps = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
b64 = lambda b: base64.b64encode(b).decode()


def fonts():
    css = ""
    for folder, prefix, family, style, weight in [
        ("inter", "Inter", "Sans", "400Regular", 400),
        ("inter", "Inter", "Sans", "700Bold", 700),
        ("lora", "Lora", "Book", "400Regular", 400),
        ("lora", "Lora", "Book", "700Bold", 700),
    ]:
        src = (web / "fonts") / folder
        dest = src / f"{prefix}_{style}.ttf"
        css += (
            "@font-face{font-family:"
            + family
            + ";font-weight:"
            + str(weight)
            + ";font-display:swap;src:url(data:font/ttf;base64,"
            + b64(dest.read_bytes())
            + ') format("truetype")}\n'
        )
        if weight == 400:
            css += "/* " + (src / "OFL.txt").read_text(encoding="utf-8") + " */\n"
    return css


def mesh():
    # Project a smooth scalar field into an axonometric coordinate system.
    def p(i, j):
        x, y = i / 36, j / 31
        z = (
            math.exp(-((x - 0.51) ** 2 * 15 + (y - 0.5) ** 2 * 18))
            + 0.57 * math.exp(-((x - 0.91) ** 2 * 36 + (y - 0.20) ** 2 * 26))
            - 0.24 * math.exp(-((x - 0.26) ** 2 * 44 + (y - 0.72) ** 2 * 15))
        )
        return 18 + 355 * x + 166 * y, 148 - 76 * x + 154 * y - z * 143 + 9 * math.sin(
            6 * x + 2 * y
        )

    def line(points):
        return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)

    ss = [
        '<svg class="mesh" aria-hidden="true" viewBox="0 0 550 337" fill="none" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="l"><stop stop-color="#87bdac" stop-opacity="0.15"/><stop offset="0.6" stop-color="#b2ecba"/><stop offset="1" stop-color="#d8eda1" stop-opacity=".46"/></linearGradient><pattern id="grid" width="21" height="21" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="0.85" fill="#b9e8c8" opacity=".37"/></pattern></defs><rect x="20" y="12" width="530" height="309" fill="url(#grid)"/>'
    ]
    for j in range(32):
        row = [p(i, j) for i in range(37)]
        ss.append(
            f'<path d="{line(row)}" stroke="url(#l)" stroke-width="{1.3 if j%5==1 else .78}" opacity=".95"/>'
        )
    for i in range(37):
        ss.append(
            f'<path d="{line([p(i,j) for j in range(32)])}" stroke="#8bd6b7" opacity="{(.26+.32*i/36):.2f}" stroke-width=".76"/>'
        )
    for i, j in [
        (7, 14),
        (18, 15),
        (13, 22),
        (22, 26),
        (31, 19),
        (28, 8),
        (3, 22),
        (31, 28),
        (25, 13),
        (34, 6),
    ]:
        x, y = p(i, j)
        ss.append(
            f'<path d="M{x:.1f},{y:.1f}v{max(293-y-2*i,18):.1f}" stroke-dasharray="2 4" stroke="#dcffa4" opacity=".44"/><circle cx="{x}" cy="{y}" r="3.1" fill="#edffb9"/><circle cx="{x}" cy="{y}" r="6.8" stroke="#d7ff9f" opacity=".45"/>'
        )
    return "".join(ss) + "</svg>"


def md_many(texts):
    src = """const {marked}=require('marked');const fs=require('fs');const a=JSON.parse(fs.readFileSync(0,'utf-8'));const out=a.map(x=>marked.parse(x,{gfm:true}));process.stdout.write(JSON.stringify(out));"""
    return json.loads(
        subprocess.run(
            ["node", "-e", src],
            input=dumps(texts),
            cwd=BASE,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
    )


C = sorted(
    sum(
        [
            json.loads(f.read_text(encoding="utf-8"))
            for f in content.glob("*_chapters.json")
        ],
        [],
    ),
    key=lambda c: c["id"],
)
assert [c["id"] for c in C] == list(range(1, 13)), "Expected chapter IDs 1–12"
seminars = (
    (content / "seminars.md").read_text(encoding="utf-8").strip().split("\n@@@\n")
)
assert len(seminars) == 12
for c, txt in zip(C, seminars):
    c["lab"] = (
        c["lab"]
        .replace("запрос ниже", "текст из блока «Запрос для ИИ»")
        .replace("запрос из блока ниже", "текст из блока «Запрос для ИИ»")
        .replace("запросом из блока ниже", "текстом из блока «Запрос для ИИ»")
        .replace("промпт ниже", "текст из блока «Запрос для ИИ»")
        .replace("промптом ниже", "текстом из блока «Запрос для ИИ»")
    )
    c["seminarTitle"] = txt.split("\n", 1)[0].split(". ", 1)[1]
    c["seminar"] = txt.split("\n", 1)[1].strip()
problems = json.loads((content / "problems.json").read_text(encoding="utf-8"))
assert len(problems) == len(C)
for c, v in zip(C, problems):
    c["problem"] = v
    assert all(c[k].strip() for k in ("question", "bridge", "case", "reading", "synthesis"))
    assert 1 <= c["readFrom"] <= len(c["refs"])
    assert len(c["studies"]) == 2 and all(
        all(s[k].strip() for k in ("title", "task", "solution")) for s in c["studies"]
    )
    assert len(set(r["url"] for r in c["refs"])) == len(c["refs"])
for c in C:
    assert len(c["problem"]["fields"]) == 2 and len(c["problem"]["criteria"]) == 3
    assert len(c["quiz"]) == 3 and all(
        0 <= q["correct"] < len(q["options"]) == 3 for q in c["quiz"]
    )
    assert all(r["url"].startswith("https://") for r in c["refs"])
# Only reviewed files belong in downloads. Local experiments are not included.
files = {}
for rel in (content / "kit-files.txt").read_text(encoding="utf-8").splitlines():
    p = root / rel
    if (
        not rel
        or rel in files
        or p.is_symlink()
        or not p.resolve().is_relative_to(root.resolve())
        or p.relative_to(root).as_posix() != rel
        or ".." in p.parts
    ):
        raise ValueError(f"Invalid or repeated kit entry: {rel!r}")
    files[rel] = p.read_text(encoding="utf-8-sig")
# One source feeds the glossary, inline definitions and both offline archives.
gloss, abbreviations = [], {}
for line in (content / "glossary.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    chapter, title, explanation, *short = line.split("|")
    assert len(short) in (0, 2) and all([chapter, title, explanation, *short])
    if short:
        symbol, expansion = short
        abbreviations[title] = short
        explanation = f"{expansion}. {explanation}"
    gloss.append([chapter, title, explanation])
gloss.sort(key=lambda t: int(t[0]))
reference = [
    "# Сокращения и обозначения",
    "В каждой записи приведены полное название и смысл в курсе. Для кодов биржи и имён методов дано назначение.",
]
for chapter, title, explanation in gloss:
    if title in abbreviations:
        symbol, expansion = abbreviations[title]
        reference.append(f"**{symbol}** · {explanation} (глава {chapter})")
assert "ABBREVIATIONS.md" not in files
reference.extend([
    "## Дополнительные источники",
    "- [Google Developers. Метрики классификации](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall)\n"
    "- [Московская биржа. Интерфейс ISS](https://www.moex.com/a8531)\n"
    "- [Московская биржа. Справочник запросов](https://docshub.moex.com/docs/protocols/ISS/developer_guide/reference_guide)\n"
    "- [Документация BGE-M3](https://bge-model.com/bge/bge_m3.html)\n"
    "- [Исследование с классификацией ошибок MAST](https://arxiv.org/abs/2503.13657)",
])
files["ABBREVIATIONS.md"] = "\n\n".join(reference) + "\n"
# Introductory lessons have their own progress and do not shift chapter IDs.
aliases = json.loads((content / "aliases.json").read_text(encoding="utf-8"))
assert len(gloss) == len(aliases) and set(aliases) == {t for n, t, d in gloss}
flat = [a.lower() for group in aliases.values() for a in group]
assert len(flat) == len(set(flat)) and all(flat)
assert all(code in aliases[title] for title, (code, _) in abbreviations.items())
intro = json.loads((content / "intro-tests.json").read_text(encoding="utf-8"))
sections = (content / "intro.md").read_text(encoding="utf-8").strip().split("\n@@@\n")
assert len(sections) == len(intro) == 6
intro_md = [
    "# Введение в ИИ с нуля",
    "Пройдите шесть уроков по порядку. Проверьте ответы по ключу в конце файла. Интерактивные опыты доступны в HTML.",
]
for i, (section, lesson) in enumerate(zip(sections, intro), 1):
    title, body = section.split("\n", 1)
    assert title.startswith("# ") and body.count("<!-- demo -->") == 1
    lesson["title"] = title[2:]
    lesson["before"], lesson["after"] = body.split("<!-- demo -->")
    assert len(lesson["quiz"]) == 2
    intro_md.extend(
        [
            f"## {i}. {lesson['title']}",
            lesson["lead"],
            body.replace("<!-- demo -->", "").strip(),
            "### Вопросы",
        ]
    )
    for question, options, correct, why in lesson["quiz"]:
        assert len(options) == 3 and correct in range(3)
        intro_md.append(
            question + "\n\n" + "\n".join(f"{n}. {o}" for n, o in enumerate(options, 1))
        )
intro_md.append("## Ключ и объяснения")
for i, lesson in enumerate(intro, 1):
    for j, (question, options, correct, why) in enumerate(lesson["quiz"], 1):
        intro_md.append(f"**{i}.{j}** · {options[correct]}. {why}")
extras = [
    [
        "ШАД Яндекса · Agents Week",
        "https://shad.yandex.ru/agentsweek",
        "Русский язык. После главы 10 посмотрите лекцию Tools, затем семинары по памяти и оценке.",
    ],
    [
        "Hugging Face · AI Agents Course",
        "https://huggingface.co/learn/agents-course/en/unit0/introduction",
        "В разделах 1 и 3 сравните цикл агента и поиск по документам с подбором тарифа и проверкой купонов у брокера.",
    ],
    [
        "Уэс Маккинни · Python for Data Analysis, 3-е издание",
        "https://wesmckinney.com/book/",
        "Для глав 4–6 изучите очистку данных, группировку и временные ряды. Повторите расчёт комиссий по активным счетам с помощью pandas.",
    ],
    [
        "Qdrant Academy · Essentials",
        "https://qdrant.tech/course/essentials/",
        "После главы 8 изучите Day 3 о гибридном поиске. Как проверить качество поиска по условиям выпусков при переходе к векторной базе?",
    ],
    [
        "DataTalks.Club · LLM Zoomcamp",
        "https://github.com/DataTalksClub/llm-zoomcamp",
        "Открытая программа. Сравните модули об оценке, мониторинге и требования к итоговому проекту с вашим прототипом.",
    ],
    [
        "Patronus AI · FinanceBench",
        "https://github.com/patronus-ai/financebench",
        "Для переноса на финансовые документы доступны 150 примеров с проверенными ответами и подтверждающими фрагментами. Учитывайте права на исходные документы.",
    ],
]


def taskmd(p):
    return (
        "\n## Расчётная задача · "
        + p["title"]
        + "\n\n"
        + p["q"]
        + "\n\n"
        + "".join("- " + k + "\n" for k, v in p["fields"])
        + "\n"
        + p["justify"]
        + "\n\nЗапишите два числа и обоснование. Округляйте только конечные числа, до сотых или точнее.\n\n"
    )


def solutionmd(p):
    return (
        "\n## Решение расчётной задачи\n\n"
        + p["solution"]
        + "\n\n### Признаки полного обоснования\n\n"
        + "".join("- " + v + "\n" for v in p["criteria"])
    )


def studies_md(c):
    return "\n\n## Исследования\n\n" + "\n\n".join(
        f"### {i}. {item['title']}\n\n{item['task']}\n\n**Разбор после самостоятельной работы**\n\n{item['solution']}"
        for i, item in enumerate(c["studies"], 1)
    )


def markdown(c):
    return (
        f"# {c['id']:02} · {c['title']}\n\n"
        + c["question"]
        + "\n\n" + c["bridge"]
        + "\n\n**Предметный пример.** " + c["case"]
        + "\n\n" + c["intro"]
        + "\n\n## Результаты\n\n"
        + "".join("- " + g + "\n" for g in c["goals"])
        + "\n"
        + c["theory"]
        + "\n\n## Выводы главы\n\n" + c["synthesis"]
        + "\n\n## Семинар · "
        + c["seminarTitle"]
        + "\n\n"
        + c["seminar"]
        + "\n\n## Практикум\n\n"
        + c["lab"]
        + "\n\n## Запрос для ИИ\n\n"
        + c["prompt"]
        + "\n\n## Подсказка\n\n"
        + c["hint"]
        + "\n\n## Сверка\n\n"
        + c["answer"]
        + "\n\n## Перенос\n\n"
        + c["transfer"]
        + "\n\n## Ещё одна задача · "
        + c["practice"]["heading"]
        + "\n\n"
        + c["practice"]["task"]
        + "\n\n### Для сверки после попытки\n\n"
        + c["practice"]["solution"]
        + studies_md(c)
        + "\n\n## Самопроверка\n\n"
        + "".join(
            f"**{q['q']}**\n\n"
            + "".join(f"{i+1}. {opt}\n" for i, opt in enumerate(q["options"]))
            + "\n"
            for q in c["quiz"]
        )
        + taskmd(c["problem"])
        + "## Ключ к тесту\n\n"
        + "".join(f"- {q['options'][q['correct']]}. {q['why']}\n" for q in c["quiz"])
        + solutionmd(c["problem"])
        + "\n## Источники\n\n" + c["reading"]
        + f" Начните с источника [{c['readFrom']}].\n\n"
        + "".join(
            f"{i}. [{r['title']}]({r['url']}) — {r['note']}\n"
            for i, r in enumerate(c["refs"], 1)
        )
    )


library = {f"library/{c['id']:02}.md": markdown(c) for c in C}
library["library/00-intro.md"] = "\n\n".join(intro_md) + "\n"
library["library/glossary.md"] = "\n\n".join("**" + x[1] + "**. " + x[2] for x in gloss)
library["library/courses.md"] = "\n\n".join(f"[{t}]({u}) — {n}" for t, u, n in extras)
library["library/chapters.json"] = json.dumps(C, ensure_ascii=False, indent=2)


def zipped(entries, folder=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path, data in entries.items():
            # Reuse v1.1 release timestamps so a rebuild has no clock-dependent changes.
            stamp = (2026, 12, 28, 11, 5, 8 if folder == "AI_Practice/" else 10)
            info = zipfile.ZipInfo(folder + path, date_time=stamp)
            info.create_system = 3
            info.external_attr = 0o600 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return b.getvalue()


pack = zipped(files, "AI_Practice/")
parts = [
    (c, k)
    for c in C
    for k in ["theory", "lab", "hint", "answer", "transfer", "seminar"]
]
parts.extend((item, k) for c in C for item in c["studies"] for k in ("task", "solution"))
mdfiles = {k: v for k, v in files.items() if k.endswith(".md")}
parts.extend((mdfiles, k) for k in mdfiles)
parts.extend((lesson, k) for lesson in intro for k in ("before", "after"))
for (obj, key), markup in zip(parts, md_many([obj[key] for obj, key in parts])):
    obj[key] = markup.replace(
        "<a href=", '<a target="_blank" rel="noopener noreferrer" href='
    )


def citations(c, s):
    def link(m):
        i = int(m[1])
        assert 1 <= i <= len(c["refs"]), (
            c["id"],
            m[1],
            s[m.start() - 20 : m.end() + 20],
        )
        r = c["refs"][i - 1]
        return f'<a class="source" href="{html.escape(r["url"])}" title="{html.escape(r["title"])}" target="_blank" rel="noopener noreferrer">[{i}]</a>'

    return "".join(
        t if t.startswith("<code") else re.sub(r"(?<![\w\]])\[(\d+)\]", link, t)
        for t in re.split(r"(<code\b.*?</code>)", s, flags=re.S)
    )


for c in C:
    for k in ["theory", "seminar", "lab", "hint", "answer", "transfer"]:
        c[k] = citations(c, c[k])
    for item in c["studies"]:
        for k in ("task", "solution"):
            item[k] = citations(c, item[k])
    assert all(
        f">[{i}]</a>" in c["theory"] + c["seminar"]
        for i in range(1, len(c["refs"]) + 1)
    ), c["id"]
chat_steps = re.split(
    r"<h3>\d+\. [^<]+</h3>", mdfiles["CHAT.md"].split("<h2>Итоговый проект</h2>")[0]
)[1:]
assert len(chat_steps) == 12
assert mdfiles["CHAT.md"].count("<h2>") == 5
body = (web / "index.tpl").read_text(encoding="utf-8")
data = dict(
    ch=C,
    aliases=aliases,
    abbreviations=abbreviations,
    intro=intro,
    chatSteps=chat_steps,
    extras=extras,
    gloss=gloss,
    files=files,
    md=mdfiles,
    pack=b64(pack),
    mesh=mesh(),
    stop=sorted(STOP),
    passages=[vars(v) for v in paragraphs(root / "rag" / "docs")],
)
script = (
    "\n".join(
        (web / name).read_text(encoding="utf-8")
        for name in (
            "ui.js",
            "navigation.js",
            "guide.js",
            "widgets.js",
            "academic.js",
            "research.js",
            "fit.js",
            "matrix.js",
            "intro.js",
            "terms.js",
        )
    )
    + "\nboot()"
)
styles = "\n".join(
    (web / name).read_text(encoding="utf-8")
    for name in ("style.css", "matrix.css", "intro.css", "navigation.css", "research.css")
)
page = (
    body.replace("@CSS@", fonts() + styles)
    .replace("@DATA@", dumps(data).replace("<", "\\u003c"))
    .replace("@JS@", script)
)
(out / "AI_Data_Lab.html").write_text(page, encoding="utf-8", newline="\n")
(out / "AI_Data_Lab.zip").write_bytes(
    zipped({**files, **library, "AI_Data_Lab.html": page}, "AI_Data_Lab/")
)
print(
    f"Built {len(C)} chapters, {len(files)} practice files and {len(gloss)} glossary entries in {out}"
)
