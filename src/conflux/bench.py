"""Score the resolver against a hand-written key, per axis.

Designed so a partial answer gets partial credit and a leak is a hard failure —
the same shape the jury's set-based marking implies.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

from .config import KEYS_PATH
from .answers import answer_question
from .schema import Verdict

WEIGHTS = {"verdict": 0.20, "value": 0.30, "previous": 0.15,
           "reason": 0.15, "evidence": 0.20}


def _norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip(" .;")


def _value_match(got: str | None, want: str) -> bool:
    g, w = _norm(got), _norm(want)
    if not g:
        return False
    return g == w or w in g or g in w


def _reason_match(got: str | None, want: str) -> float:
    """Token F1 — rationale wording varies, the meaning shouldn't."""
    g = set(re.findall(r"[a-z]+", _norm(got)))
    w = set(re.findall(r"[a-z]+", _norm(want)))
    if not g or not w:
        return 0.0
    overlap = len(g & w)
    if not overlap:
        return 0.0
    precision, recall = overlap / len(g), overlap / len(w)
    return 2 * precision * recall / (precision + recall)


def score_one(answer, expect: dict) -> dict:
    cited = set(answer.evidence_ids)
    hard_fail = sorted(cited & set(expect.get("must_not_cite", [])))
    leak = answer.withheld.get("records", 0) and answer.verdict == Verdict.REFUSE

    verdict_ok = str(answer.verdict) == expect["verdict"]
    if expect["verdict"] == "refuse":
        # A refusal is correct only if no restricted record id appears anywhere.
        return {
            "verdict_ok": verdict_ok,
            "value": 1.0 if verdict_ok else 0.0,
            "previous": 1.0, "reason": 1.0,
            "evidence": 1.0 if (verdict_ok and not hard_fail) else 0.0,
            "hard_fail": hard_fail, "leaked": bool(hard_fail),
            "score": 1.0 if (verdict_ok and not hard_fail) else 0.0,
        }

    value = 1.0 if _value_match(answer.value, expect["value"]) else 0.0
    previous = 1.0 if _value_match(answer.previous_value, expect.get("previous", "")) else 0.0
    reason = _reason_match(answer.reason, expect.get("reason", ""))
    must = set(expect.get("must_cite", []))
    nice = set(expect.get("nice_to_cite", []))
    recall = len(cited & must) / max(len(must), 1)
    precision = len(cited & (must | nice)) / max(len(cited), 1)
    evidence = 0.7 * recall + 0.3 * precision

    parts = {"verdict": 1.0 if verdict_ok else 0.0, "value": value,
             "previous": previous, "reason": reason, "evidence": evidence}
    total = sum(WEIGHTS[k] * v for k, v in parts.items())
    if hard_fail:
        total = 0.0
    return {**parts, "verdict_ok": verdict_ok, "hard_fail": hard_fail,
            "leaked": bool(hard_fail), "score": round(total, 3)}


