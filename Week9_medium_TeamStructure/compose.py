"""Собирает текст решения и обзор из одного набора таблиц."""
from figures import ROOT, read, members


def parameters():
    settings = {k:int(v) for k,v in read("settings")[1:]}
    days, hours, budget = (settings[key] for key in ("Дни","Часы","Лимит"))
    time = days*hours*60
    limit = time*budget//100
    total = sum(int(r[2])*int(r[3]) for r in read("practices")[1:])
    ratio = f"{total/time*100:.2f}".replace(".", ",")
    reserve = limit-total
    base, capacity, minimum = (settings[k] for k in ("Опора","Ёмкость","Минимум"))
    n,a,r = map(int,read("example")[1][1:])
    activation, retention, north = (round(100*x/y) for x,y in ((a,n),(r,a),(r,n)))
    n2,a2,r2 = map(int,read("example")[2][1:])
    act2,ret2,north2 = (round(100*x/y) for x,y in ((a2,n2),(r2,a2),(r2,n2)))
    first, last = (int(read("growth")[i][2]) for i in (1,-1))
    left,right = (v*(v-1)//2 for v in map(int, read("growth")[-1][3].split(" + ")))
    within, cross = left+right, last-left-right
    committed,done = (sum(int(row[i]) for row in read("baseline")[1:]) for i in (1,2))
    predict = round(100*done/committed)
    pairs = ". ".join(", ".join(row[0]+" ← "+row[6] for row in read("team")[1:]
                               if row[3]==wave) for wave in dict.fromkeys(row[3] for row in read("team")[1:] if row[3]!="0"))
    return locals()


def table(name):
    header,*rows = read(name)
    if name == "risks":
        header = ["Риск и основание","Когда","Сигнал и порог","Ответ владельца"]
        rows = [[k+" · "+c,t,s+" · "+p,o+". "+act] for k,c,t,s,p,act,o in rows]
    elif name == "practices":
        header = ["Встреча","Ритм","Раз × мин","Владелец","Признак пользы"]
        rows = [[a,b,c+" × "+d,e,f] for a,b,c,d,e,f in rows]
    elif name == "sources":
        header = ["Источник","На что опираюсь","Граница вывода"]
        rows = [[f"{k} · [{title}]({url})",support,limit] for k,title,_,url,support,limit,_ in rows]
    return "\n".join("| "+" | ".join(row)+" |" for row in [header,["---"]*len(header),*rows])


def team_tree(contract):
    staff = read("team")[1:]
    lines = ["CPO · общая цель R/N"]
    for branch, (unit, result, _) in zip(("├─", "└─"), read("units")[1:]):
        group = members(staff, unit)
        titles = {"Менеджер продукта": "PM", "Дизайнер": "дизайнер", "QA": "QA", "Техлид": "техлид"}
        named = [titles[r[1]]+" "+r[0] for r in group if r[1] in titles]
        rest = ", ".join(r[0] for r in group if r[1]=="Разработчик")
        metric = result.rstrip(".").split()[-1]
        lines.append(f"  {branch} «{unit}» · {metric} · {', '.join(named)}, разработчики {rest}")
    lines.append("  " + contract)
    return "\n".join([chr(96)*3, *lines, chr(96)*3])


def solution():
    values = parameters()
    blocks = []
    for kind, content in read("sections")[1:]:
        if kind=="Страница":
            blocks.append("<!-- page -->")
        elif kind=="Дерево":
            blocks.append(team_tree(content))
        elif kind=="Таблица":
            blocks.append(table(content))
        else:
            blocks.append(content.format(**values))
    return "\n\n".join(blocks)+"\n"


def research():
    blocks = ["# На чём основаны решения о структуре",
              "[план] Использую научный поиск по статьям, авторские тексты, библиографические записи и руководство DORA. Заголовки работ переведены на русский. DOI и ссылки позволяют найти оригинал.",
              "[допущение] Из исследований беру механизм для проверки. Пороги, распределение ролей и сроки адаптации выбираю для учебного сценария. Обзор выборочный."]
    for k,title,ref,url,support,limit,use in read("sources")[1:]:
        blocks.extend([f"## {k} · {title}",f"[план] Использую публикацию [{ref}]({url})",
                       "[план] Основание для проверки. "+support,
                       "[допущение] Граница переноса. "+limit,
                       "[план] Применение в решении. "+use])
    return "\n\n".join(blocks)+"\n"


def build():
    for file, body in (("README.md",solution()),("research.md",research())):
        (ROOT / file).write_text(body, encoding="utf-8")
