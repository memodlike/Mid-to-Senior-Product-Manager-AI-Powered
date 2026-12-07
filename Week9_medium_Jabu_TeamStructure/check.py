"""Проверка схемы команды Jabu: численность, метрики, права решений и зависимости."""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SQUADS = {"Squad «Магазины»": 5, "Squad «Поставщики»": 4}
ENGINEERS = {"Backend", "iOS", "Android", "Frontend"}
CONTRACT_ONLY_DAYS = 2


def read(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def channels(n):
    return n * (n - 1) // 2


team = read("team.csv")
assert len({row["id"] for row in team}) == len(team), "id должны быть уникальны"
assert all(None not in row.values() and all(row.values()) for row in team), "пустое поле или лишняя запятая"

units = Counter(row["unit"] for row in team)
for squad, size in SQUADS.items():
    assert units[squad] == size, f"{squad}: {units[squad]} вместо {size}"
team_without_pm = len(team) - units["Продукт"]
assert units["Продукт"] == 1 and team_without_pm == 12, "команда 12 человек + PM"

for squad in SQUADS:
    metrics = {row["metric"] for row in team if row["unit"] == squad}
    assert len(metrics) == 1, f"у {squad} должна быть одна метрика, сейчас {metrics}"

deciders = {row["decides"] for row in team if row["unit"] in ("Продукт", "Общие роли")}
assert len(deciders) == 4, "у PM, дизайнера, аналитика и Tech Lead разные зоны решений"

engineers = sum(row["role"] in ENGINEERS for row in team)
assert engineers == 7

deps = read("dependencies.csv")
for row in deps:
    assert row["v2_owner"].startswith("Squad"), f"{row['feature']}: после перерисовки нужен один владелец"
    assert int(row["v2_wait_days"]) <= CONTRACT_ONLY_DAYS, f"{row['feature']}: сквад всё ещё ждёт код"
    assert int(row["v1_wait_days"]) > int(row["v2_wait_days"])

print(f"Людей: {len(team)} = {team_without_pm} в команде + PM")
print("Сквады: " + ", ".join(f"{s} — {units[s]}" for s in SQUADS) + "; общие роли — " + str(units["Общие роли"]))
print(f"Каналов общения: {channels(len(team))} (при 6 людях было бы {channels(6)})")
print(f"Инженеров на ревью у одного Tech Lead: {engineers}")
print(f"Дизайнер обслуживает платформ: 3 (iOS, Android, веб-кабинет)")
v1 = sum(int(r["v1_wait_days"]) for r in deps)
v2 = sum(int(r["v2_wait_days"]) for r in deps)
print(f"Ожидание другого сквада по трём фичам H02/H04/H06: {v1} → {v2} рабочих дней (оценка)")
print("OK")
