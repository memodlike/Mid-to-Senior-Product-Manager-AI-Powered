"""Extra analysis for Week 8 Hard: schedule, ordinal-scale checks, Monte Carlo.

Run from this folder: python3 analysis.py
Writes schedule.csv and evidence/analysis.json. Offline, standard library only.
"""
import csv
import json
import random
import statistics
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = (1, 2, 3, 5, 8)
SEED, RUNS = 42, 5000
HYPOTHESES = {
    "CDP-10": "h02 h04 h06", "CDP-11": "h02 h04 h06", "CDP-12": "h02 h04 h06",
    "CDP-13": "h02 h04 h06", "CDP-14": "h02 h04", "CDP-15": "h02 h06",
    "CDP-16": "h04 h06", "CDP-17": "h02 h04 h06", "CDP-18": "h04",
    "CDP-19": "h02 h06", "CDP-20": "h02 h06", "CDP-21": "h02 h04 h06",
    "CDP-22": "h02 h06", "CDP-23": "h02 h04 h06", "CDP-24": "h02 h04 h06",
}


def load():
    with (ROOT / "matrix.csv").open(encoding="utf-8") as f:
        matrix = list(csv.DictReader(f))
    with (ROOT / "execution.csv").open(encoding="utf-8") as f:
        execution = list(csv.DictReader(f))
    impact = {r["jira_key"]: int(r["impact"]) for r in matrix}
    effort = {r["jira_key"]: int(r["effort_sp"]) for r in matrix}
    deps = {r["key"]: set(filter(None, r["depends_on"].split(","))) for r in execution}
    return matrix, impact, effort, deps


def num(key):
    return int(key.split("-")[1])


def rank_by(keys, score, impact):
    return sorted(keys, key=lambda k: (-score(k), -impact[k], num(k)))


def ancestors(key, deps, acc=None):
    acc = set() if acc is None else acc
    for d in deps[key]:
        if d not in acc:
            acc.add(d)
            ancestors(d, deps, acc)
    return acc


def schedule(impact, effort, deps):
    """Greedy feasible order (best I/E among ready tasks) plus CPM on Story Points."""
    order, left = [], set(deps)
    while left:
        ready = [k for k in left if deps[k] <= set(order)]
        best = rank_by(ready, lambda k: Fraction(impact[k], effort[k]), impact)[0]
        order.append(best)
        left.remove(best)
    succ = {k: {j for j in deps if k in deps[j]} for k in deps}
    es, ef = {}, {}
    for k in order:
        es[k] = max((ef[d] for d in deps[k]), default=0)
        ef[k] = es[k] + effort[k]
    total = max(ef.values())
    ls = {}
    for k in reversed(order):
        ls[k] = min((ls[s] for s in succ[k]), default=total) - effort[k]
    return order, es, ls, total


def critical_path(effort, deps):
    memo = {}

    def longest(k):
        if k not in memo:
            best = (effort[k], [k])
            for d in deps[k]:
                v, path = longest(d)
                if v + effort[k] > best[0]:
                    best = (v + effort[k], path + [k])
            memo[k] = best
        return memo[k]
    return max((longest(k) for k in deps), key=lambda x: x[0])


def monte_carlo(keys, impact, effort):
    rng = random.Random(SEED)
    places = {k: [] for k in keys}
    for _ in range(RUNS):
        trial = {}
        for k in keys:
            i = min(5, max(1, impact[k] + rng.choice((-1, 0, 1))))
            s = STEPS.index(effort[k])
            s = STEPS[min(4, max(0, s + rng.choice((-1, 0, 1))))]
            trial[k] = (i, s)
        tri = {k: v[0] for k, v in trial.items()}
        for n, k in enumerate(rank_by(keys, lambda k: Fraction(*trial[k]), tri), 1):
            places[k].append(n)

    def pct(a, p):
        a = sorted(a)
        return a[int(p * (len(a) - 1))]
    return {k: {"median": statistics.median(v), "p10": pct(v, .1), "p90": pct(v, .9),
                "min": min(v), "max": max(v),
                "top3_share": round(sum(x <= 3 for x in v) / RUNS, 3)}
            for k, v in places.items()}


def main():
    matrix, impact, effort, deps = load()
    keys = [r["jira_key"] for r in matrix]
    order, es, ls, total = schedule(impact, effort, deps)
    length, path = critical_path(effort, deps)
    assert length == total
    rows = []
    for k in order:
        clos = ancestors(k, deps) | {k}
        ci, ce = sum(impact[x] for x in clos), sum(effort[x] for x in clos)
        rows.append({
            "key": k, "ie_rank": keys.index(k) + 1, "feasible_step": order.index(k) + 1,
            "impact": impact[k], "effort_sp": effort[k],
            "earliest_start_sp": es[k], "latest_start_sp": ls[k], "slack_sp": ls[k] - es[k],
            "critical": "yes" if ls[k] == es[k] else "no",
            "unblocks": sum(1 for j in deps if k in ancestors(j, deps)),
            "closure_impact": ci, "closure_sp": ce,
            "closure_ratio": f"{ci}/{ce}", "closure_ratio_value": round(ci / ce, 3),
            "hypotheses": HYPOTHESES[k],
        })
    with (ROOT / "schedule.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    ties = Counter(str(Fraction(impact[k], effort[k])) for k in keys)
    alt = {}
    for name, score in (("i_times_e", lambda k: impact[k] * effort[k]),
                        ("i_squared_over_e", lambda k: Fraction(impact[k] ** 2, effort[k]))):
        o = rank_by(keys, score, impact)
        alt[name] = {k: o.index(k) + 1 for k in keys}
    shorter = dict(effort, **{"CDP-19": 5})
    descoped = critical_path(shorter, deps)[0]
    only = {h: [k for k in keys if HYPOTHESES[k] == h] for h in ("h02", "h04", "h06")}
    gate = {p: round(p * p, 3) for p in (0.5, 0.7, 0.8, round(10 / 12, 4))}
    result = {
        "critical_path_sp": length, "critical_path": path,
        "critical_path_if_cdp19_is_5sp": descoped,
        "feasible_order": order,
        "tied_quotients": {q: n for q, n in ties.items() if n > 1},
        "tasks_in_ties": sum(n for n in ties.values() if n > 1),
        "alternative_rankings": alt,
        "monte_carlo": {"seed": SEED, "runs": RUNS, "places": monte_carlo(keys, impact, effort)},
        "tasks_serving_one_hypothesis_only": only,
        "two_of_two_pass_probability": gate,
        "nielsen_landauer_two_users": round(1 - (1 - 0.31) ** 2, 3),
    }
    (ROOT / "evidence" / "analysis.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"critical path {length} SP: {' → '.join(path)}; with CDP-19 at 5 SP: {descoped} SP")
    print("feasible order:", ", ".join(order))
    print(f"tasks in tied quotients: {result['tasks_in_ties']} of 15")
    for k in keys:
        m = result["monte_carlo"]["places"][k]
        print(f"{k}: median {m['median']}, p10–p90 {m['p10']}–{m['p90']}, top-3 {m['top3_share']:.1%}")


if __name__ == "__main__":
    main()
