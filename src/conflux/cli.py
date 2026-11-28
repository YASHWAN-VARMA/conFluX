"""Command line: ingest · ask · bench · serve · check.

    python -m conflux ingest
    python -m conflux ask "What is the current approved release window for Atlas checkout?" \\
        --role Staff --as-of 2026-08-12 --json
    python -m conflux bench --report
    python -m conflux serve
    python -m conflux check
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime

from . import bench as bench_mod
from .config import DB_PATH, LLM, ROOT
from .ingest import build_db, connect
from .schema import Answer


# ────────────────────────────────────────────────────────── human output
def render(answer: Answer) -> str:
    badge = {"answer": "APPROVED ANSWER", "uncertain": "NO APPROVED DECISION",
             "refuse": "RESTRICTED", "abstain": "NOT IN THE RECORD"}[str(answer.verdict)]
    out = [f"\n  {badge}", f"  {answer.text}", ""]
    if answer.citations:
        out.append("  evidence")
        for c in answer.citations:
            out.append(f"    {c.record_id:<5} {c.status:<9} {c.role_in_answer:<9} "
                       f"\"{c.quote[:92]}…\"")
    if answer.rejected:
        out.append(f"\n  considered and rejected ({len(answer.rejected)})")
        for c in answer.rejected[:6]:
            out.append(f"    {c.record_id:<5} {c.status:<10} {c.quote[:70]}")
    if answer.withheld:
        out.append(f"\n  withheld for this role: {answer.withheld.get('records')} record(s) "
                   f"(logged, not disclosed)")
    if answer.timeline:
        out.append("\n  timeline")
        for t in answer.timeline:
            if t["status"] in ("Approved", "Ratified"):
                out.append(f"    {t['at']}  {t['status']:<9} {str(t['value'])[:48]}")
    if answer.items:
        out.append("\n  records")
        for it in answer.items[:8]:
            out.append(f"    {it.get('record_id',''):<5} {it.get('status',''):<10} "
                       f"{str(it.get('value') or it.get('project'))[:52]}")
    if answer.ask_whom:
        out.append("\n  who to ask")
        for p in answer.ask_whom:
            out.append(f"    {p['name']} ({p['role']}) — {p['why']}")
    out.append(f"\n  as-of {str(answer.as_of)[:10]} · role {answer.role} · "
               f"confidence {answer.confidence:.2f} · {answer.latency_ms} ms · "
               f"parser {answer.intent.get('parser')}")
    return "\n".join(out)


def log_query(con: sqlite3.Connection, ans: Answer,
              company_id: str = "demo", user_id: str | None = None) -> None:
    con.execute(
        """INSERT INTO query_log (at, company_id, user_id, role, question, project_id,
                                  attribute, verdict, value, citations, withheld,
                                  parser, latency_ms)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (datetime.now().replace(microsecond=0).isoformat(), company_id, user_id,
         ans.role, ans.question, ans.project_id, ans.attribute, str(ans.verdict),
         ans.value, json.dumps(ans.evidence_ids), json.dumps(ans.withheld or {}),
         ans.intent.get("parser"), ans.latency_ms))
    con.commit()


