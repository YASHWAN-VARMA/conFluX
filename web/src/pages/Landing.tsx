import Link from "../components/Link";

export default function Landing() {
  return (
    <div className="landing">
      <header className="nav">
        <div className="nav-brand">
          <span className="dot" />
          <b>conFluX</b>
        </div>
        <nav className="nav-links">
          <Link to="/app">Live demo</Link>
          <Link to="/login">Sign in</Link>
          <Link to="/signup" className="nav-cta">Create a workspace</Link>
        </nav>
      </header>

      <section className="hero">
        <p className="eyebrow">organisational memory · PS-01</p>
        <h1>
          Your company already has the answer.
          <br />
          <span className="dim">It’s in a Slack thread from March.</span>
        </h1>
        <p className="lede">
          conFluX answers from the actual record — the approved decision, what it
          replaced, and why — with a citation for every claim. And it tells you which
          parts of the record it rejected to get there.
        </p>
        <div className="hero-actions">
          <Link to="/app" className="btn primary lg">Ask it something →</Link>
          <Link to="/signup" className="btn ghost lg">Start your own workspace</Link>
        </div>
        <p className="fine">No signup for the demo. No card. No “contact sales”.</p>
      </section>

      <section className="story">
        <div className="story-text">
          <h2>Monday, 9:04am. Priya left on Friday.</h2>
          <p>
            She knew why the release moved. She knew which document was real and which
            one was the version someone renamed to <code>FINAL_v3_use-this-one</code>.
            She knew that the Friday window was approved in August and quietly replaced
            in September.
          </p>
          <p>
            Nobody wrote it down in one place. It is written down in <em>seven</em>
            places, and three of them disagree.
          </p>
          <p className="payoff">
            Your new joiner has the same question every new joiner has:{" "}
            <em>“so what are we actually doing?”</em>
          </p>
        </div>
        <div className="story-art" aria-hidden="true">
          <div className="doc approved">
            <span className="tag-approved">APPROVED</span>
            <b>D003 · Decision record v2</b>
            <p>release window is Tuesday 10:00, replacing Friday 18:00</p>
          </div>
          <div className="doc stale">
            <span className="tag-stale">SUPERSEDED</span>
            <b>D002 · Decision record v1</b>
            <p>release window approved as Friday 18:00</p>
          </div>
          <div className="doc rumour">
            <span className="tag-rumour">CHATTER</span>
            <b>M010 · #atlas-release</b>
            <p>“Pilot notes mention Friday 18:00 — check the approved decision”</p>
          </div>
          <p className="art-note">
            All three mention the release window. Only one is true.
          </p>
        </div>
      </section>

      <section className="compare">
        <h2>Search finds what sounds right. conFluX finds what <em>is</em>.</h2>
        <div className="cards">
          <div className="card bad">
            <h3>Ask your intranet</h3>
            <p>Returns last year’s wiki page. The page is a graveyard with a search box.</p>
          </div>
          <div className="card bad">
            <h3>Ask a chatbot</h3>
            <p>
              Confidently invent a third answer, attributed to a document that does not
              exist. Sounds great. Is wrong.
            </p>
          </div>
          <div className="card bad">
            <h3>Ask Priya</h3>
            <p>Priya has left. Her Slack status says “away” and has for eleven weeks.</p>
          </div>
          <div className="card good">
            <h3>Ask the record</h3>
            <p>
              Tuesday 10:00 — approved on 8 Aug, replacing Friday 18:00, because
              customer acceptance criteria changed. Source: D003, confirmed in N001.
            </p>
          </div>
        </div>
      </section>

      <section className="features">
        <h2>What it does that a search box cannot</h2>
        <div className="feature-grid">
          <article>
            <h3>Knows what was replaced</h3>
            <p>
              Every answer carries its predecessor. “It changed from Friday 18:00” is
              part of the answer, not a follow-up question.
            </p>
          </article>
          <article>
            <h3>Shows what it rejected</h3>
            <p>
              The draft, the rumour and the abandoned alternative sit under every answer
              with the reason each one lost. Auditors like this. So do sceptics.
            </p>
          </article>
          <article>
            <h3>Refuses, precisely</h3>
            <p>
              Above your clearance, you get a refusal that does not reveal whether the
              thing exists. Below the evidence, you get “not in the record”.
            </p>
          </article>
          <article>
            <h3>Catches you mid-sentence</h3>
            <p>
              Type what you are about to write and it checks the claim against the
              record first — the one moment knowledge is actually useful.
            </p>
          </article>
        </div>
      </section>

      <section className="honesty">
        <h2>The part most tools leave out</h2>
        <ul>
          <li>
            <b>The model never decides the answer.</b> It reads intent and writes
            sentences. The value, its authority and your access come from the database.
          </li>
          <li>
            <b>Model guesses are marked as guesses.</b> If it proposes a claim from
            unfamiliar text, a human confirms it first. It cannot sneak into an answer.
          </li>
          <li>
            <b>“I don’t know” is a feature.</b> Four outcomes, all legitimate: answer,
            unconfirmed, refused, not in the record.
          </li>
        </ul>
      </section>

      <section className="cta-band">
        <h2>Seven places, three opinions, one answer.</h2>
        <div className="hero-actions">
          <Link to="/app" className="btn primary lg">Try the demo workspace</Link>
          <Link to="/signup" className="btn ghost lg">Upload your own records</Link>
        </div>
      </section>

      <footer className="landing-foot">
        <span>Built at INNOVEDAM 2026 · Track PS-01 “The Missing Context”</span>
        <span className="muted">deterministic resolver · citations on every claim</span>
      </footer>
    </div>
  );
}
