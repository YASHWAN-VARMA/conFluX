import { useState } from "react";
import { login, signup } from "../api";

type Mode = "login" | "signup";

export default function AuthDialog({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: () => void;
}) {
  const [mode, setMode] = useState<Mode>("signup");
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
      if (mode === "signup") {
        await signup({ company_name: company, name, email, password });
      } else {
        await login(email, password);
      }
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : "something went wrong");
    } finally {
      setBusy(false);
    }
  };

  const enter = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") submit();
  };

  return (
    <div className="scrim" onClick={onClose}>
      <div className="dialog" onClick={(e) => e.stopPropagation()}>
        <div className="dialog-head">
          <div className="tabs">
            <button className={mode === "signup" ? "on" : ""} onClick={() => setMode("signup")}>
              Create a workspace
            </button>
            <button className={mode === "login" ? "on" : ""} onClick={() => setMode("login")}>
              Sign in
            </button>
          </div>
          <button className="x" onClick={onClose} aria-label="close">×</button>
        </div>

        <p className="dialog-note">
          {mode === "signup"
            ? "You become the admin of a new, empty workspace. Upload a workbook to give it memory."
            : "Sign in to your workspace."}
        </p>

        {mode === "signup" && (
          <>
            <label>
              Company
              <input value={company} onChange={(e) => setCompany(e.target.value)}
                     placeholder="Northwind Trading" autoFocus onKeyDown={enter} />
            </label>
            <label>
              Your name
              <input value={name} onChange={(e) => setName(e.target.value)}
                     placeholder="Priya Raman" onKeyDown={enter} />
            </label>
          </>
        )}

        <label>
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                 placeholder="you@company.com" autoFocus={mode === "login"} onKeyDown={enter} />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 placeholder={mode === "signup" ? "at least 8 characters" : "••••••••"}
                 onKeyDown={enter} />
        </label>

        {error && <div className="dialog-error">{error}</div>}

        <button className="primary block" onClick={submit} disabled={busy}>
          {busy ? "working…" : mode === "signup" ? "Create workspace" : "Sign in"}
        </button>

        <p className="dialog-fine">
          Passwords are stored as scrypt hashes. Your workspace is isolated: no other
          company can read your records.
        </p>
      </div>
    </div>
  );
}
