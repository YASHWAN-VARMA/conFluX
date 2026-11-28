import Link from "../components/Link";
import StarfieldOCluster from "../components/StarfieldOCluster";
import type { Me } from "../types";

const STATS = [
  ["670", "records ingested"],
  ["240", "claims resolved"],
  ["14/14", "benchmark queries"],
  ["0", "unauthorised citations"],
];

const VERDICTS = [
  ["answer", "Answered", "One approved record, cited, with the value it replaced."],
  ["uncertain", "Unconfirmed", "Evidence exists but nothing is authoritative yet."],
  ["refuse", "Not available", "Above your access, or not in the record — same sentence either way."],
  ["abstain", "Not in the record", "Nothing supports the question. It says so instead of guessing."],
];

const STEPS = [
  ["Ingest", "A workbook of documents, messages, tasks and minutes becomes a claim ledger: project, attribute, value, status, timestamp, and what it replaced."],
  ["Resolve", "Access, then time, then authority, then supersession. The order is fixed, the rules are in code, and the same inputs always give the same answer."],
  ["Cite", "Every claim carries a record id and a verbatim quote. What lost — the draft, the rumour, the rejected alternative — stays visible underneath."],
];

export default function Landing({ me }: { me: Me | null }) {
  const signedIn = Boolean(me?.authenticated);
  return (
    <div className="site">
      <StarfieldOCluster dim />

      <header className="site-nav">
        <Link to="/" className="brand" aria-label="conFluX home">
          <span className="brand-dot" aria-hidden="true" />
          conFlu<b>X</b>
        </Link>
        <nav className="site-links" aria-label="Sections">
          <a href="#problem">Problem</a>
          <a href="#how">How it works</a>
          <a href="#honesty">What it won&apos;t do</a>
        </nav>
        <div className="site-actions">
          {signedIn ? (
            <>
              <span className="company-tag">{me?.company.name}</span>
              <Link to="/app" className="btn-primary">Open workspace</Link>
            </>
          ) : (
            <>
              <Link to="/login" className="link-quiet">Sign in</Link>
              <Link to="/signup" className="btn-ghost">Create workspace</Link>
            </>
          )}
        </div>
      </header>

      <main>
        <section className="hero-site">
          <p className="eyebrow">INNOVEDAM 2026 · Track PS-01 “The Missing Context”</p>
          <h1>
            Your company already made the decision.
            <br />
            <span>conFluX finds the one that still counts.</span>
          </h1>
          <p className="lede-site">
            An organisational-memory engine that answers from the approved record — with the
            value it superseded, the reason it changed, and a citation for every claim.
          </p>

          <div className="hero-ctas">
            <Link to="/app" className="btn-primary xl" data-ring-anchor>
              {signedIn ? "Open your workspace" : "Open the live demo"}
              <span aria-hidden="true">→</span>
            </Link>
            {signedIn ? (
              <Link to="/app?view=workspace" className="btn-ghost xl">Upload records</Link>
            ) : (
              <Link to="/signup" className="btn-ghost xl">Create a workspace</Link>
            )}
          </div>
          <p className="micro">
            Read-only demo, no signup. Runs on the organiser&apos;s dataset — 20 projects,
            103 people, one truth per decision.
          </p>

          <dl className="stat-strip">
            {STATS.map(([v, l]) => (
              <div key={l}>
                <dt>{l}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="band-section" id="problem">
          <div className="section-head">
            <p className="kicker">The problem</p>
            <h2>Monday, 9:04am. Priya left on Friday.</h2>
            <p className="sub">
              She knew why the release moved, and which document was real. It was written
              down in seven places, and three of them disagree.
            </p>
          </div>

          <div className="record-grid">
            <article className="record-card winner">
              <header>
                <span className="stamp approved">Approved</span>
                <span className="rid">D003</span>
                <span className="when">8 Aug</span>
              </header>
              <p className="record-value">Tuesday 10:00</p>
              <p className="record-note">
                Replaces <s>Friday 18:00</s> — customer acceptance criteria changed.
              </p>
            </article>
            <article className="record-card loser">
              <header>
                <span className="stamp superseded">Superseded</span>
                <span className="rid">D002</span>
                <span className="when">5 Aug</span>
              </header>
              <p className="record-value">Friday 18:00</p>
              <p className="record-note">Was approved — until D003 replaced it.</p>
            </article>
            <article className="record-card loser">
              <header>
                <span className="stamp chatter">Chatter</span>
                <span className="rid">M010</span>
                <span className="when">6 Aug</span>
              </header>
              <p className="record-value">Friday 18:00</p>
              <p className="record-note">
                A message repeating the old window. Similarity search loves this one.
              </p>
            </article>
          </div>
          <p className="record-foot">
            Three records mention the release window. Only one is authoritative — and
            similarity ranks the wrong one first.
          </p>
        </section>

        <section className="band-section" id="how">
          <div className="section-head">
            <p className="kicker">How it works</p>
            <h2>A ledger, not a language model.</h2>
            <p className="sub">
              The model reads your question and writes the sentence. Everything that decides
              the answer is deterministic.
            </p>
          </div>
          <ol className="steps">
            {STEPS.map(([title, body], i) => (
              <li key={title}>
                <span className="step-n">{String(i + 1).padStart(2, "0")}</span>
                <h3>{title}</h3>
                <p>{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="band-section" id="honesty">
          <div className="section-head">
            <p className="kicker">Four verdicts</p>
            <h2>“I don&apos;t know” is a supported answer.</h2>
            <p className="sub">
              Most tools only know how to sound confident. These are the four outcomes the
              resolver is allowed to return.
            </p>
          </div>
          <div className="verdict-grid">
            {VERDICTS.map(([tone, label, body]) => (
              <article key={tone} className={`verdict-card ${tone}`}>
                <span className={`verdict ${tone}`}><i aria-hidden="true" />{label}</span>
                <p>{body}</p>
              </article>
            ))}
          </div>
          <ul className="honest-notes">
            <li>
              <b>The model never decides the answer.</b> It may parse intent and rewrite
              prose. The value, its authority and your access come from the database.
            </li>
            <li>
              <b>Model guesses are marked as guesses.</b> A claim proposed from unfamiliar
              text waits in a review queue until a human confirms it.
            </li>
            <li>
              <b>A refusal reveals nothing.</b> “Above your clearance” and “not in the record”
              return the same sentence, so the answer cannot be used as an existence oracle.
            </li>
          </ul>
        </section>

        <section className="cta-final">
          <h2>Ask it something your onboarding doc got wrong.</h2>
          <p className="sub">
            The demo is open and read-only. Create a workspace to upload your own records.
          </p>
          <div className="hero-ctas">
            <Link to="/app" className="btn-primary xl">
              Open the live demo <span aria-hidden="true">→</span>
            </Link>
            <Link to="/signup" className="btn-ghost xl">Create a workspace</Link>
          </div>
        </section>
      </main>

      <footer className="site-foot">
        <span>conFluX · built at INNOVEDAM 2026 · track PS-01</span>
        <span>deterministic resolver · a citation on every claim</span>
      </footer>
    </div>
  );
}