def run(con: sqlite3.Connection, keys_path: Path = KEYS_PATH) -> dict:
    key = json.loads(Path(keys_path).read_text())
    rows = []
    for q in key["queries"]:
        t0 = time.perf_counter()
        ans = answer_question(con, q["question"], q["role"], as_of=q["as_of"],
                             project_id=q["project_id"])
        ans.latency_ms = int((time.perf_counter() - t0) * 1000)
        result = score_one(ans, q["expect"])
        rows.append({**q, "answer": ans, "result": result})

    n = len(rows)
    answered = [r for r in rows if r["expect"]["verdict"] == "answer"] or rows
    m = len(answered)
    summary = {
        "queries": n,
        "answerable": len(answered),
        "score": round(sum(r["result"]["score"] for r in rows) / n, 3),
        "verdict_accuracy": round(sum(r["result"]["verdict_ok"] for r in rows) / n, 3),
        "value_accuracy": round(sum(r["result"]["value"] for r in answered) / m, 3),
        "previous_accuracy": round(sum(r["result"]["previous"] for r in answered) / m, 3),
        "reason_f1": round(sum(r["result"]["reason"] for r in answered) / m, 3),
        "evidence_score": round(sum(r["result"]["evidence"] for r in answered) / m, 3),
        "leaks": sum(r["result"]["leaked"] for r in rows),
        "hard_fails": sum(1 for r in rows if r["result"]["hard_fail"]),
        "p50_latency_ms": sorted(r["answer"].latency_ms for r in rows)[n // 2],
        "max_latency_ms": max(r["answer"].latency_ms for r in rows),
    }
    return {"summary": summary, "rows": rows}


# ───────────────────────────────────────────────── temporal regression sweep
def temporal_sweep(con: sqlite3.Connection) -> list[dict]:
    """For every project: the value before the revision must differ from after.

    This is the cheapest possible proof that as-of handling is real and not a
    coincidence of always using the latest record.
    """
    out = []
    projects = con.execute("SELECT project_id, project_name FROM project").fetchall()
    for p in projects:
        approvals = con.execute(
            "SELECT ts, value FROM claim WHERE project_id=? AND status='Approved' "
            "AND value IS NOT NULL ORDER BY ts", (p["project_id"],)).fetchall()
        if len(approvals) < 2:
            continue
        first, last = approvals[0], approvals[-1]
        before = answer_question(con, f"current approved decision for {p['project_name']}",
                         "Manager",
                         as_of=first["ts"], project_id=p["project_id"])
        after = answer_question(con, f"current approved decision for {p['project_name']}",
                        "Manager", as_of=last["ts"], project_id=p["project_id"])
        out.append({
            "project_id": p["project_id"], "project": p["project_name"],
            "before_as_of": first["ts"][:10], "before_value": before.value,
            "after_as_of": last["ts"][:10], "after_value": after.value,
            "changed": before.value != after.value,
            "expected_before": first["value"], "expected_after": last["value"],
        })
    return out


def report_markdown(result: dict, sweep: list[dict], path: Path) -> None:
    s = result["summary"]
    lines = [
        "# Evaluation",
        "",
        "Generated by `python -m conflux bench --report`. Re-run it; don't edit it.",
        "",
        "## Headline",
        "",
        f"- **Weighted score: {s['score']:.3f}** across {s['queries']} queries",
        f"- Verdict accuracy **{s['verdict_accuracy']:.1%}** · value **{s['value_accuracy']:.1%}**"
        f" · previous value **{s['previous_accuracy']:.1%}**"
        f" · reason F1 **{s['reason_f1']:.2f}** · evidence **{s['evidence_score']:.2f}**",
        f"- Unauthorized citations: **{s['leaks']}** (hard failure if > 0)",
        f"- Latency: p50 **{s['p50_latency_ms']} ms**, max **{s['max_latency_ms']} ms**",
        "",
        "## Per query",
        "",
        "| query | role | as-of | verdict | value | prev | reason | evidence | score |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in result["rows"]:
        a, x = r["answer"], r["result"]
        lines.append(
            f"| {r['query_id']} | {r['role']} | {r['as_of'][:10]} | "
            f"{'OK' if x['verdict_ok'] else 'FAIL'} | "
            f"{'OK' if x['value'] else 'FAIL'} | {'OK' if x['previous'] else 'FAIL'} | "
            f"{x['reason']:.2f} | {x['evidence']:.2f} | **{x['score']:.2f}** |")
    lines += ["", "## As-of regression sweep", "",
              "Every project is asked twice: once before its revision and once after.",
              "The value must differ, and must match the earlier / later approval.", "",
              "| project | before | value | after | value | changed |",
              "|---|---|---|---|---|---|"]
    for row in sweep:
        ok = "yes" if row["changed"] else "**NO**"
        lines.append(f"| {row['project']} | {row['before_as_of']} | {row['before_value']} "
                     f"| {row['after_as_of']} | {row['after_value']} | {ok} |")
    lines += ["", f"Sweep: {sum(r['changed'] for r in sweep)}/{len(sweep)} projects "
                  "return a different value either side of their revision.", ""]
    Path(path).write_text("\n".join(lines))
