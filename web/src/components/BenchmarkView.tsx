import { useEffect, useState } from "react";
import { getBench } from "../api";
import type { BenchResult } from "../types";

export default function BenchmarkView() {
  const [data, setData] = useState<BenchResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getBench()
      .then(setData)
      .catch(() => setError("Could not load the benchmark."));
  }, []);

  const s = data?.summary ?? {};
  return (
    <div className="view">
      <h2>Benchmark</h2>
      <p className="lede">
        The organiser&apos;s 14 practice queries, scored against a hand-written key. Runs on the
        server against the demo workspace.
      </p>
      {error && <div className="banner error" role="alert"><span>{error}</span></div>}
      {!data && !error && <div className="skeleton"><div /><div /></div>}

      {data && (
        <>
          <dl className="stats">
            <div><dt>Weighted score</dt><dd className="good">{(s.score ?? 0).toFixed(3)}</dd></div>
            <div><dt>Verdict accuracy</dt><dd>{Math.round((s.verdict_accuracy ?? 0) * 100)}%</dd></div>
            <div><dt>Value accuracy</dt><dd>{Math.round((s.value_accuracy ?? 0) * 100)}%</dd></div>
            <div><dt>Reason F1</dt><dd>{(s.reason_f1 ?? 0).toFixed(2)}</dd></div>
            <div><dt>Unauthorized cites</dt>
              <dd className={s.leaks ? "bad" : "good"}>{s.leaks ?? 0}</dd></div>
            <div><dt>Latency p50</dt><dd>{s.p50_latency_ms ?? 0} ms</dd></div>
          </dl>

          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Query</th><th>Role</th><th>As of</th><th>Verdict</th><th>Value</th><th>Score</th></tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr key={r.query_id}>
                    <td>{r.query_id}</td>
                    <td>{r.role}</td>
                    <td>{r.as_of.slice(0, 10)}</td>
                    <td className={`vtag ${r.verdict}`}>{r.verdict}</td>
                    <td>{r.value ?? "—"}</td>
                    <td>{r.score.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
