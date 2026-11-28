import { useCallback, useEffect, useRef, useState } from "react";
import { getCost, getUploads, uploadWorkbook } from "../api";
import type { Cost, Me, UploadResult, UploadRow } from "../types";

export default function WorkspacePanel({
  me,
  onUploaded,
}: {
  me: Me;
  onUploaded: () => void;
}) {
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<UploadRow[]>([]);
  const [cost, setCost] = useState<Cost | null>(null);
  const [drag, setDrag] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const canUpload = me.user?.role === "admin" || me.user?.role === "manager";

  const refresh = useCallback(async () => {
    try {
      const [u, c] = await Promise.all([getUploads(), getCost()]);
      setHistory(u.uploads);
      setCost(c);
    } catch {
      /* non-fatal */
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const send = async (file: File) => {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await uploadWorkbook(file);
      setResult(res);
      onUploaded();
      void refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "upload failed");
    } finally {
      setBusy(false);
    }
  };

  const pick = (files: FileList | null) => {
    const f = files?.[0];
    if (f) void send(f);
  };

  return (
    <div className="workspace">
      <div className="ws-head">
        <div>
          <h2>{me.company.name}</h2>
          <p className="muted">
            Signed in as {me.user?.name} · <span className="role-badge">{me.user?.role}</span>
          </p>
        </div>
        {cost && (
          <div className="cost" title="Model spend is capped; the demo runs on templates">
            model spend <b>${cost.usd.toFixed(3)}</b>
            <span className="muted"> / ${cost.budget_usd.toFixed(2)} cap</span>
          </div>
        )}
      </div>

      <section className="panel">
        <h3>Upload a workbook</h3>
        <p className="muted">
          An <code>.xlsx</code> with the sheets <code>People</code>, <code>Projects</code>,{" "}
          <code>Documents</code>, <code>Messages</code>, <code>Tasks</code>,{" "}
          <code>Meetings</code>. Uploading <b>replaces</b> this workspace&apos;s records.
        </p>

        <div
          className={"dropzone" + (drag ? " over" : "") + (busy ? " busy" : "")}
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDrag(false);
            pick(e.dataTransfer.files);
          }}
          onClick={() => !busy && fileInput.current?.click()}
        >
          <input
            ref={fileInput}
            type="file"
            accept=".xlsx,.xlsm"
            hidden
            onChange={(e) => pick(e.target.files)}
          />
          {busy ? (
            <span>reading and extracting claims…</span>
          ) : (
            <>
              <strong>Drop a workbook here</strong>
              <span className="muted">or click to choose · max 25 MB</span>
            </>
          )}
        </div>

        {!canUpload && (
          <p className="banner warn">
            Your role is <b>{me.user?.role}</b>. Only an admin or manager can upload.
          </p>
        )}
        {error && <p className="banner error">{error}</p>}
      </section>

      {result && <IngestionReport result={result} />}

      {history.length > 0 && (
        <section className="panel">
          <h3>Upload history</h3>
          <ul className="uploads">
            {history.map((u) => (
              <li key={u.upload_id}>
                <span className={`st ${u.status}`}>{u.status}</span>
                <span className="uname">{u.filename}</span>
                <span className="muted">{u.created_at.replace("T", " ")}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {me.team && me.team.length > 0 && (
        <section className="panel">
          <h3>Team ({me.team.length})</h3>
          <ul className="team">
            {me.team.map((t) => (
              <li key={t.user_id}>
                <b>{t.name}</b>
                <span className="role-badge">{t.role}</span>
                <span className="muted">{t.email}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function IngestionReport({ result }: { result: UploadResult }) {
  const r = result.report;
  const pct = r.coverage.percent;
  return (
    <section className="panel report">
      <h3>
        Ingestion report
        <span className={`st ${result.status}`}>{result.status}</span>
      </h3>

      <div className="stats">
        <Stat label="records" value={r.records} />
        <Stat label="projects" value={r.projects} />
        <Stat label="people" value={r.people} />
        <Stat label="claims" value={r.claims} />
        <Stat label="rule-based" value={r.claims_by_rule} />
        <Stat label="from model" value={r.claims_by_model} />
      </div>

      <div className="coverage">
        <div className="cov-bar">
          <div className="cov-fill" style={{ width: `${pct}%` }} />
        </div>
        <span>
          <b>{r.coverage.documents_with_claim}</b> of {r.coverage.documents} documents
          produced a claim ({pct}%)
        </span>
      </div>

      {r.needs_review_count > 0 && (
        <div className="banner warn">
          <b>{r.needs_review_count} document(s) need review.</b> They are stored and
          citable, but will not answer questions until a claim is confirmed.
          {r.needs_review.length > 0 && (
            <span className="muted"> · {r.needs_review.slice(0, 8).join(", ")}</span>
          )}
        </div>
      )}

      {r.warnings.map((w, i) => (
        <p className="banner warn" key={i}>{w}</p>
      ))}

      {r.attributes && r.attributes.length > 0 && (
        <p className="muted">
          Attributes found: {r.attributes.join(" · ")}
        </p>
      )}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="stat">
      <span className="sv">{value}</span>
      <span className="sl">{label}</span>
    </div>
  );
}
