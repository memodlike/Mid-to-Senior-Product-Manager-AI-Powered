"""Offline cross-check of the Week 8 Hard submission."""
import csv
import json
import struct
from fractions import Fraction
from graphlib import TopologicalSorter
from pathlib import Path

import analysis

ROOT = Path(__file__).resolve().parent
STEPS = (1, 2, 3, 5, 8)


def records(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def snapshot(name):
    return json.loads((ROOT / "evidence" / name).read_text(encoding="utf-8"))


def priority(score):
    for threshold, name in ((2, "Highest"), (Fraction(5, 4), "High"),
                            (1, "Medium"), (Fraction(3, 5), "Low")):
        if score >= threshold:
            return name
    return "Lowest"


def ranked(scores):
    return sorted(scores, key=lambda k: (-Fraction(*scores[k]), -scores[k][0], int(k.split("-")[1])))


def png_size(path):
    data = path.read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", data[16:24])


def main():
    matrix = records("matrix.csv")
    baseline = {r["key"]: r for r in snapshot("jira-before.json")}
    observed = snapshot("jira-after.json")
    docs = {(c["row"], c["column"]): c["text"] for c in snapshot("google-docs-table.json")}
    keys = [r["jira_key"] for r in matrix]
    scores = {r["jira_key"]: (int(r["impact"]), int(r["effort_sp"])) for r in matrix}
    assert set(keys) == {f"CDP-{i}" for i in range(10, 25)}
    assert len(keys) == len(observed) == len(baseline) == 15
    assert keys == ranked(scores) == [r["key"] for r in observed]
    assert len(docs) == 80 and sum(sp for _, sp in scores.values()) == 60
    assert [docs[1,c] for c in range(1,6)] == ["Jira","Job Story","Impact","Effort (SP)","Impact/Effort"]
    handoff = (ROOT / "README.md").read_text()
    md_lines = set(handoff.splitlines())
    for rank, (r, actual) in enumerate(zip(matrix, observed), 1):
        key = r["jira_key"]
        impact, effort = scores[key]
        q = Fraction(impact, effort)
        original = baseline[key]
        assert 1 <= impact <= 5 and effort in STEPS
        assert int(r["rank"]) == rank == actual["rank"]
        assert r["job_story"] == actual["job_story"] == original["job_story"]
        assert original["summary"] == actual["summary"]
        assert original["effort"] == actual["effort"] == effort
        assert r["fraction"] == f"{impact}/{effort}"
        assert abs(Fraction(r["impact_per_effort"]) - q) <= Fraction(1, 2000000)
        assert priority(q) == actual["priority"] == r["jira_priority"]
        suffix = ("lowest","low","medium","high","highest")[impact-1]
        hyp = set(analysis.HYPOTHESES[key].split())
        assert set(actual["labels"]) == set(original["labels"]) | {f"impact-{impact}-{suffix}"} | hyp
        assert {l["label"] for l in actual["hypothesis_links"]} == hyp
        text = actual["description_markdown"]
        assert r["impact_rationale"] in text and f"место {rank} из 15" in text
        assert "Граф исполнения:" in text and all(f"({h.upper()})" in text for h in hyp)
        displayed = f"{float(q):.3f}".rstrip("0").rstrip(".").replace(".", ",")
        expected = [key, r["job_story"], str(impact), str(effort), displayed]
        assert [docs[rank+1,c] for c in range(1,6)] == expected
        step = STEPS.index(effort)
        alternatives = ((impact,effort),(max(1,impact-1),effort),(min(5,impact+1),effort),
                        (impact,STEPS[max(0,step-1)]),(impact,STEPS[min(len(STEPS)-1,step+1)]))
        positions = [ranked({**scores,key:pair}).index(key)+1 for pair in alternatives]
        assert "| " + " | ".join(map(str, [key, *positions])) + " |" in md_lines
        w, h = png_size(ROOT / "screenshots" / f"{rank:02d}-{key}.png")
        assert w >= 1400 and h >= 800
    assert Fraction(3,5) == Fraction("0.6")
    execution = records("execution.csv")
    deps = {r["key"]: set(filter(None, r["depends_on"].split(","))) for r in execution}
    sorter = TopologicalSorter(deps)
    sorter.prepare()
    assert set(sorter.get_ready()) == {"CDP-10","CDP-12"}
    assert set(TopologicalSorter(deps).static_order()) == set(keys)
    assert len(list((ROOT / "screenshots").glob("*.png"))) >= 16
    assert png_size(ROOT / "screenshots/00-ranked-backlog.png")[0] >= 1400
    assert sum(len(a["hypothesis_links"]) for a in observed) == 37

    # Extra part: schedule, ordinal checks and Monte Carlo are recomputed, not trusted.
    order, es, ls, total = analysis.schedule(scores_i := {k: v[0] for k, v in scores.items()},
                                             {k: v[1] for k, v in scores.items()}, deps)
    slack = {k: ls[k] - es[k] for k in keys}
    assert total == 38 and {k for k in keys if slack[k]} == {"CDP-10", "CDP-11", "CDP-15", "CDP-18"}
    assert (slack["CDP-18"], slack["CDP-10"], slack["CDP-15"]) == (8, 5, 2)
    assert order[:2] == ["CDP-10", "CDP-12"] and order[-1] == "CDP-24"
    assert analysis.critical_path({**{k: v[1] for k, v in scores.items()}, "CDP-19": 5}, deps)[0] == 35
    saved = records("schedule.csv")
    assert [r["key"] for r in saved] == order
    for r in saved:
        assert int(r["slack_sp"]) == slack[r["key"]]
    closure = {r["key"]: r["closure_ratio"] for r in saved}
    assert (closure["CDP-23"], closure["CDP-21"]) == ("49/51", "43/46")
    result = snapshot("analysis.json")
    assert result["tasks_in_ties"] == 11 and result["critical_path_sp"] == 38
    mc = analysis.monte_carlo(keys, scores_i, {k: v[1] for k, v in scores.items()})
    assert mc == result["monte_carlo"]["places"]
    assert mc["CDP-23"]["top3_share"] >= 0.7 and mc["CDP-19"]["median"] == 15
    for k in keys:
        m = mc[k]
        row = f"| {k} | {keys.index(k) + 1} | {m['median']:g} | {m['p10']}–{m['p90']} | {(round(m['top3_share'] * 1000) + 5) // 10}% |"
        assert row in md_lines, row
    pdf = ROOT / "Week8_Jabu_Impact-Effort.pdf"
    assert pdf.read_bytes()[:5] == b"%PDF-" and pdf.stat().st_size > 500_000
    print("OK: 15 Jira stories, 60 SP, exact rank and Priority, 80 Docs cells, "
          "15 sensitivity rows, 37 hypothesis links, critical path 38 SP, "
          "Monte Carlo 5000 runs, PDF, PNG files.")


if __name__ == "__main__":
    main()
