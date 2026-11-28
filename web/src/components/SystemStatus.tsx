import { useEffect, useState } from "react";
import { getCost, getHealth } from "../api";
import type { Cost, Health, Role } from "../types";

export default function SystemStatus({ preview }: { preview: Role | null }) {
  const [health, setHealth] = useState<Health | null>(null);
  const [cost, setCost] = useState<Cost | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    getHealth(preview).then(setHealth).catch(() => setError(true));
    getCost().then(setCost).catch(() => {});
  }, [preview]);

  return (
    <div className="view">
      <h2>System status</h2>
      <p className="lede">
        What this deployment is actually running on. The demo answers on templates, so it
        costs nothing per question.
      </p>

      {error && <div className="banner error" role="alert"><span>The API isn't reachable.</span></div>}

      {health && (
        <dl className="stats">
          <div><dt>Records</dt><dd>{health.records}</dd></div>
          <div><dt>Claims</dt><dd>{health.claims}</dd></div>
          <div><dt>Workspace</dt><dd className="good">{health.company ?? "—"}</dd></div>
          <div><dt>Model</dt><dd className="good">{health.model}</dd></div>
        </dl>
      )}

      {cost && (
        <dl className="stats">
          <div><dt>Model spend</dt><dd>${cost.usd.toFixed(4)}</dd></div>
          <div><dt>Budget cap</dt><dd>${cost.budget_usd.toFixed(2)}</dd></div>
          <div><dt>Model calls</dt><dd>{cost.calls}</dd></div>
          <div><dt>Remaining</dt><dd className="good">${cost.remaining_usd.toFixed(2)}</dd></div>
        </dl>
      )}

      <section className="panel">
        <h3>How this stays honest</h3>
        <ul className="items">
          <li><span className="kind">Answers</span><span className="item-value">a deterministic resolver, not a model</span></li>
          <li><span className="kind">Authority</span><span className="item-value">a column in the database, never inferred from tone</span></li>
          <li><span className="kind">Access</span><span className="item-value">filtered before ranking, so nothing leaks</span></li>
          <li><span className="kind">Model</span><span className="item-value">may only parse intent and rewrite prose</span></li>
        </ul>
      </section>
    </div>
  );
}
