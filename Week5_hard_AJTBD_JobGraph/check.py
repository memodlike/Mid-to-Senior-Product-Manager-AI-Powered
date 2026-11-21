"""Пересчёт всех чисел из README недели 5, уровень 3.

Запуск: python3 check.py — печатает «Все числа README сходятся», если каждое число совпадает.
"""
from math import ceil, sqrt

Z_A, Z_B = 1.959964, 0.841621  # alpha = 0.05 (двусторонний), мощность 80%


def opportunity(i, s):
    return i + max(i - s, 0)


def rice(reach, impact, confidence, effort):
    return reach * impact * confidence / effort


def n_per_group(p0, p1):
    pb = (p0 + p1) / 2
    top = Z_A * sqrt(2 * pb * (1 - pb)) + Z_B * sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return ceil(top ** 2 / (p1 - p0) ** 2)


# 1–2. Opportunity Score по ответам респондентов (I, S)
interviews = {"R1": (7, 6), "R2": (5, 7), "R3": (10, 8), "R4": (9, 8), "R5": (8, 9)}
assert {k: opportunity(*v) for k, v in interviews.items()} == {
    "R1": 8, "R2": 5, "R3": 12, "R4": 10, "R5": 8}

# 7. RICE
assert round(rice(62_500, 1, 0.8, 1.5)) == 33_333   # O1
assert round(rice(1_875, 1, 0.6, 0.5)) == 2_250     # O5
assert round(rice(1_875, 2, 0.8, 2.0)) == 1_500     # O4
assert round(rice(60 * 22, 3, 0.5, 2.5)) == 792     # O3
assert round(rice(3_200, 1, 0.5, 2.0)) == 800       # O2
assert round(rice(2_000, 1, 0.5, 1.0)) == 1_000     # O7
assert round(rice(2_400, 1, 0.4, 1.5)) == 640       # O6

# 9.3. Экономика парка R4
premium = 22 * 100_000 / 3                           # 3 полиса за 100 тыс. ₸
assert round(premium / 1000) == 733
assert [round(premium * (0.80 - lr)) for lr in (0.5, 0.6, 0.7, 0.8, 0.9)] == [
    220_000, 146_667, 73_333, 0, -73_333]
avg_euro = 5.9e9 / 29_000                            # средняя выплата по Европротоколу
assert round(avg_euro / 1000) == 203
assert round(premium * 0.8 / 1000, 1) == 586.7
assert round(premium * 0.8 / avg_euro, 1) == 2.9
assert [round(k * avg_euro / premium * 100, 1) for k in (2, 3, 4, 6)] == [55.5, 83.2, 111.0, 166.5]

# 10. O1: продление КАСКО до разрыва
dev_cost = 1.5 * 1_500_000
for lost, saved, cm_k, cm_m, payback in [
        (0.15, 23.8, 665, 7.98, 3.4), (0.30, 47.5, 1_330, 15.96, 1.7), (0.45, 71.3, 1_995, 23.94, 1.1)]:
    s = 3_167 * 0.05 * lost
    cm = s * 28_000
    assert round(s, 1) == saved
    assert round(cm / 1000) == cm_k
    assert round(cm * 12 / 1e6, 2) == cm_m
    assert round(dev_cost / cm, 1) == payback

# 10. O4: колл-центр
base_h = 625 * 0.5 * 3.5 * 8 / 60
after_h = 625 * 0.5 * 1.5 * 8 / 60
assert round(base_h, 1) == 145.8 and round(after_h, 1) == 62.5
assert round(base_h - after_h, 1) == 83.3
assert round((base_h - after_h) * 3_500 / 1000) == 292

# 11. Размеры выборки и сроки набора
assert n_per_group(0.90, 0.95) == 435
assert n_per_group(0.50, 0.35) == 170
assert round(2 * 435 / 3_167 * 30) == 8              # дней набора O1
assert round(2 * 170 / 625 * 30) == 16               # дней набора O4
assert 2 * 435 == 870 and 2 * 170 == 340

print("Все числа README сходятся.")
