import { useEffect, useState } from "react";
import {
  acceptInvite, forgotPassword, login, previewInvite, previewReset,
  resetPassword, signup,
} from "../api";
import Link from "../components/Link";
import { navigate } from "../router";
import { getMe } from "../api";

/** Catch clauses give `unknown`; this is the one place we read it. */
const errMsg = (e: unknown, fallback: string): string =>
  typeof e === "object" && e !== null && "message" in e
    ? String((e as { message: unknown }).message)
    : fallback;

const ROLE_COPY: Record<string, string> = {
  admin: "an admin — you will manage this workspace",
  manager: "a manager — you can upload and see restricted records",
  staff: "staff — you see internal records and can add meetings",
  external: "an external viewer — you will not see any records",
};

/** Signing in again should not be possible when you already are. */
function useAlreadySignedIn() {
  useEffect(() => {
    let live = true;
    getMe()
      .then((m) => {
        if (live && m?.authenticated) navigate("/app", { replace: true });
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);
}

function Shell({
  title, sub, children, foot,
}: {
  title: string;
  sub?: string;
  children: React.ReactNode;
  foot?: React.ReactNode;
}) {
  return (
    <div className="authpage">
      <div className="auth-card">
        <Link to="/" className="auth-brand">
          <span className="dot" />
          <b>conFluX</b>
        </Link>
        <h1>{title}</h1>
        {sub && <p className="auth-sub">{sub}</p>}
        {children}
        {foot && <div className="auth-foot">{foot}</div>}
      </div>
      <p className="auth-side">
        <em>“Nobody reads the wiki. The wiki is a graveyard.”</em>
        <br />
        <Link to="/app">Open the workspace →</Link>
      </p>
    </div>
  );
}

function Error({ msg }: { msg: string | null }) {
  return msg ? <div className="dialog-error">{msg}</div> : null;
}

// ────────────────────────────────────────────────────────────── login
export function Login() {
  useAlreadySignedIn();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      navigate("/app", { replace: true });
    } catch (e) {
      setError(errMsg(e, "could not sign in"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell
      title="Sign in"
      sub="Your workspace is waiting. It has opinions about Friday releases."
      foot={<>No account? <Link to="/signup">Create a workspace</Link> · <Link to="/forgot">Forgot password</Link></>}
    >
      <label>Email
        <input type="email" value={email} autoFocus onChange={(e) => setEmail(e.target.value)}
               onKeyDown={(e) => e.key === "Enter" && submit()} placeholder="you@company.com" />
      </label>
      <label>Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
               onKeyDown={(e) => e.key === "Enter" && submit()} placeholder="••••••••" />
      </label>
      <Error msg={error} />
      <button className="btn" onClick={submit} disabled={busy}>
        {busy ? "signing in…" : "Sign in"}
      </button>
    </Shell>
  );
}

// ────────────────────────────────────────────────────────────── signup
export function SignUp() {
  useAlreadySignedIn();
  const [company, setCompany] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await signup({ company_name: company, name, email, password });
      navigate("/app", { replace: true });
    } catch (e) {
      setError(errMsg(e, "could not create that workspace"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell
      title="Create a workspace"
      sub="You become its admin. Upload a workbook and it starts remembering."
      foot={<>Already have one? <Link to="/login">Sign in</Link></>}
    >
      <label>Company
        <input value={company} autoFocus onChange={(e) => setCompany(e.target.value)}
               placeholder="Northwind Trading" />
      </label>
      <label>Your name
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Priya Raman" />
      </label>
      <label>Email
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
               placeholder="you@company.com" />
      </label>
      <label>Password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
               placeholder="at least 8 characters" />
      </label>
      <Error msg={error} />
      <button className="btn" onClick={submit}
              disabled={busy || !company || !name || !email || password.length < 8}>
        {busy ? "creating…" : "Create workspace"}
      </button>
      <p className="hint">
        Passwords are scrypt-hashed. Your records are isolated: no other company can
        read them, including us.
      </p>
    </Shell>
  );
}

// ────────────────────────────────────────────────────────────── forgot
export function Forgot() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<{ message: string; link?: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    try {
      setSent(await forgotPassword(email));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell title="Forgot password" sub="It happens. You have seven tabs open."
           foot={<><Link to="/login">Back to sign in</Link></>}>
      {sent ? (
        <>
          <p className="auth-ok">{sent.message}</p>
          {sent.link && (
            <p className="hint">
              <Link to={sent.link.replace(window.location.origin, "").replace("/ui", "")}>
                Open the reset link →
              </Link>
            </p>
          )}
        </>
      ) : (
        <>
          <label>Email
            <input type="email" value={email} autoFocus onChange={(e) => setEmail(e.target.value)}
                   onKeyDown={(e) => e.key === "Enter" && submit()} placeholder="you@company.com" />
          </label>
          <button className="btn" onClick={submit} disabled={busy || !email}>
            {busy ? "sending…" : "Send reset link"}
          </button>
        </>
      )}
    </Shell>
  );
}

// ────────────────────────────────────────────────────────────── reset
export function Reset({ token }: { token: string }) {
  const [who, setWho] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  if (!who && !bad && !done) {
    previewReset(token)
      .then((r) => setWho(r.email))
      .catch(() => setBad(true));
  }

  const submit = async () => {
    setBusy(true);
    try {
      await resetPassword(token, password);
      setDone(true);
      setTimeout(() => navigate("/login"), 1400);
    } catch {
      setBad(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell title="Set a new password" sub={who ? `for ${who}` : undefined}
           foot={<><Link to="/login">Back to sign in</Link></>}>
      {bad && <p className="banner error">That reset link is invalid or has expired.</p>}
      {done ? (
        <p className="auth-ok">Password updated. Taking you to sign in…</p>
      ) : (
        !bad && (
          <>
            <label>New password
              <input type="password" value={password} autoFocus
                     onChange={(e) => setPassword(e.target.value)}
                     placeholder="at least 8 characters" />
            </label>
            <button className="btn" onClick={submit}
                    disabled={busy || password.length < 8}>
              {busy ? "saving…" : "Update password"}
            </button>
            <p className="hint">This signs you out everywhere else.</p>
          </>
        )
      )}
    </Shell>
  );
}

// ────────────────────────────────────────────────────────────── join
export function Join({ token }: { token: string }) {
  const [invite, setInvite] = useState<{ company_name: string; email: string; role: string } | null>(null);
  const [bad, setBad] = useState(false);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  if (!invite && !bad) {
    previewInvite(token)
      .then(setInvite)
      .catch(() => setBad(true));
  }

  const submit = async () => {
    setBusy(true);
    try {
      await acceptInvite(token, name, password);
      navigate("/app", { replace: true });
    } catch {
      setBad(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell
      title={invite ? `Join ${invite.company_name}` : "An invitation"}
      sub={invite ? `You have been invited as ${ROLE_COPY[invite.role] ?? invite.role}.` : undefined}
      foot={<><Link to="/login">Already have an account? Sign in</Link></>}
    >
      {bad && (
        <p className="banner error">
          This invitation is invalid, already used, or older than 7 days. Ask an admin
          for a new one.
        </p>
      )}
      {invite && (
        <>
          <label>Email
            <input value={invite.email} disabled />
          </label>
          <label>Your name
            <input value={name} autoFocus onChange={(e) => setName(e.target.value)}
                   placeholder="Ravi Kumar" />
          </label>
          <label>Choose a password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                   placeholder="at least 8 characters" />
          </label>
          <button className="btn" onClick={submit}
                  disabled={busy || !name || password.length < 8}>
            {busy ? "joining…" : `Join ${invite.company_name}`}
          </button>
        </>
      )}
    </Shell>
  );
}
