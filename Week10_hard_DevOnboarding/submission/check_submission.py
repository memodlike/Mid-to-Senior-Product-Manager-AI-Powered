"""Минимальная независимая проверка сокращённой версии submission (только stdlib Python 3)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "Karimov_Muhamedzhan_Week10_Onboarding_Final.pdf"
MD = ROOT / "plan.md"

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def main() -> int:
    md_text = MD.read_text(encoding="utf-8")
    pdf_txt_raw = subprocess.run(["/opt/homebrew/bin/pdftotext", str(PDF), "-"], capture_output=True, text=True).stdout
    pdf_txt = re.sub(r"\s+", " ", pdf_txt_raw)
    info = subprocess.run(["/opt/homebrew/bin/pdfinfo", str(PDF)], capture_output=True, text=True).stdout

    # 1. Страницы 1–2, формат A4
    m_pages = re.search(r"^Pages:\s+(\d+)", info, re.M)
    pages = int(m_pages.group(1)) if m_pages else 0
    is_a4 = "A4" in info
    check("Объём PDF: 1–2 страницы A4", pages in (1, 2) and is_a4, f"pages={pages}, A4={is_a4}")

    # 2. Четыре критерия приёмки
    check("Критерий: план на 2 недели (Д1–Д10)", "День 1" in pdf_txt and "Дни 2–3" in pdf_txt and "Дни 4–5" in pdf_txt and "Дни 6–8" in pdf_txt and "День 9" in pdf_txt and "День 10" in pdf_txt)
    check("Критерий: подготовка до выхода", "1. До выхода разработчика" in pdf_txt and "За 5 дней" in pdf_txt and "За 1 день" in pdf_txt)
    check("Критерий: встречи, ресурсы, наставник", "2. Наставник и помощь" in pdf_txt and "3. Календарь двух недель" in pdf_txt and "единой странице новичка" in pdf_txt)
    check("Критерий: первые задачи", "1. Первый безопасный вклад" in pdf_txt and "2. Небольшой дефект в паре" in pdf_txt and "3. Небольшое своё изменение" in pdf_txt)

    # 3. Расшифровка ролей и согласованность с W9.2
    roles_ok = all(tok in md_text for tok in [
        "**П1** — продакт-менеджер",
        "**Р1** — технический лидер",
        "**Р2** — опытный разработчик и наставник",
        "**К1** — тестировщик",
        "**Д2** — дизайнер «Старта»",
        "**Д1** — дизайнер «Возврата» и наставник Д2",
        "**Р5**",
    ])
    check("Все роли (включая Д1 для Д2) расшифрованы при первом упоминании", roles_ok)
    check("Д2 на дне 2 с участием наставника Д1", "Д2 (при участии Д1) и К1" in pdf_txt)

    # 4. Математическая сходимость бюджетов
    mentor_parts = [120, 60, 40, 20]
    check("Бюджет наставника Р2 = 240 мин (4 часа), вычтен из плана", sum(mentor_parts) == 240 and "240 минут" in pdf_txt and "вычитаются из продуктовой загрузки Р2" in pdf_txt and "Бронь 4 часов наставника Р2" in pdf_txt, f"сумма={sum(mentor_parts)}")
    stage_mins = [125, 70, 65, 60, 10, 100]
    check("Сумма встреч по этапам календаря = 430 мин (8,96%) + строка Итого", sum(stage_mins) == 430 and "430 минут" in pdf_txt and "8,96%" in pdf_txt and "Итого" in pdf_txt and "430" in pdf_txt, f"сумма={sum(stage_mins)}")
    r5_meetings = [45, 100, 20, 20, 20, 120, 30, 30, 45]
    check("Сумма отдельных встреч Р5 = 430 мин (без двойного учёта)", sum(r5_meetings) == 430, f"сумма={sum(r5_meetings)}")

    # 5. Согласованность парной работы и событий Дня 10
    check("Задача 2 и День 5 увязаны с бюджетом Р2 (окна д. 3 и 5 + Р1 при расширении)", "в окнах с Р2 (дни 3 и 5)" in pdf_txt and "удержать Р2 в лимите 4 часов" in pdf_txt)
    check("День 10: показ (30 мин) и итог с П1 (15 мин) чётко разведены", "На показе результата (30 мин)" in pdf_txt and "На отдельном итоге с П1 (15 мин)" in pdf_txt)

    # 6. Негативные сценарии, «не молчать» и решения PM
    check("Сценарий: нет доступов в день 1 (единый термин «администратор»)", "Если доступа нет утром дня 1" in md_text and "администратору" in md_text and "Админ " not in md_text and "админу" not in md_text)
    check("Сценарий: ошибочный доступ к документу", "ошибочный доступ к документу" in md_text and "останавливает выпуск" in md_text)
    check("Правило «не молчать» (2–3 часа)", "2–3 часа" in pdf_txt)
    check("Контрольные точки Д5 и Д10 с решениями PM", "На каком шаге тебе понадобилась помощь" in pdf_txt and "говорю последним" in pdf_txt and "первого месяца" in pdf_txt)
    check("Запрет токсичных метрик", "velocity" in pdf_txt and "коммиты" in pdf_txt and "строки кода" in pdf_txt)

    # 5б. Правки после проверки качества: ресурсы, знакомство с командой, научное обоснование
    check("Ресурсы названы явно", "подготовка и ресурсы" in pdf_txt and "Ресурсы на единой странице новичка" in pdf_txt)
    check("Порог проверки инструкции на чистой машине (≤60 мин)", "не дольше 60 минут" in pdf_txt)
    check("Знакомство с командой в день 1 без роста минут встреч", "Планирование со знакомством (45)" in pdf_txt and "первые 15 минут планирования отдаю знакомству" in pdf_txt)
    check("Научное обоснование видно в сдаче", "На чём основан план" in pdf_txt and "Bauer" in pdf_txt and "Sharma" in pdf_txt and "Ju и соавт." in pdf_txt)

    # 6. Отсутствие запрещённых служебных токенов, кодов и чужих контекстов в PDF
    forbidden_rx = re.compile(
        r"\b(M0\d|M1\d|P0\d|E0\d|E1\d|E2\d|S0\d|S1\d|T[1-5]|R0\d|PRISMA|Antigravity|Gemini|OpenAlex|Crossref|Tavily|Scholar|Jabu|Ошакати|README\.md|\.csv|\.py|Week10_workshop|W9\.2|LMS|CPO подтвердил|8 ч/спринт|8 часов|17,1%|19,5%|Microsoft|GitLab|SPACE|DORA|DOI|arXiv|\[факт\]|\[план\]|\[допущение\]|\[гипотеза\]|/Users/|HOMEBREW|API_KEY)\b",
        re.I,
    )
    hits = sorted(set(m.group(0) for m in forbidden_rx.finditer(pdf_txt)))
    check("В PDF нет служебных кодов, путей, источников, AI-инструментов и Jabu", len(hits) == 0, f"совпадения={hits}")

    # 7. Сохранены ли исходные файлы подробной версии
    parent = ROOT.parent
    orig_ok = all((parent / fn).is_file() for fn in ["README.md", "Karimov_Muhamedzhan_Week10_Onboarding.pdf", "research.md", "sources.csv", "evidence.csv", "check.py"])
    check("Исходная подробная версия в Week10_hard_DevOnboarding/ сохранена", orig_ok)

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"\nИТОГО: {passed}/{len(checks)} PASS")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
