"""Проверка данных, содержания и обоих документов. Любая ошибка меняет код выхода."""
import csv
import re
import sys
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageChops
from pypdf import PdfReader

sys.dont_write_bytecode = True
import compose
from figures import read, structure, growth, ROOT

STEM = "Karimov_Muhamedzhan_Week9_TeamStructure"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def compact(value):
    return re.sub(r"[\s\u00ad]+", "", unicodedata.normalize("NFKC",value))


def check_team(md):
    rows = read("team")[1:]
    by_id = {row[0]:row for row in rows}
    require(len(by_id)==len(rows)==13, "Неверное число участников или повтор кода")
    require([sum(r[2]=="Ядро" and r[5]==team for r in rows) for team in ("Старт","Возврат")]==[4,3],
            "Схема расходится с числом опытных участников")
    for key,role,status,wave,m,unit,buddy in rows:
        require(unit in ("Старт","Возврат"), "Неизвестная команда")
        if status=="Ядро":
            require((m,wave,buddy)==("0","0","—"),"Ошибка исходного состава")
        else:
            require(status=="Новичок" and int(m)==int(wave)+3 and int(wave)>0,"Ошибка волны")
            require(buddy in by_id and int(by_id[buddy][4])<int(m),
                    f"Наставник {buddy} должен прийти раньше, чем {key}")
            require(f"{key} ← {buddy}" in md,"Расхождение в парах наставников")
    newcomers = [r for r in rows if r[2]=="Новичок"]
    require(len({r[6] for r in newcomers})==len(newcomers)==6,"Проверьте ротацию наставников")
    monthly = read("growth")[1:]
    require([r[0] for r in monthly]==list("123456"),"Месяцы не по порядку")
    split = int(dict(read("settings")[1:])["Разделение"])
    for (m,total,pairs,parts,change,_),expected in zip(monthly,[7,7,7,9,11,13]):
        active = [r for r in rows if int(r[4])<=int(m)]
        require(len(active)==int(total)==expected, "Численность, месяц "+m)
        require(all(r[0] in change for r in active if r[4]==m),"Неверный состав волны")
        groups = [active] if int(m)<split else [[r for r in active if r[5]==u] for u in ("Старт","Возврат")]
        require([len(g) for g in groups]==list(map(int,parts.split("+"))),"Численность по командам")
        for g in groups:
            require(sum(r[2]=="Ядро" for r in g)>=2,"Мало опытных участников")
            roles = [r[1] for r in g]
            require(set(roles)=={"Техлид","Разработчик","Дизайнер","Менеджер продукта","QA"},
                    "Неполный набор ролей")
            if int(m)>=split:
                require(roles.count("Техлид")==1,"Проверьте техлида")
        require(int(pairs)==expected*(expected-1)//2,"Неверное число пар, месяц "+m)
    require("При 7 это 21, при 13 — 78" in md and "15 + 21 = 36 пар, ещё 42" in md,
            "Число пар в пояснении")
    print("Состав по месяцам 7/7/7/9/11/13 · пары 21/21/21/36/55/78 · 6 наставников · ядро 4+3")


def check_decisions(md):
    header,*rows = read("decisions")
    require(10<=len(rows)<=12 and len({r[0] for r in rows})==len(rows),"Число решений")
    for title,*roles in rows:
        require(sum(r in ("A", "A/R") for r in roles) == 1
                and any(r in ("R", "A/R") for r in roles)
                and set(roles) <= {"R", "A", "C", "I", "A/R"},
                "Нарушена RACI, нужен ровно один A и исполнитель R — "+title)
    matrix = md.split("### Матрица решений RACI")[1].split("###")[0]
    shown = [[c.strip() for c in line.strip("|").split("|")] for line in matrix.splitlines()
             if line.startswith("|") and "---" not in line]
    require(shown==[header]+rows,"Матрица в решении отличается от исходной")
    risks = read("risks")[1:]
    require(8<=len(risks)<=10 and len({r[0] for r in risks})==len(risks),"Число рисков")
    for k,cause,when,signal,threshold,action,owner in risks:
        require(all(v.strip() for v in (cause,when,signal,threshold,action,owner))
                and re.search(r"\d",threshold) and re.search(r"9\.1|H\d|И\d",cause),
                "Не хватает основания, порога или действия — "+k)
    for num,topic in enumerate(("Агрессия","Молчание","Обучение"),1):
        require(any(r[0]=="С"+str(num) and topic in r[1] and "9.1" in r[1] for r in risks),
                "Нет ситуации "+str(num))
    print(f"Матрица совпадает · решений {len(rows)} · рисков {len(risks)} · ситуаций 3/3")


def check_values(md):
    data = read("baseline")[1:]
    codes = ["B1", "B2", "B3"]
    require([row[0] for row in data] == codes, "Нужны спринты B1–B3 по порядку")
    source = ROOT.parent / "Week9_easy_TeamManagement" / "sprints.csv"
    reference = {}
    if source.is_file():
        with source.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                code = row["sprint"]
                if code in codes:
                    require(code not in reference, "В 9.1 повторяется спринт " + code)
                    reference[code] = row
        require(set(reference) == set(codes), "В 9.1 отсутствует один из спринтов B1–B3")
    capacity = int(dict(read("settings")[1:])["Ёмкость"])
    for code, plan, done, velocity, ratio, parts in data:
        planned, extra, lost = map(int, parts.split("/"))
        if reference:
            values = {"committed_sp": int(plan), "done_committed_sp": int(done),
                      "done_sp": int(velocity), "unplanned_person_days": extra,
                      "residual_person_days": lost}
            for field, value in values.items():
                require(value == int(reference[code][field]),
                        f"Расхождение с 9.1 в {code}, поле {field}")
        require(int(done) == planned and planned + extra + lost == capacity
                and ratio == f"{int(done)/int(plan):.0%}", "Ошибка базы " + code)
    print("Сверка с 9.1 · B1–B3 · 5 полей в каждом спринте совпали" if reference else
          "Файл спринтов 9.1 отсутствует · выполнена только внутренняя проверка базы")
    for row in read("example")[1:]:
        n,a,r=map(int,row[1:])
        require(0<=r<=a<=n and all(f"{x/y:.0%}" in md for x,y in ((a,n),(r,a),(r,n))),"Ошибка примера")
    require("78/120 = 65%" in md and "60% × 40% = 24%" in md and "24% до 21%" in md,
            "Перепроверьте доли")
    require(all(re.search(fr"\b{x}\b",md) for x in [f"H{i}" for i in range(1,10)]+
                [f"M{i}" for i in range(1,7)]),"Нет гипотез или мер 9.1")
    minutes = sum(int(r[2])*int(r[3]) for r in read("practices")[1:])
    params = dict(read("settings")[1:])
    full = int(params["Дни"])*int(params["Часы"])*60
    limit = full*int(params["Лимит"])/100
    percent = f"{minutes/full*100:.2f}".replace(".",",")
    require(minutes<=limit<=full*.10 and f"{minutes} минут ({percent}%)" in md
            and f"Запас — {int(limit-minutes)} минут" in md,"Неверный бюджет встреч")
    require("≥5 полных ответах" in md and "Predictability >80%" in md,"Пороги 9.1")
    print(f"Доли сверены · встречи инженера {minutes}/{full} минут ({percent}%) · лимит {limit:.0f}")


def check_sources(md, research):
    main, refs = md.split("## Источники и границы применения")
    codes = [r[0] for r in read("sources")[1:]]
    require(codes==[f"И{i+1}" for i in range(len(codes))],"Порядок источников")
    expected = set(codes)
    for body in [main,refs,research]:
        require(set(re.findall(r"\bИ\d+\b",body))==expected,"Сверьте коды источников")
    require(re.findall(r"^## (И\d+) ",research,re.M)==codes and
            re.findall(r"^\| (И\d+) ",refs,re.M)==codes,"Карточки источников")
    for k,title,ref,url,support,limit,use in read("sources")[1:]:
        require(url.startswith("https://") and url in md and url in research and
                all(s.strip() for s in (title,ref,support,limit,use)), "Неполная ссылка "+k)
    print(f"Источники {len(codes)}/{len(codes)} · у каждого есть применение и ограничение")


def content(md):
    clean=[]
    for line in md.splitlines():
        if line.startswith(("![","<!--","| ---")):
            continue
        line=re.sub(r"^#+ ","",line).replace("|","").replace(chr(96),"")
        clean.append(re.sub(r"\[([^\]]+)\]\([^)]+\)",r"\1",line))
    return compact("".join(clean))


def compare(left,right,label):
    if left!=right:
        i=next((i for i,(x,y) in enumerate(zip(left,right)) if x!=y),min(len(left),len(right)))
        raise ValueError(f"{label}, позиция {i}: {left[i:i+45]} ≠ {right[i:i+45]}")


def exports(md):
    pdf=PdfReader(ROOT/(STEM+".pdf"))
    pages=[p.extract_text() for p in pdf.pages]
    require(6<=len(pages)<=10,"PDF вне диапазона 6–10 страниц")
    for phrase in ("1. Структурная схема","2. Кто за что отвечает","3. Риски роста","4. Инструменты и практики"):
        require(compact(phrase) in compact("".join(pages)),"Нет раздела "+phrase)
    with ZipFile(ROOT/(STEM+".docx")) as archive:
        tree=ET.fromstring(archive.read("word/document.xml"))
        body="".join(e.text or "" for e in tree.iter() if e.tag.endswith("}t"))
        media=[archive.read(f) for f in archive.namelist() if f.startswith("word/media/")]
    compare(content(md),compact(body),"Текст DOCX")
    compare(content(md),compact("".join("".join(p.splitlines()[2:]) for p in pages)),"Текст PDF")
    for draw in (structure,growth):
        path=ROOT/"figures"/(draw.__name__+".png")
        require(path.read_bytes() in media,"Рисунок не встроен")
        with Image.open(path) as img:
            require(ImageChops.difference(img,draw()).getbbox() is None,"Устарел рисунок "+draw.__name__)
    require(sum(len(p.images) for p in pdf.pages)>=2,"Нет рисунков в PDF")
    print(f"README = DOCX = PDF · страниц {len(pages)} · разделы 4/4 · рисунки 2/2")
    return pages+[body]


def privacy(texts):
    # Фрагменты разделены, чтобы в материалах не было названий из предыдущего контекста.
    terms = ["ja"+"bu","afr"+"ica","афр"+"ик","оша"+"кати","b2"+"b","мага"+"зин",
             "дос"+"тавк","дос"+"тавоч","разг"+"рузк","постав"+"щик","опер"+"аци",
             "вы"+"езд","disco"+"very","h0"+"2","h0"+"4","h0"+"6","week"+"7","week"+"8"]
    for value in texts:
        normalized=compact(value.casefold())
        require(not any(term in normalized for term in terms),"Найден запрещённый фрагмент")
    print("Ограничения содержания соблюдены")


def main():
    md=(ROOT/"README.md").read_text(encoding="utf-8")
    research=(ROOT/"research.md").read_text(encoding="utf-8")
    subtitle = next(value for kind, value in read("sections") if kind == "Подзаголовок")
    require(md.splitlines()[2] == subtitle, "Проверьте подзаголовок")
    tree = compose.team_tree(next(value for kind, value in read("sections") if kind == "Дерево"))
    require("](figures/structure.png)\n\n"+tree in md, "Нет дерева под схемой")
    for line in (md.replace(tree, "")+"\n"+research).splitlines():
        if line == subtitle:
            continue
        if line and not line.startswith(("#","!","|","<!--")):
            require(re.match(r"\[(факт|план|гипотеза|допущение|иллюстрация)\]",line),"Отсутствует метка")
    files=list(ROOT.glob("*.csv"))
    for f in files:
        head,*rows=read(f.stem)
        require(rows and all(len(row)==len(head) for row in rows),"Неверная ширина "+f.name)
    check_team(md)
    check_decisions(md)
    check_values(md)
    check_sources(md,research)
    require(md==compose.solution() and research==compose.research(),"Расхождение текста с CSV")
    privacy([md,research]+[f.read_text(encoding="utf-8") for f in files]+exports(md))
    print("PASS")


if __name__=="__main__":
    try:
        main()
    except Exception as error:
        sys.exit("ОШИБКА · "+str(error))
