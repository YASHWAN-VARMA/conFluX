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

  const onApp = path === "/app" || path.startsWith("/app/");

  // signing in happens on another page, so re-read the session on every entry
  useEffect(() => {
    if (onApp) void refreshSession();
  }, [onApp, refreshSession]);

  if (onApp) {
    return ready
      ? <AppShell me={me} onSessionChange={refreshSession} initialQuery={query} />
      : <Splash />;
  }

  const token = query.get("token") ?? "";

  switch (path) {
    case "/login":  return <Login />;
    case "/signup": return <SignUp />;
    case "/forgot": return <Forgot />;
    case "/reset":  return <Reset token={token} />;
    case "/join":   return <Join token={token} />;
    default:
      return <Landing me={me} />;
  }
}

function Splash() {
  return (
    <div className="authpage">
      <div className="auth-card" style={{ textAlign: "center" }}>
        <p className="auth-sub" style={{ margin: 0 }}>opening the record…</p>
      </div>
    </div>
  );
}
