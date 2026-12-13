import { useCallback, useEffect, useState } from "react";
import { authClient, signOutUser } from "./auth/client";
import { AuthPage } from "./pages/AuthPage";
import { AdminPage } from "./pages/AdminPage";
import { PlayPage } from "./pages/PlayPage";
import { SummaryPage } from "./pages/SummaryPage";
import type { CompleteRoundResponse } from "./types/quiz";

type PageView = "auth" | "play" | "summary" | "admin";

function isAdminPath(): boolean {
  return window.location.pathname.replace(/\/+$/, "") === "/admin";
}

export function App() {
  const [page, setPage] = useState<PageView>("auth");
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [userName, setUserName] = useState<string | null>(null);
  const [sessionReady, setSessionReady] = useState(false);
  const [roundResult, setRoundResult] = useState<CompleteRoundResponse | null>(
    null,
  );

  const syncSession = useCallback(async (navigateIfSignedIn = false) => {
    const { data } = await authClient.getSession();
    const email = data?.user?.email ?? null;
    const name = data?.user?.name ?? null;

    setUserEmail(email);
    setUserName(name);
    setSessionReady(true);

    if (email && navigateIfSignedIn) {
      setPage(isAdminPath() ? "admin" : "play");
    }
  }, []);

  useEffect(() => {
    // Session bootstrap runs once on mount; state is applied after the async call resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    syncSession(true);
  }, [syncSession]);

  async function handleSignOut() {
    await signOutUser();
    setUserEmail(null);
    setUserName(null);
    setPage("auth");
  }

  if (!sessionReady) {
    return (
      <div className="boot-screen" role="status" aria-live="polite">
        <span className="spinner spinner-green" aria-hidden="true" />
        <p>Loading Southa...</p>
      </div>
    );
  }

  return (
    <div className="app-shell">
      {page !== "auth" && (
        <header className="app-header">
          <div className="app-header-inner">
            <div className="brand-lockup">
              <img
                className="brand-logo"
                src="/logo.webp"
                alt=""
                width={36}
                height={36}
              />
              <span className="brand-title">Southa!</span>
            </div>
            <span className="status-pill">
              {userEmail ? userName || userEmail : "Playing as guest"}
            </span>
          </div>
        </header>
      )}

      {page === "auth" && (
        <AuthPage
          adminMode={isAdminPath()}
          onAuthenticated={() => syncSession(true)}
          onContinueAsGuest={() => setPage("play")}
        />
      )}

      {page === "admin" && userEmail && (
        <main className="page-container page-container--admin">
          <AdminPage
            userLabel={userName || userEmail}
            onSignOut={handleSignOut}
          />
        </main>
      )}

      {page === "play" && (
        <main className="page-container">
          <PlayPage
            isAuthenticated={Boolean(userEmail)}
            onRoundCompleted={(result) => {
              setRoundResult(result);
              setPage("summary");
            }}
            onSignOut={handleSignOut}
            onGoToAuth={() => setPage("auth")}
          />
        </main>
      )}

      {page === "summary" && (
        <main className="page-container">
          <SummaryPage
            result={roundResult}
            isAuthenticated={Boolean(userEmail)}
            onPlayAgain={() => setPage("play")}
            onGoToAuth={() => setPage("auth")}
            onSignOut={handleSignOut}
          />
        </main>
      )}
    </div>
  );
}

export default App;
