"""Автопроверка сходимости материалов Week10_hard_DevOnboarding (только stdlib Python 3)."""
from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PDF_PATH = ROOT / "Karimov_Muhamedzhan_Week10_Onboarding.pdf"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


def load_csv(name: str) -> list[dict[str, str]]:
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    research = (ROOT / "research.md").read_text(encoding="utf-8")

    # 1. Критерии приёмки в README.md
    criteria_checks = [
        ("план на 2 недели (§2)", "## 2. План на 10 рабочих дней" in readme and "Д10" in readme),
        ("до прихода (§1)", "## 1. Что должно быть готово до прихода" in readme and "P01" in readme),
        ("встречи, ресурсы, наставник (§3–§4)", "## 3. Встречи и ресурсы" in readme and "## 4. Наставник" in readme and "Р2" in readme),
        ("первые задачи (§5)", "## 5. Первые задачи" in readme and "T1" in readme and "T3" in readme),
    ]
    for label, ok in criteria_checks:
        check(f"Критерий приёмки: {label}", ok)

    # 2. days.csv: ровно 10 дней, у каждого есть результат
    days = load_csv("days.csv")
    all_res = all((r.get("результат_к_вечеру") or "").strip() != "" for r in days)
    check("days.csv: ровно 10 дней и результат у каждого", len(days) == 10 and all_res, f"строк={len(days)}")

    # 3. meetings.csv -> сверка с days.csv и README §3б
    meetings = load_csv("meetings.csv")
    w1_min = sum(int(r["длительность_мин"]) * int(r["раз_н1"]) for r in meetings)
    w2_min = sum(int(r["длительность_мин"]) * int(r["раз_н2"]) for r in meetings)
    w1_h = round(w1_min / 60, 2)
    w2_h = round(w2_min / 60, 2)
    w1_pct = round(w1_min / 2400 * 100, 1)
    w2_pct = round(w2_min / 2400 * 100, 1)
    d_w1 = sum(int(r["минуты_встреч"]) for r in days if r["неделя"] == "Н1")
    d_w2 = sum(int(r["минуты_встреч"]) for r in days if r["неделя"] == "Н2")
    readme_has_w1 = f"{w1_min}" in readme and f"{w1_pct:.1f}".replace(".", ",") + "%" in readme and f"{w1_h:.2f}".replace(".", ",") in readme
    readme_has_w2 = f"{w2_min}" in readme and f"{w2_pct:.1f}".replace(".", ",") + "%" in readme and f"{w2_h:.2f}".replace(".", ",") in readme
    sp_min = w1_min + w2_min
    sp_pct = round(sp_min / 4800 * 100, 2)
    readme_has_sp = f"{sp_min}" in readme and f"{sp_pct:.2f}".replace(".", ",") + "%" in readme and sp_min <= 480
    check(
        "meetings.csv ↔ days.csv ↔ §3б (спринт ≤480 мин = 10% лимита недели 9)",
        (w1_min == d_w1 and w2_min == d_w2 and readme_has_w1 and readme_has_w2 and readme_has_sp),
        f"Н1={w1_min} мин ({w1_h:.2f} ч, {w1_pct:.1f}%), Н2={w2_min} мин ({w2_h:.2f} ч, {w2_pct:.1f}%), спринт={sp_min} мин ({sp_pct:.2f}%)",
    )

    # 4. mentor.csv ↔ §1 и §4
    mentor = load_csv("mentor.csv")
    m_sync = sum(int(r["синхронно_мин"]) for r in mentor)
    m_async = sum(int(r["асинхронно_мин"]) for r in mentor)
    m_tot = sum(int(r["всего_мин"]) for r in mentor)
    m_h = m_tot / 60
    m_ok_sum = (m_sync + m_async == m_tot) and all(int(r["синхронно_мин"]) + int(r["асинхронно_мин"]) == int(r["всего_мин"]) for r in mentor)
    m_in_readme = m_tot == 240 and "240 (4 ч)" in readme and "4 ч (240 мин) за спринт" in readme and "5% от 80 ч" in readme and f"{m_sync}" in readme and f"{m_async}" in readme
    check(
        "mentor.csv ↔ §1 и §4 (бюджет = лимит недели 9, 4 ч)",
        len(mentor) == 10 and m_ok_sum and m_in_readme,
        f"sync={m_sync}, async={m_async}, total={m_tot} мин ({m_h:.2f} ч, {m_tot/4800*100:.1f}%)",
    )

    # 5. tasks.csv и prep.csv обязательные поля
    tasks = load_csv("tasks.csv")
    prep = load_csv("prep.csv")
    tasks_ok = len(tasks) >= 3 and all((r.get("критерий_готово") or "").strip() != "" for r in tasks)
    prep_ok = len(prep) >= 6 and all((r.get("владелец") or "").strip() != "" and (r.get("срок") or "").strip() != "" for r in prep)
    check("tasks.csv: критерий «готово» у каждой задачи", tasks_ok, f"задач={len(tasks)}")
    check("prep.csv: владелец и срок у каждого пункта", prep_ok, f"пунктов={len(prep)}")

    # 6. Целостность source_id и требования sources.csv
    sources = load_csv("sources.csv")
    src_ids = {r["id"] for r in sources}
    unverified_ids = {r["id"] for r in sources if r["проверено_открытием"].strip().lower() != "да"}

    def extract_sids(text: str) -> set[str]:
        return set(re.findall(r"\bS\d{2}\b", text))

    evidence = load_csv("evidence.csv")
    methods = load_csv("methods.csv")
    metrics = load_csv("metrics.csv")

    bad_refs = []
    for r in evidence:
        if r["source_id"] not in src_ids:
            bad_refs.append(f"evidence:{r['id']}->{r['source_id']}")
    for r in methods:
        for sid in extract_sids(r["source_id"]):
            if sid not in src_ids:
                bad_refs.append(f"methods:{r['метод']}->{sid}")
    for r in metrics:
        for sid in extract_sids(r["обоснование"]):
            if sid not in src_ids:
                bad_refs.append(f"metrics:{r['метрика']}->{sid}")
    for sid in extract_sids(readme):
        if sid not in src_ids:
            bad_refs.append(f"README:{sid}")

    check("Ссылочная целостность source_id во всех файлах", len(bad_refs) == 0, f"битых={len(bad_refs)} {bad_refs}")

    ab_count = sum(1 for r in sources if r["уровень"].strip() in ("A", "B"))
    all_opened = len(unverified_ids) == 0
    check(
        "sources.csv: ≥12 источников, ≥6 A–B, все открыты",
        len(sources) >= 12 and ab_count >= 6 and all_opened,
        f"всего={len(sources)}, A–B={ab_count}, не_открыто={len(unverified_ids)}",
    )

    # Нет ссылок на источники с "нет" как на [факт]
    fact_lines_bad = [
        line[:80]
        for line in readme.splitlines()
        if "[факт]" in line and any(uid in line for uid in unverified_ids)
    ]
    check("Нет ссылок на непроверенные источники как на [факт]", len(fact_lines_bad) == 0)

    # 7. evidence.csv: ≥20 строк, у каждой место_в_источнике
    ev_locs = all((r.get("место_в_источнике") or "").strip() != "" for r in evidence)
    check("evidence.csv: ≥20 строк и указано место в источнике", len(evidence) >= 20 and ev_locs, f"строк={len(evidence)}")

    # 8. Сходимость search_log.csv и PRISMA в research.md
    slog = load_csv("search_log.csv")
    found_sum = sum(int(r["найдено"]) for r in slog)
    sel_sum = sum(int(r["отобрано"]) for r in slog)
    prisma_ok = (
        f"Найдено записей всего (search_log.csv): {found_sum}" in research
        and f"Отобрано записей по search_log.csv (сумма столбца «отобрано»): {sel_sum}" in research
        and f"Включено источников в sources.csv: {len(sources)}" in research
    )
    check("search_log.csv ↔ PRISMA в research.md", prisma_ok, f"найдено={found_sum}, отобрано={sel_sum}, включено={len(sources)}")

    # 9. PDF существует и 8–14 страниц
    pdf_pages = 0
    pdf_ok = False
    if PDF_PATH.is_file():
        info = subprocess.run(["/opt/homebrew/bin/pdfinfo", str(PDF_PATH)], capture_output=True, text=True)
        m = re.search(r"^Pages:\s+(\d+)", info.stdout, re.M)
        if m:
            pdf_pages = int(m.group(1))
            pdf_ok = 8 <= pdf_pages <= 14
    check("ИТОГОВЫЙ_PDF существует и 8–14 страниц", pdf_ok, f"pages={pdf_pages}, bytes={PDF_PATH.stat().st_size if PDF_PATH.is_file() else 0}")

    # 10. Проверка наличия рисунков
    figs = sorted((ROOT / "figures").glob("*.png"))
    check("Рисунки в figures/ (3–4 PNG)", 3 <= len(figs) <= 4, f"файлов={[p.name for p in figs]}")

    # 11. Опциональная проверка на запрещённые термины через env FORBIDDEN_TERMS (не хардкодим бренды в коде)
    extra = [t.strip() for t in os.environ.get("FORBIDDEN_TERMS", "").split(",") if t.strip()]
    if extra:
        hits = []
        for p in ROOT.rglob("*"):
            if p.is_file() and p.suffix in (".md", ".csv", ".py", ".txt"):
                txt = p.read_text(encoding="utf-8", errors="ignore").lower()
                for term in extra:
                    if term.lower() in txt:
                        hits.append(f"{p.name}:{term}")
        if PDF_PATH.is_file():
            ptxt = subprocess.run(["/opt/homebrew/bin/pdftotext", str(PDF_PATH), "-"], capture_output=True, text=True).stdout.lower()
            for term in extra:
                if term.lower() in ptxt:
                    hits.append(f"PDF:{term}")
        check("Отсутствие запрещённых названий (env FORBIDDEN_TERMS)", len(hits) == 0, f"совпадений={len(hits)}")

    # 12. Итоговый состав папки (без лишних файлов)
    expected = {
        "README.md", "research_protocol.md", "research.md", "search_log.csv",
        "sources.csv", "evidence.csv", "methods.csv", "prep.csv", "days.csv",
        "meetings.csv", "resources.csv", "mentor.csv", "tasks.csv", "metrics.csv",
        "risks.csv", "portfolio_summary.md", "figures", "figures.py", "build_pdf.py",
        "check.py", "verification.txt", PDF_PATH.name, "submission",
    }
    ignored = {".DS_Store"}
    actual = {p.name for p in ROOT.iterdir()} - ignored
    extra_files = actual - expected
    check("Нет лишних файлов в папке результата", len(extra_files) == 0, f"лишние={sorted(extra_files)}")

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\nИТОГО: {passed}/{len(results)} PASS")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
