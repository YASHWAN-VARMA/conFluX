import { useCallback, useEffect, useRef, useState } from "react";
import { getCost, getReview, getUploads, uploadWorkbook } from "../api";
import type { Cost, Me, Project, ReviewRecord, UploadResult, UploadRow } from "../types";
import ComposerPanel from "./ComposerPanel";
import ReviewPanel from "./ReviewPanel";
import TeamPanel from "./TeamPanel";
import { shortId } from "../lib/format";

export default function WorkspaceView({
  me,
  projects,
  onChanged,
}: {
  me: Me;
  projects: Project[];
  onChanged: () => void;
}) {
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<UploadRow[]>([]);
  const [cost, setCost] = useState<Cost | null>(null);
  const [review, setReview] = useState<ReviewRecord[]>([]);
  const [drag, setDrag] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const canUpload = me.user?.role === "admin" || me.user?.role === "manager";

  const refresh = useCallback(async () => {
    try {
      const [u, c, r] = await Promise.all([getUploads(), getCost(), getReview()]);
      setHistory(u.uploads);
      setCost(c);
      setReview(r.records);
    } catch {
      /* non-fatal */
    }
  }, []);

  const refreshAll = useCallback(() => {
    void refresh();
    onChanged();
  }, [refresh, onChanged]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const send = async (file: File) => {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await uploadWorkbook(file));
      refreshAll();
    } catch (e) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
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
    <div className="view">
      <div className="ws-head">
        <div>
          <h2>{me.company.name}</h2>
          <p className="lede" style={{ margin: "6px 0 0" }}>
            Signed in as {me.user?.name} · <span className="role-badge">{me.user?.role}</span>
          </p>
        </div>
        {cost && (
          <div className="cost" title="Model spend is capped; the demo runs on templates">
            model spend <b>${cost.usd.toFixed(3)}</b> / ${cost.budget_usd.toFixed(2)}
          </div>
        )}
      </div>

      <section className="panel" style={{ marginTop: 20 }}>
        <h3>Upload a workbook</h3>
        <p className="muted">
          An <code>.xlsx</code> with the sheets <code>People</code>, <code>Projects</code>,{" "}
          <code>Documents</code>, <code>Messages</code>, <code>Tasks</code>,{" "}
          <code>Meetings</code>. Uploading <b>replaces</b> this workspace&apos;s records.
        </p>

        <div
          className={"dropzone" + (drag ? " over" : "") + (busy ? " busy" : "")}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); }}
          onClick={() => !busy && fileInput.current?.click()}
        >
          <input
            ref={fileInput} type="file" accept=".xlsx,.xlsm" hidden
            onChange={(e) => pick(e.target.files)}
          />
          {busy ? (
            <span className="muted">reading and extracting claims…</span>
          ) : (
            <>
              <strong>Drop a workbook here</strong>
              <span className="muted">or click to choose · max 25 MB</span>
            </>
          )}
        </div>

        {!canUpload && (
          <p className="banner warn" style={{ marginTop: 14 }}>
            Your role is <b>{me.user?.role}</b>. Only an admin or manager can upload.
          </p>
        )}
        {error && <p className="banner error" style={{ marginTop: 14 }}>{error}</p>}
      </section>

      {result && <IngestionReport result={result} />}

      <ComposerPanel projects={projects} onAdded={refreshAll} />
      <ReviewPanel records={review} onChanged={refreshAll} />
      <TeamPanel me={me} onChanged={refreshAll} />

      {history.length > 0 && (
        <section className="panel">
          <h3>Upload history</h3>
          <ul className="uploads">
            {history.map((u) => (
              <li key={u.upload_id}>
                <span className={`vtag ${u.status === "ok" ? "answer" : "uncertain"}`}>
                  {u.status}
                </span>
                <span className="uname">{u.filename}</span>
                <span className="kind">{u.created_at.replace("T", " ")}</span>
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
    <section className="panel">
      <h3>
        Ingestion report
        <span className={`vtag ${result.status === "ok" ? "answer" : "uncertain"}`}>
          {result.status}
        </span>
      </h3>

      <div className="stat-grid">
        <Stat label="records" value={r.records} />
        <Stat label="projects" value={r.projects} />
        <Stat label="people" value={r.people} />
        <Stat label="claims" value={r.claims} />
        <Stat label="rule-based" value={r.claims_by_rule} />
        <Stat label="suggestions" value={r.suggestions ?? 0} />
      </div>

      <div className="coverage">
        <div className="cov-bar"><div className="cov-fill" style={{ width: `${pct}%` }} /></div>
        <span>
          <b>{r.coverage.documents_with_claim}</b> of {r.coverage.documents} documents produced
          a claim ({pct}%)
        </span>
      </div>

      {r.needs_review_count > 0 && (
        <p className="banner warn" style={{ marginTop: 14 }}>
          <b>{r.needs_review_count} document(s) need review.</b> They are stored and citable,
          but will not answer questions until a claim is confirmed.
          {r.needs_review.length > 0 && (
            <span className="kind">
              {" "}· {r.needs_review.slice(0, 8).map(shortId).join(", ")}
            </span>
          )}
        </p>
      )}

      {r.warnings.map((w, i) => (
        <p className="banner warn" key={i} style={{ marginTop: 10 }}>{w}</p>
      ))}

      {r.attributes && r.attributes.length > 0 && (
        <p className="hint">Attributes found: {r.attributes.join(" · ")}</p>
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
