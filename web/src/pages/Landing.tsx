import { useEffect, useRef, useState } from "react";
import Link from "../components/Link";
import OrbitingDots from "../components/OrbitingDots";
import SearchInterface from "../components/SearchInterface";
import type { Role } from "../types";
import { EXAMPLE_QUESTIONS } from "../lib/format";

export default function Landing({
  onAsk,
}: {
  onAsk: (question: string, role: Role, asOf: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [question, setQuestion] = useState("");
  const [role, setRole] = useState<Role>("Staff");
  const [asOf, setAsOf] = useState("2026-08-12");
  const [barWidth, setBarWidth] = useState(560);
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && !expanded) {
        e.preventDefault();
        setExpanded(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  useEffect(() => {
    const w = stage.current?.clientWidth ?? 800;
    setBarWidth(Math.min(720, w * 0.92));
  }, [expanded]);

  const submit = () => {
    if (question.trim().length < 4) return;
    onAsk(question.trim(), role, asOf);
  };

  return (
    <>
      <div className="hero-screen" ref={stage}>
        <OrbitingDots converge={expanded} barWidth={barWidth} />
        <div className="landing-center">
          <SearchInterface
            expanded={expanded}
            onExpand={() => setExpanded(true)}
            question={question}
            onQuestion={setQuestion}
            role={role}
            onRole={setRole}
            asOf={asOf}
            onAsOf={setAsOf}
            busy={false}
            onSubmit={submit}
            examples={EXAMPLE_QUESTIONS}
            onExample={(q) => { setQuestion(q); }}
          />
          {!expanded && (
            <p className="tagline">
              Find the context behind every answer. Then check who decided it.
            </p>
          )}
        </div>

        <div className="wordmark">conFlu<b style={{ color: "var(--accent)" }}>X</b></div>

        <a className="scroll-cue" href="#story">↓ the story</a>

        <nav className="landing-nav" aria-label="Get started">
          <Link to="/app">Live demo</Link>
          <Link to="/login">Sign in</Link>
          <Link to="/signup">Create a workspace</Link>
          <a href="#story">Why this exists</a>
        </nav>
      </div>

      <div className="narrative" id="story">
        <section>
          <div className="story-grid">
            <div>
              <h2>Monday, 9:04am. Priya left on Friday.</h2>
              <p>
                She knew why the release moved. She knew which document was real and which
                was the one someone renamed to <code>FINAL_v3_use-this-one</code>. She knew
                the Friday window was approved in August and quietly replaced in September.
              </p>
              <p>
                Nobody wrote it down in one place. It is written down in <em>seven</em>{" "}
                places, and three of them disagree.
              </p>
              <p className="payoff">
                Your new joiner has the same question every new joiner has:{" "}
                <em>&ldquo;so what are we actually doing?&rdquo;</em>
              </p>
            </div>
            <div className="doc-stack">
              <div className="doc-card primary-doc">
                <span className="stamp approved">APPROVED</span>
                <b>D003 · Decision record v2</b>
                <p>release window is Tuesday 10:00, replacing Friday 18:00</p>
              </div>
              <div className="doc-card stale-doc">
                <span className="stamp superseded">SUPERSEDED</span>
                <b>D002 · Decision record v1</b>
                <p>release window approved as Friday 18:00</p>
              </div>
              <div className="doc-card rumour-doc">
                <span className="stamp chatter">CHATTER</span>
                <b>M010 · #atlas-release</b>
                <p>&ldquo;Pilot notes mention Friday 18:00 — check the approved decision&rdquo;</p>
              </div>
              <p className="note">All three mention the release window. Only one is true.</p>
            </div>
          </div>
        </section>

        <section>
          <h2>Search finds what sounds right. conFluX finds what <em>is</em>.</h2>
          <p className="sub">
            The most similar sentence in your company is usually the stale or unapproved one,
            because people phrase questions the way they talk.
          </p>
          <div className="compare-grid-4">
            <div className="compare-card no">
              <h3>Ask your intranet</h3>
              <p>Returns last year&rsquo;s wiki page. The page is a graveyard with a search box.</p>
            </div>
            <div className="compare-card no">
              <h3>Ask a chatbot</h3>
              <p>
                Confidently invents a third answer, attributed to a document that does not
                exist. Sounds great. Is wrong.
              </p>
            </div>
            <div className="compare-card no">
              <h3>Ask Priya</h3>
              <p>Priya has left. Her status says &ldquo;away&rdquo; and has for eleven weeks.</p>
            </div>
            <div className="compare-card yes">
              <h3>Ask the record</h3>
              <p>
                Tuesday 10:00 — approved 8 Aug, replacing Friday 18:00, because customer
                acceptance criteria changed. Source D003, confirmed in N001.
              </p>
            </div>
          </div>
        </section>

        <section>
          <h2>The part most tools leave out</h2>
          <p className="sub">Four outcomes, all legitimate. &ldquo;I don&rsquo;t know&rdquo; is one of them.</p>
          <ul className="honesty-list">
            <li>
              <b>The model never decides the answer.</b> It reads intent and writes sentences.
              The value, its authority and your access come from the database.
            </li>
            <li>
              <b>Model guesses are marked as guesses.</b> If it proposes a claim from unfamiliar
              text, a human confirms it first — it cannot sneak into an answer.
            </li>
            <li>
              <b>A refusal and a blank look the same.</b> Above your clearance you get one
              sentence that does not reveal whether the record exists.
            </li>
            <li>
              <b>It shows what it rejected.</b> The draft, the rumour and the abandoned
              alternative sit under every answer with the reason each one lost.
            </li>
          </ul>
        </section>

        <div className="band">
          <h2>Seven places, three opinions, one answer.</h2>
          <div className="row">
            <Link to="/app" className="ghost-btn" style={{ padding: "10px 22px", fontSize: 14 }}>
              Try the demo workspace
            </Link>
            <Link to="/signup" className="submit" style={{ height: 40, padding: "0 22px" }}>
              Upload your own records
            </Link>
          </div>
        </div>

        <footer className="narrative-foot">
          <span>Built at INNOVEDAM 2026 · Track PS-01 &ldquo;The Missing Context&rdquo;</span>
          <span>deterministic resolver · citations on every claim</span>
        </footer>
      </div>
    </>
  );
}