# ────────────────────────────────────────────────────────── commands
def cmd_ingest(args: argparse.Namespace) -> int:
    """Load the demo workbook.

    On a fresh checkout this builds the database. On a live one it reloads ONLY
    the demo tenant: other companies, their accounts and their uploads are left
    alone. `--force` still does the full rebuild, for when that is what you want.
    """
    from .ingest import refresh_tenant

    if DB_PATH.exists() and not getattr(args, "force", False):
        try:
            con = connect()
            others = con.execute(
                "SELECT count(*) FROM company WHERE company_id<>'demo'").fetchone()[0]
            users = con.execute("SELECT count(*) FROM app_user").fetchone()[0]
        except SystemExit:
            others = users = 0
        meta = refresh_tenant()
        print("demo tenant refreshed" + (
            f" — kept {others} other workspace(s) and {users} account(s)"
            if others or users else ""))
    else:
        meta = build_db()
        print("index built (full rebuild)" if DB_PATH.exists() else "index built")
    for k, v in meta.items():
        print(f"  {k:<18} {v}")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    from .answers import answer_question
    con = connect()
    answer = answer_question(con, args.question, args.role, as_of=args.as_of,
                     project_id=args.project, attribute=args.attribute)

    if args.narrate == "llm":
        from .nlu import narrate
        polished = narrate(answer)
        if polished:
            answer.text = polished
        else:
            answer.text += "  (template wording: the model was unavailable or unsafe)"

    log_query(con, answer)
    if args.json:
        print(json.dumps(answer.to_dict(), indent=2))
    else:
        print(render(answer))
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    con = connect()
    result = bench_mod.run(con)
    s = result["summary"]
    print(f"\n  weighted score      {s['score']:.3f}   ({s['queries']} queries, "
          f"{s['answerable']} answerable)")
    print(f"  verdict accuracy    {s['verdict_accuracy']:.1%}")
    print(f"  value accuracy      {s['value_accuracy']:.1%}")
    print(f"  previous value      {s['previous_accuracy']:.1%}")
    print(f"  reason F1           {s['reason_f1']:.2f}")
    print(f"  evidence score      {s['evidence_score']:.2f}")
    print(f"  unauthorized cites  {s['leaks']}")
    print(f"  latency             p50 {s['p50_latency_ms']} ms · "
          f"max {s['max_latency_ms']} ms")
    for r in result["rows"]:
        if r["result"]["score"] < 1.0:
            print(f"    ! {r['query_id']} scored {r['result']['score']:.2f}")

    if args.report:
        sweep = bench_mod.temporal_sweep(con)
        out = ROOT / "docs" / "EVALUATION.md"
        bench_mod.report_markdown(result, sweep, out)
        print(f"\n  wrote {out.relative_to(ROOT)} ({len(sweep)} projects swept)")
    return 0 if s["leaks"] == 0 else 1


def cmd_check(args: argparse.Namespace) -> int:
    from .llm import CLIENT
    from .nlu import available_vocabulary
    ok = True
    print("\n  config")
    print(f"    database        {DB_PATH}  "
          f"({'exists' if DB_PATH.exists() else 'MISSING - run ingest'})")
    for i, prov in enumerate(LLM.describe()):
        print(f"    {(  'providers' if i == 0 else ''):<15} {prov['name']}: {prov['models']}")
        print(f"    {'':<15} {prov['base_url']}")
        print(f"    {'':<15} key {prov['key']}")
    if not LLM.describe():
        print("    providers       (none — set OFFLINE=1 for template mode)")
    print(f"    offline         {LLM.offline}")
    try:
        con = connect()
        counts = {k: con.execute(f"SELECT count(*) FROM {k}").fetchone()[0]
                  for k in ("record", "claim", "project", "person")}
        print("\n  data")
        for k, v in counts.items():
            print(f"    {k:<15} {v}")
        projects, attrs = available_vocabulary(con)
        print(f"    attributes      {len(attrs)}: {', '.join(attrs)}")
    except SystemExit:
        ok = False
    print("\n  llm")
    print(f"    {CLIENT.stats()}")
    print(f"\n  {'OK' if ok else 'INCOMPLETE'}")
    return 0 if ok else 1


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn
    uvicorn.run("conflux.api:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="conflux", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    ing = sub.add_parser("ingest", help="build the index from the workbook (destructive)")
    ing.add_argument("--force", action="store_true",
                     help="wipe the database even if accounts/uploads exist")
    ing.set_defaults(fn=cmd_ingest)

    a = sub.add_parser("ask", help="ask one question")
    a.add_argument("question")
    a.add_argument("--role", default="Staff", choices=["External", "Staff", "Manager"])
    a.add_argument("--as-of", dest="as_of", default=None,
                   help="ISO timestamp; defaults to the latest record")
    a.add_argument("--project", default=None, help="e.g. P001")
    a.add_argument("--attribute", default=None, help="e.g. 'release window'")
    a.add_argument("--narrate", default="template", choices=["template", "llm"])
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=cmd_ask)

    b = sub.add_parser("bench", help="score against the 14 practice queries")
    b.add_argument("--report", action="store_true", help="also write docs/EVALUATION.md")
    b.set_defaults(fn=cmd_bench)

    c = sub.add_parser("check", help="show config, data and cache state")
    c.set_defaults(fn=cmd_check)

    s = sub.add_parser("serve", help="run the HTTP API")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--reload", action="store_true")
    s.set_defaults(fn=cmd_serve)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
