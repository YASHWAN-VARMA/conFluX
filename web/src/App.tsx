import { useCallback, useEffect, useState } from "react";
import { getMe } from "./api";
import AppShell from "./AppShell";
import { useRoute } from "./router";
import { Forgot, Join, Login, Reset, SignUp } from "./pages/Auth";
import Landing from "./pages/Landing";
import type { Me } from "./types";

export default function App() {
  const { path, query } = useRoute();
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);

  const refreshSession = useCallback(async () => {
    try {
      setMe(await getMe());
    } catch {
      setMe(null);
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  // signing in happens on a different page, so re-read the session whenever we
  // land on the app rather than trusting the value fetched at first paint
  const onApp = path === "/app" || path.startsWith("/app/");
  useEffect(() => {
    if (onApp) void refreshSession();
  }, [onApp, refreshSession]);

  // deep links: /ui/app?q=…&role=…&as_of=…
  if (onApp) {
    return ready ? <AppShell me={me} onSessionChange={refreshSession} /> : <Splash />;
  }

  const token = query.get("token") ?? "";

  switch (path) {
    case "/login":
      return <Login />;
    case "/signup":
      return <SignUp />;
    case "/forgot":
      return <Forgot />;
    case "/reset":
      return <Reset token={token} />;
    case "/join":
      return <Join token={token} />;
    case "/":
      return <Landing />;
    default:
      return <Landing />;
  }
}

function Splash() {
  return (
    <div className="authpage">
      <div className="auth-card">
        <span className="dot" />
        <p className="muted">opening the record…</p>
      </div>
    </div>
  );
}
