import type { CompleteRoundResponse } from "../types/quiz";

interface SummaryPageProps {
  result: CompleteRoundResponse | null;
  isAuthenticated: boolean;
  onPlayAgain: () => void;
  onGoToAuth: () => void;
  onSignOut: () => void;
}

function StarIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="30"
      height="30"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 3.5l2.6 5.3 5.9.85-4.25 4.15 1 5.85L12 16.9l-5.25 2.75 1-5.85L3.5 9.65l5.9-.85L12 3.5Z" />
    </svg>
  );
}

export function SummaryPage({
  result,
  isAuthenticated,
  onPlayAgain,
  onGoToAuth,
  onSignOut,
}: SummaryPageProps) {
  return (
    <section className="screen screen--narrow">
      <header className="page-head page-head--center">
        <div className="page-head-text">
          <p className="eyebrow">Results</p>
          <h1 className="page-title">Round summary</h1>
          <p className="page-sub">See how you did, then jump straight back in.</p>
        </div>
      </header>

      <div className="card summary-card">
        <div className="summary-badge">
          <StarIcon />
        </div>

        <p className="eyebrow">Round complete</p>
        <h2 className="summary-score" aria-label={
          result ? `Your score: ${result.score} out of ${result.total}` : undefined
        }>
          {result ? `${result.score} / ${result.total}` : "— / 5"}
        </h2>
        <p>
          {result
            ? "correct answers"
            : "Your score could not be loaded. Start a new round to try again."}
        </p>

        <div className="summary-actions">
          {isAuthenticated ? (
            <>
              <button
                type="button"
                className="btn btn-primary"
                onClick={onPlayAgain}
              >
                Play another round
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={onSignOut}
              >
                Sign out
              </button>
            </>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              onClick={onGoToAuth}
            >
              Sign in or create an account
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
